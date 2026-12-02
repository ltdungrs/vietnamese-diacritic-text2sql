# -*- coding: utf-8 -*-
# mdtex.py - shared Markdown -> LaTeX / plain-text conversion and THE single word-count rule for the F16 -> JIIS manuscript.
# Imported by build_all.py and verify_gates.py (one committed counting rule, RESEARCH_EXPERIENCE c-14..c-17). Adapted from the H30 build helpers.
# Token grammar inside 04_manuscript/sections/*.md:
#   {{m:id}}         number from 03_derived/metrics.json (flat {id: preformatted string}); never type a number by hand
#   {{meta:key}}     text from 00_meta/submission_meta.yaml (top level or declarations.*)
#   [@k1; @k2]       citation(s) from 01_literature/refs_verified.bib
#   @ref(tab:x) / @ref(fig:x) / @ref(sec:x)   cross-references; a line holding ONLY @ref(tab:x) or @ref(fig:x) places the float
#   # Heading {#sec:x}   section with label
import re, unicodedata


class Ctx:
    def __init__(self, num, meta, bibkeys, captions, draft):
        self.num, self.meta, self.bibkeys, self.captions, self.draft = num, meta, bibkeys, captions, draft
        self.errors, self.pending, self.used_m, self.used_cites, self.floats = [], set(), [], set(), []


def tex_escape(s):
    return (s.replace('\\', r'\textbackslash{}').replace('&', r'\&').replace('%', r'\%').replace('$', r'\$').replace('#', r'\#')
            .replace('_', r'\_').replace('{', r'\{').replace('}', r'\}').replace('~', r'\textasciitilde{}').replace('^', r'\^{}'))


def meta_get(meta, key):
    if key in meta: return meta[key]
    d = meta.get('declarations') or {}
    return d.get(key)


def is_pending(v):
    return v is None or v == [] or (isinstance(v, str) and re.match(r'^(TBD|NOT RELEASED|\[)', v.strip()) is not None)


def inline(s, C):
    keep = []

    def stash(x):
        keep.append(x); return '\x00%d\x00' % (len(keep) - 1)

    def num(m):
        k = m.group(1); C.used_m.append(k)
        if k in C.num:
            v = str(C.num[k])
            sm = re.match(r'^([-+<])(\d[\d.,]*)$', v)
            if sm:  # S2 r2 fix 6: math sign glued to the number (no line break between sign and digits), as in the tables
                return stash({'-': '$-$' + r'\nobreak{}', '+': '$+$' + r'\nobreak{}', '<': '$<$~'}[sm.group(1)] + sm.group(2))  # review 2026-12-02: 'p < 0.001' spaced
            return stash(re.sub(r'(?<!\\)_', r'\\_', v))
        if C.draft: C.pending.add('m:' + k); return stash(r'\fbox{\scriptsize m:%s}' % tex_escape(k))
        C.errors.append('unresolved number token ' + k); return stash('??' + k + '??')

    def meta(m):
        k = m.group(1); v = meta_get(C.meta, k)
        if is_pending(v):
            if C.draft: C.pending.add('meta:' + k); return stash(r'\fbox{\scriptsize PENDING meta:%s}' % tex_escape(k))
            C.errors.append('unresolved meta token ' + k); return stash('??' + k + '??')
        return stash(tex_escape(str(v)))

    def cite(m):
        ks = [k.strip().lstrip('@') for k in m.group(1).split(';')]
        for k in ks:
            C.used_cites.add(k)
            if k not in C.bibkeys: C.errors.append('unknown citekey ' + k)
        return stash(r'\cite{%s}' % ','.join(ks))
    s = re.sub(r'`([^`]+)`', lambda m: stash(r'\texttt{' + tex_escape(m.group(1)) + '}'), s)
    s = re.sub(r'\$([^$]+)\$', lambda m: stash('$' + m.group(1) + '$'), s)
    s = re.sub(r'\{\{m:([A-Za-z0-9_]+)\}\}', num, s)
    s = re.sub(r'\{\{meta:([A-Za-z0-9_]+)\}\}', meta, s)
    s = re.sub(r'\[(@[^\]]+)\]', cite, s)
    s = re.sub(r'@ref\(tab:([a-z0-9_]+)\)', lambda m: stash(r'Table~\ref{tab:%s}' % m.group(1)), s)
    s = re.sub(r'@ref\(fig:([a-z0-9_]+)\)', lambda m: stash(r'Fig.~\ref{fig:%s}' % m.group(1)), s)
    s = re.sub(r'@ref\((sec:[a-z0-9_]+)\)', lambda m: stash(r'Section~\ref{%s}' % m.group(1)), s)
    s = tex_escape(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'\\textbf{\1}', s)
    s = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'\\emph{\1}', s)
    for a, b in (('\u2013', '--'), ('\u2014', '---'), ('\u2212', '$-$'), ('\u00d7', r'$\times$'), ('\u2265', r'$\geq$'), ('\u2264', r'$\leq$'),
                 ('\u2192', r'$\rightarrow$'), ('\u2032', r"$'$"),('\u0394', r'$\Delta$'), ('\u201c', '``'), ('\u201d', "''")):
        s = s.replace(a, b)
    return re.sub('\x00(\\d+)\x00', lambda m: keep[int(m.group(1))], s)


