# -*- coding: utf-8 -*-
# build_all.py - F16 -> Journal of Intelligent Information Systems (Springer, sn-jnl, numbered refs).
# Inputs : 04_manuscript/sections/{abstract.md, 01_..10_*.md}, 04_manuscript/{captions.yaml, cover_letter.md},
#          03_derived/{metrics.json, tables/tab_*.tex, figures/fig_*.png}, 01_literature/refs_verified.bib,
#          00_meta/{submission_meta.yaml, portal_constraints.json, word_budget.json}, ../00_shared_meta/authors_master.yaml
# Outputs: 04_manuscript/{manuscript.pdf, manuscript.txt, title_page.md, title_page.pdf, cover_letter.pdf},
#          05_build/latex_source.zip (portal upload: main.tex + .bbl + .bib + class/bst + tables + figures), 05_build/build_report.json
# Modes  : default = FINAL (exit != 0 on any unresolved {{m:}}/{{meta:}} token, missing table/figure, unknown citekey, LaTeX '!' error,
#          undefined reference/citation, overfull >= 30pt);  --draft = unresolved tokens/floats render as boxed placeholders and are listed
#          under "pending" (exit != 0 still on LaTeX errors, undefined refs/cites, unknown citekeys).
# Authors, CoI, funding and the AI-use statement are generated from submission_meta.yaml + authors_master.yaml + portal_constraints.json;
# never hand-edit any built file. Output file names carry no internal code and no author name.
import glob, json, os, re, shutil, subprocess, sys, zipfile
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdtex import Ctx, md_to_tex, inline, plain, words, bib_sanitize, tex_escape, meta_get, is_pending

DRAFT = '--draft' in sys.argv
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H); SL = os.path.dirname(R)
MS = os.path.join(R, '04_manuscript'); SEC = os.path.join(MS, 'sections'); B = os.path.join(H, 'build')
D3 = os.path.join(R, '03_derived'); TABS = os.path.join(D3, 'tables'); FIGS = os.path.join(D3, 'figures')
BIB = os.path.join(R, '01_literature', 'refs_verified.bib')
META = yaml.safe_load(open(os.path.join(R, '00_meta', 'submission_meta.yaml'), encoding='utf-8'))
PC = json.load(open(os.path.join(R, '00_meta', 'portal_constraints.json'), encoding='utf-8'))
WB = json.load(open(os.path.join(R, '00_meta', 'word_budget.json'), encoding='utf-8'))
AM = yaml.safe_load(open(os.path.join(SL, META['authors']['master_file'].replace('specs_learning/', '')), encoding='utf-8'))
NUM = json.load(open(os.path.join(D3, 'metrics.json'), encoding='utf-8')) if os.path.exists(os.path.join(D3, 'metrics.json')) else {}
CAP = yaml.safe_load(open(os.path.join(MS, 'captions.yaml'), encoding='utf-8')) or {}
bibtxt = open(BIB, encoding='utf-8').read()
bibkeys = set(re.findall(r'^@\w+\{([^,]+),', bibtxt, re.M))
C = Ctx(NUM, META, bibkeys, CAP, DRAFT)
if not NUM: (C.pending.add('03_derived/metrics.json absent') if DRAFT else C.errors.append('03_derived/metrics.json absent'))

# ---- authors (preset from the master file; e-mail: institutional if present, else primary; corresponding uses META choice) ----
pre = AM['presets'][META['authors']['preset']]
corr = META['authors'].get('corresponding') or pre['corresponding']
au = []
for aid in pre['author_order']:
    m = AM['members'][aid]
    first, last = m['name_pdf'].split(' ', 1)
    em = m.get(META['authors'].get('corresponding_email', 'email_edu')) if aid == corr else None
    au.append(dict(id=aid, first=first, last=last, full=m['name_pdf'], orcid=m['orcid'], corresponding=aid == corr,
                   email=em or m.get('email_edu') or m.get('email_primary')))
aff = AM[META['authors'].get('affiliation_key', 'affiliation_default')]
aff_parts = [p.strip() for p in aff.split(',')]  # "FPT School of Business and Technology (FSB), FPT University, Ho Chi Minh City, Vietnam"
assert len(aff_parts) == 4, aff_parts
plural = len(au) > 1


def mv(key):
    v = meta_get(META, key)
    if is_pending(v):
        if DRAFT: C.pending.add('meta:' + key); return 'PENDING %s' % key.replace('_', ' ')
        C.errors.append('unresolved meta ' + key); return '??' + key + '??'
    return v


title, running = mv('title'), mv('running_title')
kw = META.get('keywords') or []
if not (PC['keywords']['min'] <= len(kw) <= PC['keywords']['max']):
    (C.pending.add('keywords (need 4-6)') if DRAFT else C.errors.append('keywords count %d' % len(kw)))
