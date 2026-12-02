# -*- coding: utf-8 -*-
# F16 S2 round-2 fix 1 (double rounding): re-execute the frozen evidence/grid/g4p_analyze.py in-process with ONLY its print precision raised
# (.4f -> .10f, .4g -> .12g, recovered-share .3f -> .10f). Same inputs, same seed, same RNG call order, so every number is the same computation.
# Writes 03_derived/g4p_analyze_hiprec_stdout.txt and asserts that every numeric token, re-formatted with the frozen format, reproduces the frozen
# evidence/grid/g4p_analyze_stdout.txt token by token (so the high-precision file is the frozen analysis, not a re-implementation).
# usage: python -I g4p_analyze_hiprec.py
import os, re, io, sys, contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
SRC = os.path.join(GRID, "g4p_analyze.py")
FROZEN = os.path.join(GRID, "g4p_analyze_stdout.txt")
OUT = os.path.join(TOPIC, "03_derived", "g4p_analyze_hiprec_stdout.txt")

code = open(SRC, encoding="utf-8").read()
subs = [(":+.4f}", ":+.10f}"), (":.4f}", ":.10f}"), (":.4g}", ":.12g}"), (":.3f}; McNemar", ":.10f}; McNemar")]
for a, b in subs:
    assert a in code, a
    code = code.replace(a, b)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    exec(compile(code, SRC, "exec"), {"__name__": "__main__", "__file__": SRC})
hi = buf.getvalue().splitlines()
fz = open(FROZEN, encoding="utf-8").read().splitlines()
assert len(hi) == len(fz), (len(hi), len(fz))
TOK = re.compile(r"[-+]?(?:\d+\.\d+|\d+)(?:e[-+]?\d+)?|nan")
FMTS = (".4f", "+.4f", ".3f", ".4g", ".3g", ".1f", "+.1f")
nchk = 0
for j, (h, f) in enumerate(zip(hi, fz), 1):
    th, tf = TOK.findall(h), TOK.findall(f)
    assert len(th) == len(tf), (j, h, f)
    for a, b in zip(th, tf):
        if a == b:
            continue
        x = float(a)
        assert any(format(x, s) == b for s in FMTS), f"line {j}: hiprec {a} does not round to frozen {b}"
        nchk += 1
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    fh.write("\n".join(hi) + "\n")
print(f"OK lines={len(hi)} reformatted tokens checked against frozen stdout={nchk} -> {os.path.relpath(OUT, TOPIC)}")
