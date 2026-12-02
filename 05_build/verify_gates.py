# -*- coding: utf-8 -*-
# verify_gates.py - P-Auditor mechanical gates for the F16 -> JIIS build. Run AFTER build_all.py. Exit 0 only if every gate passes.
# Reads limits ONLY from 00_meta/{portal_constraints.json, word_budget.json, venue_lock.json}; never from hand-typed constants (Check-the-Checker).
# Gates: G1 build clean / G2 tokens / G3 word budget / G4 abstract+keywords / G5 pages+floats+refs / G6 banned universals / G7 declarations
#        (heading, position, verbatim funding+CoI, AI tool named) / G8 authors vs authors_master preset / G9 pdfinfo blank / G10 markdown leak /
#        G11 sync title+abstract across manuscript, title page, cover letter / G12 number multiset md vs tex / G13 every bib entry cited /
#        G14 internal codes absent / G15 venue label is the locked tier (never 'Q1').
# Not covered here (P-Auditor does them by hand per research-producer.md): SHA256 on a clean worktree, rendered-page inspection (pdftoppm -r 150).
import json, os, re, subprocess, sys, glob
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdtex import plain, words, meta_get

H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H); SL = os.path.dirname(R)
MS = os.path.join(R, '04_manuscript'); SEC = os.path.join(MS, 'sections')
PC = json.load(open(os.path.join(R, '00_meta', 'portal_constraints.json'), encoding='utf-8'))
WB = json.load(open(os.path.join(R, '00_meta', 'word_budget.json'), encoding='utf-8'))
VL = json.load(open(os.path.join(R, '00_meta', 'venue_lock.json'), encoding='utf-8'))
META = yaml.safe_load(open(os.path.join(R, '00_meta', 'submission_meta.yaml'), encoding='utf-8'))
AM = yaml.safe_load(open(os.path.join(SL, META['authors']['master_file'].replace('specs_learning/', '')), encoding='utf-8'))
rep = json.load(open(os.path.join(H, 'build_report.json'), encoding='utf-8'))
NUM = json.load(open(os.path.join(R, '03_derived', 'metrics.json'), encoding='utf-8')) if os.path.exists(os.path.join(R, '03_derived', 'metrics.json')) else {}
fails, info = [], []
PDF = os.path.join(MS, 'manuscript.pdf'); TP = os.path.join(MS, 'title_page.md'); CL = os.path.join(MS, 'cover_letter.pdf')
tex = open(os.path.join(H, 'build', 'main.tex'), encoding='utf-8').read()
txt = open(os.path.join(MS, 'manuscript.txt'), encoding='utf-8').read()


def pdftext(p):
    try: return subprocess.run(['pdftotext', '-enc', 'UTF-8', p, '-'], capture_output=True).stdout.decode('utf-8', 'replace') if os.path.exists(p) else ''
    except FileNotFoundError: fails.append('pdftotext not found'); return ''


pt, clt = pdftext(PDF), pdftext(CL)
norm = lambda s: re.sub(r'\s+', ' ', s.replace('\u2013', '-').replace('--', '-').replace('\u00ad', '')).strip()
ptn = norm(re.sub(r'-\n(?=[a-z])', '', pt))
c = rep['counts']
info.append('build mode=%s pages=%s body_words=%s abstract_words=%s keywords=%s items/%s words floats=%s cited=%s/%s' % (
    rep['mode'], c['pages'], c['body_words_total'], c['abstract_words'], c['keywords_items'], c['keywords_words'], c['n_floats'], c['cited_keys'], c['bib_entries']))
info.append('venue header (from venue_lock.json): %s | tier: %s' % (VL['venue'], VL['tier_label']))
# G1
if rep['errors']: fails.append('G1 build errors: %s' % rep['errors'][:10])
if rep['mode'] != 'final': fails.append('G1 build is a DRAFT build (pending: %d items)' % len(rep['pending']))
# G2
for pat in (r'\{\{(m|meta):[^}]*\}\}', r'\?\?', r'\[@', r'@ref\(', r'PENDING', r'PLACEHOLDER', r'\bTODO\b', r'\bTBD\b'):
    for where, t in (('PDF', pt), ('txt', txt), ('cover letter', clt)):
        if re.search(pat, t): fails.append('G2 unresolved token/placeholder %s in %s' % (pat, where))