def float_tex(kind, name, C, tables_dir, figs_dir, os):
    C.floats.append('%s:%s' % (kind, name))
    cap = C.captions.get('%s:%s' % (kind, name))
    if cap is None:
        C.errors.append('no caption for %s:%s in captions.yaml' % (kind, name)); cap = 'MISSING CAPTION'
    if re.search(r'\d', cap): C.errors.append('caption %s:%s contains a digit (numbers must come from tables/metrics)' % (kind, name))
    capt = inline(cap, C)
    if kind == 'tab':
        p = os.path.join(tables_dir, 'tab_%s.tex' % name)
        if os.path.exists(p): return r'\input{tab_%s.tex}' % name, p
        if C.draft:
            C.pending.add('table tab_%s.tex' % name)
            # sn-jnl stores the table caption/label until a tabular is set, so the placeholder must contain one
            return (r'\begin{table}[t]\caption{%s}\label{tab:%s}\centering\begin{tabular}{c}\hline PLACEHOLDER: 03\_derived/tables/tab\_%s.tex not generated yet\\\hline\end{tabular}\end{table}' % (capt, name, tex_escape(name))), None
        C.errors.append('missing table file ' + p); return '', None
    p = os.path.join(figs_dir, 'fig_%s.png' % name)
    if os.path.exists(p):
        return r'\begin{figure}[t]\centering\includegraphics[width=0.9\linewidth]{fig_%s.png}\caption{%s}\label{fig:%s}\end{figure}' % (name, capt, name), p
    if C.draft:
        C.pending.add('figure fig_%s.png' % name)
        return (r'\begin{figure}[t]\centering\fbox{\parbox{0.8\linewidth}{\centering PLACEHOLDER: 03\_derived/figures/fig\_%s.png not generated yet}}\caption{%s}\label{fig:%s}\end{figure}' % (tex_escape(name), capt, name)), None
    C.errors.append('missing figure file ' + p); return '', None