D = META['declarations']
ai = mv('ai_statement')
if 'Claude, Anthropic' not in str(ai): C.errors.append('AI statement does not name the tool (portal_constraints ai_disclosure: NAME THE TOOL)')
if plural and not re.search(r'\bthe authors\b', str(ai)): C.errors.append('AI statement must use plural "the authors"')
coi = mv('competing_interests')
if not is_pending(D.get('competing_interests')) and D['competing_interests'] != PC['declarations']['competing_interests']['use']:
    C.errors.append('competing_interests differs from portal_constraints "use" sentence')
if not is_pending(D.get('funding')) and D['funding'] != PC['declarations']['funding']['use']:
    C.errors.append('funding differs from portal_constraints "use" sentence')

# ---- sections ----
secs = sorted(glob.glob(os.path.join(SEC, '[0-9][0-9]_*.md')))
want = sorted(WB['sections'])
if [os.path.basename(f)[:-3] for f in secs] != want: C.errors.append('section files %s != word_budget sections %s' % ([os.path.basename(f) for f in secs], want))
abstract_md = open(os.path.join(SEC, 'abstract.md'), encoding='utf-8').read().strip()
body_md = '\n\n'.join(open(f, encoding='utf-8').read().strip() for f in secs)
if os.path.exists(B): shutil.rmtree(B)
os.makedirs(B)
for f in ('sn-jnl.cls', 'sn-mathphys-num.bst'): shutil.copy(os.path.join(H, 'sn_template', f), B)
body_tex, assets = md_to_tex(body_md, C, TABS, FIGS)
for a in assets: shutil.copy(a, B)
abstract_tex = inline(' '.join(abstract_md.split('\n')), C)
open(os.path.join(B, 'refs.bib'), 'w', encoding='utf-8', newline='\n').write(bib_sanitize(bibtxt))

PREAMBLE_FIX = r'''\usepackage[T1]{fontenc}
\usepackage{lmodern}
\makeatletter
\def\doiurl{\begingroup\catcode`\_=12\relax\h@doiurl}
\def\h@doiurl#1{\url{https://doi.org/#1}\endgroup}
\def\burl#1{\url{#1}}
\def\email#1{\global\advance\emailcnt by 1\relax
 \if@corauemail\g@addto@macro\corrauthemail{\setcounter{footnote}{0}\textcolor{blue}{#1}}%
 \else\ifx\authemail\@empty\g@addto@macro\authemail{\setcounter{footnote}{0}\textcolor{blue}{#1}}%
 \else\g@addto@macro\authemail{; \textcolor{blue}{#1}}\fi\fi}
\makeatother
'''  # layout-only fixes carried over from the H30 Springer build (T1 glyphs, '_' in DOIs, no trailing ';' after the last e-mail)


def T(s): return tex_escape(str(s)).replace('–', '--').replace('—', '---')


auth = '\n'.join(r'\author%s[1]{\fnm{%s} \sur{%s}}\email{%s}' % ('*' if x['corresponding'] else '', x['first'], x['last'], x['email']) for x in au)
affil = r'\affil*[1]{\orgdiv{%s}, \orgname{%s}, \orgaddress{\city{%s}, \country{%s}}}' % tuple(T(p) for p in aff_parts)
decl_items = [('Funding', mv('funding')), ('Competing interests', coi), ('Ethics approval', mv('ethics_approval')), ('Consent', mv('consent')),
              ('Data availability', mv('data_availability')), ('Code availability', mv('code_availability')),
              ('Author contributions', mv('author_contributions')),
              # external review 2026-12-02 item 3: the full AI statement stays in Methods (JIIS guide: 'Use of an LLM should be properly documented in
              # the Methods section'); Declarations carries a pointer instead of a second copy
              ('Use of generative AI', 'Described in the Methods section of the manuscript (Experimental setup), as the journal guide requires.'),
              ('ORCID iDs', '; '.join('%s: %s' % (x['full'], x['orcid']) for x in au) + '.')]
decl_tex = '\n\n'.join(r'\bmhead{%s} %s' % (h, T(v)) for h, v in decl_items[:-1])
decl_tex += '\n\n' + r'\bmhead{ORCID iDs} ' + '; '.join(r'%s: \mbox{%s}' % (T(x['full']), x['orcid']) for x in au) + '.'  # \mbox: no line break inside an ORCID
heading = PC['declarations']['heading']
# external review 2026-12-02 MINOR: avoid the orphan last title word; non-breaking spaces from submission_meta.yaml title_tex_ties (LaTeX title only)
title_tex = T(title)
for tie in META.get('title_tex_ties') or []:
    assert title_tex.count(tie) == 1, tie
    title_tex = title_tex.replace(tie, tie.replace(' ', '~'))