# G2b PENDING-HUMAN markers (<!-- PENDING-HUMAN <id> -->) in authored md: comments never reach the PDF/txt, so G2 cannot see them.
# Each marker FAILS until the human step is done and the marker removed; the id is cross-checked against metrics_missing.json pending_human.
_mm = os.path.join(R, '03_derived', 'metrics_missing.json')
PH = json.load(open(_mm, encoding='utf-8')).get('pending_human', {}) if os.path.exists(_mm) else {}
for f in sorted(glob.glob(os.path.join(SEC, '*.md'))) + [os.path.join(MS, 'cover_letter.md')]:
    for mid in re.findall(r'<!--\s*PENDING-HUMAN\s+(\w+)\s*-->', open(f, encoding='utf-8').read()):
        fails.append('G2b PENDING-HUMAN %s in %s (%s)' % (mid, os.path.basename(f), 'listed in metrics_missing pending_human' if mid in PH
                                                           else 'NOT in metrics_missing pending_human'))
        if mid in NUM: fails.append('G2b PENDING-HUMAN %s already has a value in metrics.json: report it and remove the marker' % mid)
# G3 word budget (section ceilings + body ceiling)
for s, cap in WB['sections'].items():
    n = c['per_section'].get(s)
    if n is None: fails.append('G3 section missing: ' + s); continue
    info.append('words %-24s %5d / %d' % (s, n, cap))
    if n > cap: fails.append('G3 %s %d words > cap %d' % (s, n, cap))
if c['body_words_total'] > WB['body_words_ceiling']: fails.append('G3 body %d > ceiling %d' % (c['body_words_total'], WB['body_words_ceiling']))
# G4
lo, hi = PC['abstract']['words_min'], PC['abstract']['words_max']
if not lo <= c['abstract_words'] <= hi: fails.append('G4 abstract %d words outside %d-%d' % (c['abstract_words'], lo, hi))
if not PC['keywords']['min'] <= c['keywords_items'] <= PC['keywords']['max']: fails.append('G4 keywords %d items outside %d-%d' % (c['keywords_items'], PC['keywords']['min'], PC['keywords']['max']))
# G5
if c['pages'] is None or c['pages'] > PC['page_limit']['max_pages_incl_refs_tables_figures']: fails.append('G5 pages %s > %d' % (c['pages'], PC['page_limit']['max_pages_incl_refs_tables_figures']))
if c['n_floats'] > WB['non_body']['floats_max']: fails.append('G5 floats %d > %d' % (c['n_floats'], WB['non_body']['floats_max']))
if c['bib_entries'] > WB['non_body']['references_max']: fails.append('G5 references %d > %d' % (c['bib_entries'], WB['non_body']['references_max']))
# G6 banned universals / over-claims in authored prose (sections + cover letter)
md = '\n'.join(open(f, encoding='utf-8').read() for f in sorted(glob.glob(os.path.join(SEC, '*.md'))) + [os.path.join(MS, 'cover_letter.md')])
BAN = [r'\bnever\b', r'\balways\b', r'\bunique(ly)?\b', r'\bno prior\b', r'\bfirst (study|work|to)\b', r'\bstate[- ]of[- ]the[- ]art\b', r'\bprove[sdn]?\b',
       r'\bdemonstrate[sd]?\b', r'\bestablish(es|ed)?\b', r'\bevery\b', r'\ball (models|languages|settings)\b', r'\bnone of\b', r'\bclearly\b', r'\bsignificant(ly)?\b(?! at)']
for p in BAN:
    for m in re.finditer(p, md, re.I): fails.append('G6 banned wording: "...%s..."' % md[max(0, m.start() - 40):m.end() + 40].replace('\n', ' '))
# G7 declarations
head = PC['declarations']['heading']
if head not in ptn: fails.append('G7 heading "%s" missing' % head)
if not (0 < ptn.rfind(head) < ptn.rfind('References')): fails.append('G7 "%s" not before References' % head)
for k in ('funding', 'competing_interests'):
    if norm(PC['declarations'][k]['use']) not in ptn: fails.append('G7 %s sentence (portal_constraints "use") not verbatim in PDF' % k)
if 'Claude, Anthropic' not in ptn: fails.append('G7 AI tool not named in PDF')
for h in ('Funding', 'Competing interests', 'Ethics approval', 'Consent', 'Data availability', 'Code availability', 'Author contributions', 'Use of generative AI'):
    if h not in ptn: fails.append('G7 declaration item missing: ' + h)