def md_to_tex(md, C, tables_dir, figs_dir):
    import os
    out, para, inlist, assets = [], [], False, []

    def flush():
        nonlocal para
        if para: out.append(inline(' '.join(para), C) + '\n'); para = []
    for line in md.split('\n'):
        if line.strip().startswith('<!--'): continue
        m = re.match(r'^(#{1,3})\s+(.*?)(\s*\{#([a-z0-9_:]+)\})?$', line)
        if m:
            flush()
            if inlist: out.append(r'\end{itemize}'); inlist = False
            cmd = {1: 'section', 2: 'subsection', 3: 'subsubsection'}[len(m.group(1))]
            out.append('\\%s{%s}%s' % (cmd, inline(m.group(2), C), '\\label{%s}' % m.group(4) if m.group(4) else '')); continue
        fm = re.match(r'^@ref\((tab|fig):([a-z0-9_]+)\)$', line.strip())
        if fm:
            flush(); t, a = float_tex(fm.group(1), fm.group(2), C, tables_dir, figs_dir, os); out.append(t)
            if a: assets.append(a)
            continue
        lm = re.match(r'^- (.*)$', line)
        if lm:
            flush()
            if not inlist: out.append(r'\begin{itemize}'); inlist = True
            out.append(r'\item ' + inline(lm.group(1), C)); continue
        if not line.strip():
            flush()
            if inlist: out.append(r'\end{itemize}'); inlist = False
            continue
        if inlist: out[-1] += ' ' + inline(line.strip(), C); continue
        para.append(line.strip())
    flush()
    if inlist: out.append(r'\end{itemize}')
    return '\n'.join(out), assets


def plain(md, num=None, meta=None, keep_meta=True):
    """Plain text of a Markdown section (tokens resolved where possible). Used for the .txt output and for counting."""
    num = num or {}
    md = '\n'.join(l for l in md.split('\n') if not l.strip().startswith('<!--') and not re.match(r'^\s*@ref\((tab|fig):[a-z0-9_]+\)\s*$', l))
    md = re.sub(r'\$([^$]+)\$', lambda m: m.group(1).replace('\\', ''), md)
    s = re.sub(r'\{\{m:([A-Za-z0-9_]+)\}\}', lambda m: re.sub(r'^<(?=\d)', '< ', str(num.get(m.group(1), '[m:%s]' % m.group(1)))).replace('$-$', '-').replace('\\_', '_'), md)
    if keep_meta and meta is not None:
        s = re.sub(r'\{\{meta:([A-Za-z0-9_]+)\}\}', lambda m: str(meta_get(meta, m.group(1))), s)
    else:
        s = re.sub(r'\{\{meta:([A-Za-z0-9_]+)\}\}', '', s)
    s = re.sub(r'\[(@[^\]]+)\]', lambda m: '[' + ', '.join(k.strip().lstrip('@') for k in m.group(1).split(';')) + ']', s)
    s = re.sub(r'@ref\(([^)]+)\)', r'\1', s)
    return re.sub(r'\{#[^}]+\}', '', s)


def words(txt):
    """THE word-count rule (committed 2026-12-01): word = token starting with a letter/digit; citation brackets, markup and
    unresolved [m:id] placeholders are each one token at most; {{meta:...}} insertions are excluded from section counts."""
    return len(re.findall(r"[A-Za-z0-9\u00C0-\u1EF9][A-Za-z0-9\u00C0-\u1EF9'.,%/-]*", re.sub(r'[#*`>|\[\]()]', ' ', txt)))


ACC = {'\u0301': "'", '\u0300': '`', '\u0308': '"', '\u0302': '^', '\u0303': '~', '\u0327': 'c ', '\u030c': 'v '}


def bib_sanitize(t):
    out = []
    for ch in unicodedata.normalize('NFD', t):
        if ch in ACC and out:
            base = out.pop(); out.append('{\\%s%s}' % (ACC[ch], base))
        elif unicodedata.category(ch) == 'Mn':
            raise ValueError('combining mark U+%04X in bib has no LaTeX mapping; extend ACC' % ord(ch))
        else:
            out.append(ch)
    t = ''.join(out).replace('\u2013', '--').replace('\u2014', '---')
    # titles kept exactly as in the verified record (sn-mathphys-num would lower-case proper nouns such as language names)
    t = re.sub(r'^(  title = \{)(.*)(\},?)$', lambda m: m.group(1) + '{' + m.group(2) + '}' + m.group(3), t, flags=re.M)
    # sn-mathphys-num prints 'Publisher, ???' for proceedings entries with a publisher but no address (H30 finding): drop publisher there
    ents = re.split(r'(?m)^(?=@)', t)
    t = ''.join(re.sub(r'(?m)^  publisher = \{.*\},?\n', '', e) if e.startswith('@inproceedings') else e for e in ents)
    return t