tex = r'''\pdfinfoomitdate=1
\pdftrailerid{}
\pdfsuppressptexinfo=-1
\documentclass[pdflatex,sn-mathphys-num]{sn-jnl}
%s\usepackage{graphicx}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{booktabs}
\usepackage{array}
\usepackage{url}
\raggedbottom
\begin{document}
\title[%s]{%s}
%s
%s
\abstract{%s}
\keywords{%s}
\maketitle
%s
\backmatter
\section*{%s}
%s
\bibliography{refs}
\end{document}
''' % (PREAMBLE_FIX, T(running), title_tex, auth, affil, abstract_tex, T(', '.join(kw)) if kw else r'\fbox{\scriptsize PENDING keywords}', body_tex, heading, decl_tex)
open(os.path.join(B, 'main.tex'), 'w', encoding='utf-8', newline='\n').write(tex)


def latex(d, name, bib=True):
    seq = [['pdflatex', '-interaction=nonstopmode', name + '.tex']]
    if bib: seq += [['bibtex', name], ['pdflatex', '-interaction=nonstopmode', name + '.tex'], ['pdflatex', '-interaction=nonstopmode', name + '.tex']]
    for cmd in seq:
        try: subprocess.run(cmd, cwd=d, capture_output=True, text=True, errors='replace', timeout=600)
        except FileNotFoundError: C.errors.append('LaTeX toolchain not found: ' + cmd[0]); return ''
    lp = os.path.join(d, name + '.log')
    L = open(lp, encoding='utf-8', errors='replace').read() if os.path.exists(lp) else ''
    for pat in (r'^! .*', r'LaTeX Warning: (?:Reference|Citation) .* undefined.*', r'There were undefined references', r'^Overfull \\hbox \((?:[3-9]\d|\d{3,})\.\d+pt too wide.*'):
        for m in re.findall(pat, L, re.M): C.errors.append('latex %s: %s' % (name, m[:160]))
    return L


L = latex(B, 'main')
blg = os.path.join(B, 'main.blg')
if os.path.exists(blg):
    for m in re.findall(r'^(?:Warning|I couldn).*', open(blg, encoding='utf-8', errors='replace').read(), re.M): C.errors.append('bibtex: ' + m[:160])