# G8 authors = master preset, order, ORCID, e-mail, one corresponding
pre = AM['presets'][META['authors']['preset']]
names = [AM['members'][a]['name_pdf'] for a in pre['author_order']]
pos = [ptn.find(n) for n in names]
if -1 in pos: fails.append('G8 author missing in PDF: %s' % [n for n, p in zip(names, pos) if p < 0])
elif pos != sorted(pos): fails.append('G8 author order in PDF differs from preset')
for a in pre['author_order']:
    m = AM['members'][a]
    if m['orcid'] not in re.sub(r'(?<=\d)-\s+(?=\d)', '-', ptn): fails.append('G8 ORCID missing: ' + m['orcid'])
if tex.count(r'\author*[') != 1: fails.append('G8 corresponding author count != 1')
# G9 pdfinfo blank
try:
    pi = subprocess.run(['pdfinfo', PDF], capture_output=True, text=True).stdout
    for k in ('Author', 'Title', 'Subject', 'Keywords'):
        mm = re.search(r'^%s:[ \t]*(.*)$' % k, pi, re.M)
        if mm and mm.group(1).strip(): fails.append('G9 pdfinfo %s not blank' % k)
except FileNotFoundError: fails.append('G9 pdfinfo not found')
# G10 markdown leakage
for s in ('**', '##', '`', '{{', '[@', '@ref', '{#sec'):
    if s in pt or s in clt: fails.append('G10 markdown/token leak in PDF or cover letter: ' + s)
# G11 sync
title = str(meta_get(META, 'title'))
tp = open(TP, encoding='utf-8').read() if os.path.exists(TP) else ''
for where, t in (('PDF', ptn), ('cover letter', norm(clt)), ('title page', norm(tp)), ('txt', norm(txt))):
    if norm(title) not in t: fails.append('G11 title missing/different in ' + where)
ab = re.search(r'^Abstract: (.*)$', txt, re.M)
if not ab or norm(ab.group(1)).replace('-', '')[:200] not in ptn.replace('-', ''): fails.append('G11 abstract text in txt not found in PDF')
# G12 numbers: multiset of numbers in resolved md body == in the compiled text body
md_body = plain('\n\n'.join(open(f, encoding='utf-8').read() for f in sorted(glob.glob(os.path.join(SEC, '[0-9][0-9]_*.md')))), NUM, META)
nums = lambda s: sorted(re.findall(r'(?<![\w.])-?\d+(?:[.,]\d+)?', s))
a = nums(md_body)
b_start = txt.find('\n\n', txt.find('Keywords: ')); b_end = txt.rfind('\n# ' + head)
b = nums(txt[b_start:b_end])
if a != b: fails.append('G12 number multiset of the body differs (md %d vs txt %d)' % (len(a), len(b)))
info.append('G12 numbers in body: md=%d txt=%d' % (len(a), len(b)))
# G13 every bib entry cited
bib = open(os.path.join(R, '01_literature', 'refs_verified.bib'), encoding='utf-8').read()
cited = set(k for g in re.findall(r'\\cite\{([^}]*)\}', tex) for k in g.split(','))
unc = [k for k in re.findall(r'^@\w+\{([^,]+),', bib, re.M) if k not in cited]
if unc: fails.append('G13 uncited bib entries (%d): %s' % (len(unc), unc))
# G14 internal codes / file names
for s in (r'\bF16\b', r'feature_0\d\d', r'f16_', r'\bH30\b', r'\bP09\b', r'\bD1[0-9]\b deviation'):
    for where, t in (('PDF', pt), ('cover letter', clt), ('title page', tp)):
        if re.search(s, t): fails.append('G14 internal code %s in %s' % (s, where))
for f in glob.glob(os.path.join(MS, '*.pdf')) + [os.path.join(H, 'latex_source.zip')]:
    if re.search(r'f16|feature|dung|le_trung', os.path.basename(f), re.I): fails.append('G14 file name leaks code/name: ' + os.path.basename(f))
# G15 tier label
if 'Q1' in VL['tier_label'] or 'Q2 user exception' not in VL['tier_label']: fails.append('G15 venue_lock tier label is not the logged Q2 exception')
print('INFO'); [print(' ', i) for i in info]
print('FAILS', len(fails)); [print(' ', f) for f in fails]
print('RESULT', 'PASS' if not fails else 'FAIL')
sys.exit(1 if fails else 0)