if '??' in tex: C.errors.append('?? left in main.tex')
pg = re.search(r'Output written on main.pdf \((\d+) page', L)
pages = int(pg.group(1)) if pg else None
if os.path.exists(os.path.join(B, 'main.pdf')): shutil.copy(os.path.join(B, 'main.pdf'), os.path.join(MS, 'manuscript.pdf'))
else: C.errors.append('no manuscript PDF')
# portal LaTeX source zip (Springer compiles it); fixed timestamps for byte-stable output
if os.path.exists(os.path.join(B, 'main.bbl')):
    members = ['main.tex', 'main.bbl', 'refs.bib', 'sn-jnl.cls', 'sn-mathphys-num.bst'] + sorted(os.path.basename(a) for a in assets)
    with zipfile.ZipFile(os.path.join(H, 'latex_source.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for f in members:
            zi = zipfile.ZipInfo(f, date_time=(2026, 12, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(os.path.join(B, f), 'rb').read())

# ---- plain text (manuscript.txt): what the portal boxes and the number-multiset gate read ----
decl_plain = '\n\n'.join('%s. %s' % (h, v) for h, v in decl_items)
authors_line = ', '.join('%s%s' % (x['full'], '*' if x['corresponding'] else '') for x in au)
txt = '# %s\n\n%s\n\nAbstract: %s\n\nKeywords: %s\n\n%s\n\n# %s\n\n%s\n' % (title, authors_line, plain(' '.join(abstract_md.split('\n')), NUM, META),
                                                                       ', '.join(kw), plain(body_md, NUM, META), heading, decl_plain)
open(os.path.join(MS, 'manuscript.txt'), 'w', encoding='utf-8', newline='\n').write(txt)

# ---- title page (md + pdf) and cover letter (pdf), all from the same META ----
ca = [x for x in au if x['corresponding']][0]
VL = json.load(open(os.path.join(R, '00_meta', 'venue_lock.json'), encoding='utf-8'))
tp = ['# Title page - %s' % VL['venue'], '', '**Title:** %s' % title, '', '**Running title:** %s' % running, '', '**Authors (in print order):**', '']
tp += ['%d. %s%s - %s - %s - ORCID %s' % (i, x['full'], ' (corresponding author)' if x['corresponding'] else '', aff, x['email'], x['orcid']) for i, x in enumerate(au, 1)]
tp += ['', '**Keywords:** %s' % ', '.join(kw)]
tp += ['', '**Acknowledgments:** %s' % mv('acknowledgments'), '', '**Statements and Declarations**']
for h, v in decl_items[:-1]: tp += ['', '**%s:** %s' % (h, v)]
open(os.path.join(MS, 'title_page.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(tp) + '\n')
LETTER = r'''\pdfinfoomitdate=1
\pdftrailerid{}
\pdfsuppressptexinfo=-1
\documentclass[11pt,a4paper]{article}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[margin=2.3cm]{geometry}
\usepackage{lmodern}
\usepackage{url}
\usepackage[hidelinks,pdfauthor={},pdftitle={},pdfsubject={},pdfkeywords={},pdfcreator={},pdfproducer={}]{hyperref}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.7em}
\pagestyle{empty}
\begin{document}
\raggedright
%s
\end{document}
'''
tpt = r'''\begin{center}{\Large\bfseries %s\par}\end{center}
\textbf{Running title:} %s

\textbf{Authors}
\begin{enumerate}
%s
\end{enumerate}
\textbf{Affiliation (all authors):} %s

\textbf{Corresponding author:} %s, \href{mailto:%s}{%s}

\textbf{Keywords:} %s

%s''' % (T(title), T(running), '\n'.join(r'\item %s%s, ORCID \mbox{%s}, \href{mailto:%s}{%s}' % (x['full'], ' (corresponding author)' if x['corresponding'] else '', x['orcid'], x['email'], x['email']) for x in au),
         T(aff), ca['full'], ca['email'], ca['email'], T(', '.join(kw)), '\n\n'.join(r'\textbf{%s.} %s' % (h, T(v)) for h, v in decl_items[:-1]))
for name, body in (('cover_letter', None),):  # title page: make_title_page.py (sn-jnl, from main.tex, JIIS guide 2026-12-02)
    d = os.path.join(B, name); os.makedirs(d)
    if body is None:
        cl_md = open(os.path.join(MS, 'cover_letter.md'), encoding='utf-8').read().strip()
        paras = '\n\n'.join(inline(' '.join(p.split('\n')), C) for p in cl_md.split('\n\n') if not p.strip().startswith('<!--'))
        body = r'''\today

The Editor-in-Chief\\
\textit{Journal of Intelligent Information Systems}

\textbf{Submission:} %s

%s

Sincerely,

%s (corresponding author), on behalf of all authors\\
%s\\
E-mail: \href{mailto:%s}{%s}\\
ORCID: %s''' % (T(title), paras, ca['full'], T(aff), ca['email'], ca['email'], ca['orcid'])
    open(os.path.join(d, name + '.tex'), 'w', encoding='utf-8', newline='\n').write(LETTER % body)
    latex(d, name, bib=False)
    if os.path.exists(os.path.join(d, name + '.pdf')): shutil.copy(os.path.join(d, name + '.pdf'), os.path.join(MS, name + '.pdf'))
    else: C.errors.append('no %s PDF' % name)

if not C.errors:
    r = subprocess.run([sys.executable, '-I', os.path.join(H, 'make_title_page.py')], capture_output=True, text=True, errors='replace')
    print(r.stdout.strip())
    if r.returncode != 0: C.errors.append('title page: ' + (r.stderr or r.stdout)[-300:])

# ---- counts (the single committed rule in mdtex.words) ----
per = {os.path.basename(f)[:-3]: words(plain(open(f, encoding='utf-8').read(), NUM, META, keep_meta=False)) for f in secs}
counts = dict(abstract_words=words(plain(abstract_md, NUM, META)), keywords_items=len(kw), keywords_words=sum(len(k.split()) for k in kw),
              body_words_total=sum(per.values()), body_words_incl_meta_insertions=words(plain(body_md, NUM, META)), per_section=per, pages=pages,
              floats=sorted(set(C.floats)), n_floats=len(set(C.floats)), cited_keys=len(C.used_cites), bib_entries=len(bibkeys),
              metric_ids_used=sorted(set(C.used_m)))
rep = dict(mode='draft' if DRAFT else 'final', counts=counts, errors=C.errors, pending=sorted(C.pending))
json.dump(rep, open(os.path.join(H, 'build_report.json'), 'w', encoding='utf-8', newline='\n'), indent=1)
print(json.dumps({k: v for k, v in counts.items() if k != 'metric_ids_used'}, indent=1))
print('MODE', rep['mode']); print('PENDING', len(C.pending)); [print(' ', p) for p in sorted(C.pending)[:60]]
print('ERRORS', len(C.errors)); [print(' ', e) for e in C.errors[:40]]
sys.exit(1 if C.errors else 0)
