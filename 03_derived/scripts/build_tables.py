# -*- coding: utf-8 -*-
# F16: write 03_derived/tables/tab_<name>.tex for every table float placed in 04_manuscript/sections (@ref(tab:x) on its own line).
# Every cell is a metrics.json id (already formatted by make_metrics.py); nothing is typed or recomputed here. Captions come verbatim from
# 04_manuscript/captions.yaml through 05_build/mdtex.inline (same renderer as the build), and caption + label sit INSIDE the table float.
# usage: python -I build_tables.py
import os, re, sys, glob, json
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = os.path.dirname(HERE)
R = os.path.dirname(D3)
sys.path.insert(0, os.path.join(R, "05_build"))
from mdtex import Ctx, inline  # noqa: E402

N = json.load(open(os.path.join(D3, "metrics.json"), encoding="utf-8"))
CAP = yaml.safe_load(open(os.path.join(R, "04_manuscript", "captions.yaml"), encoding="utf-8"))
C = Ctx(N, {}, set(), CAP, False)
OUT = os.path.join(D3, "tables")
MODELS = ("m1", "m2", "m3", "m4")
USED = set()


def v(i):
    USED.add(i)
    s = N[i]
    return s.replace("<", "$<$").replace("-", "$-$") if re.match(r"^[-+<]?[\d.,]+$", s) else s


def opt(i, dflt="--"):
    return v(i) if i in N else dflt


def ci(lo, hi):
    return "[%s, %s]" % (v(lo), v(hi))


def caption(key):
    cap = CAP[key]
    assert not re.search(r"\d", cap), key
    t = inline(cap, C)
    assert not C.errors, C.errors
    return t


def table(name, colspec, head, rows, notes, size=r"\footnotesize"):
    t = [r"\begin{table}[t]", r"\centering", size, r"\caption{%s}\label{tab:%s}" % (caption("tab:" + name), name),
         r"\begin{tabular}{%s}" % colspec, r"\toprule", head + r"\\", r"\midrule"]
    t += rows
    t += [r"\bottomrule", r"\end{tabular}"]
    if notes:
        t += [r"\par\smallskip\parbox{\linewidth}{\scriptsize %s}" % notes]
    t += [r"\end{table}"]
    p = os.path.join(OUT, "tab_%s.tex" % name)
    open(p, "w", encoding="utf-8", newline="\n").write("\n".join(t) + "\n")
    return p


ARMS = (("f0", "F0 (no repair)"), ("f2", "F2 (DFL)"), ("f1b", "F1b (restorer)"), ("f1bp", "F1b$'$ (restorer)"), ("f1c", "F1c (MT)"),
        ("f1a", "F1a (self-restore)"))
LVLS = ("o0", "otone", "omix25", "omix50", "ofull")


def tab_ex_cells():
    rows = []
    for m in MODELS:
        first = True
        for a, lab in ARMS:
            cells = []
            for l in LVLS:
                i = "ex_%s_%s_%s" % (m, a, l)
                if a in ("f1b", "f1bp") and l == "o0":
                    cells.append(v("ex_%s_%s_ofull" % (m, a)) + r"$^{\dagger}$")
                else:
                    cells.append(opt(i))
            if all(c == "--" for c in cells):
                continue
            rows.append("%s & %s & %s\\\\" % (m.upper() if first else "", lab, " & ".join(cells)))
            first = False
        if m != MODELS[-1]:
            rows.append(r"\addlinespace")
    notes = (r"EX over the $n=%s$ development questions (%s databases), primary generation run. "
             r"$^{\dagger}$Copy of the OFULL cell: the restorer output does not depend on the input orthography, so this cell is not generated and not tested. "
             r"-- = cell not in the design. Differences in the text are computed from exact counts before rounding." % (v("n_t1"), v("n_t1_dbs")))
    return table("ex_cells", "llccccc", r"Model & Arm & O0 & OTONE & OMIX25 & OMIX50 & OFULL", rows, notes)


def tab_h1():
    rows = []
    for m in MODELS:
        rows.append(" & ".join([m.upper(), v("h1_%s_ex_o0" % m), v("h1_%s_ex_ofull" % m),
                                v("h1_%s_delta_pp" % m) + " " + ci("h1_%s_ci_lo" % m, "h1_%s_ci_hi" % m), ci("h1_%s_cidb_lo" % m, "h1_%s_cidb_hi" % m),
                                "%s / %s" % (v("h1_%s_n10" % m), v("h1_%s_n01" % m)), v("h1_%s_p_holm" % m),
                                "%s / %s" % (v("noise_%s_o0_flip" % m), v("noise_%s_ofull_flip" % m))]) + r"\\")
    head = (r"& \multicolumn{2}{c}{EX (\%%)} & $\Delta$ (pp) & DB-cluster & & & Flip (\%%)\\ \cmidrule(lr){2-3}"
            r"Model & O0 & OFULL & [paired %s\%% CI] & %s\%% CI & $n_{10}$ / $n_{01}$ & $p_{\mathrm{Holm}}$ & O0 / OFULL" % (v("ci_level"), v("ci_level")))
    notes = (r"$\Delta$ = EX(OFULL) $-$ EX(O0), computed with its interval from exact counts before rounding; intervals from %s bootstrap resamples over questions (paired) or over databases (DB-cluster). "
             r"$n_{10}$ / $n_{01}$: questions correct only at O0 / only at OFULL; $p_{\mathrm{Holm}}$: exact two-sided McNemar test, Holm-adjusted over the four models. "
             r"Flip: noise floor, share of the $n=%s$ repeat questions whose EX is not constant over %s runs."
             % (v("bootstrap_b"), v("n_pilot"), v("n_repeats")))
    return table("h1", "lccccccc", head, rows, notes, size=r"\footnotesize\setlength{\tabcolsep}{4pt}")


def tab_repair():
    rows = [r"\multicolumn{9}{l}{\textit{(a) Per model, OFULL; pp}}\\"]
    for m in MODELS:
        rows.append(" & ".join([m.upper(), v("h4_%s_gain_ofull_pp" % m), v("h4_%s_did_pp" % m),
                                v("rest_%s_f1b_recovery_pp" % m), v("rest_%s_f1b_harm_pp" % m) + " " + ci("rest_%s_f1b_harm_ci_lo" % m, "rest_%s_f1b_harm_ci_hi" % m),
                                v("rest_%s_f1bp_recovery_pp" % m), v("rest_%s_f1bp_harm_pp" % m) + " " + ci("rest_%s_f1bp_harm_ci_lo" % m, "rest_%s_f1bp_harm_ci_hi" % m),
                                v("h5a_%s_f1b_diff_pp" % m), v("h5a_%s_f1bp_diff_pp" % m)]) + r"\\")
    rows += [r"\midrule", r"\multicolumn{9}{l}{\textit{(b) Hypothesis tests, OFULL ($^{\ast}$H4 sign-flip: sensitivity to the pre-specified mixed model)}}\\",
             r"Test & \multicolumn{2}{l}{Contrast} & \multicolumn{2}{c}{$\Delta$ (pp) [%s\%% CI]} & \multicolumn{2}{c}{$p$} & \multicolumn{2}{c}{$p_{\mathrm{Holm}}$}\\" % v("ci_level"),
             r"\midrule"]
    pooled = ((r"H4$^{\ast}$", "DFL DiD", "h4_did_pp", "h4_ci_lo", "h4_ci_hi", "h4_p", None),
              ("H5a", "F2 $-$ F1b", "h5a_f1b_diff_pp", "h5a_f1b_ci_lo", "h5a_f1b_ci_hi", "h5a_f1b_p", "h5a_f1b_p_holm"),
              ("H5a", "F2 $-$ F1b$'$", "h5a_f1bp_diff_pp", "h5a_f1bp_ci_lo", "h5a_f1bp_ci_hi", "h5a_f1bp_p", "h5a_f1bp_p_holm"),
              ("H5b", "F2 $-$ F1c", "h5b_diff_pp", "h5b_ci_lo", "h5b_ci_hi", "h5b_p", "h5b_p_holm"),
              ("H5c", "F1b $-$ F1a, M1", "h5c_m1_f1b_diff_pp", "h5c_m1_f1b_ci_lo", "h5c_m1_f1b_ci_hi", "h5c_m1_f1b_p", "h5c_m1_f1b_p_holm"),
              ("H5c", "F1b$'$ $-$ F1a, M1", "h5c_m1_f1bp_diff_pp", "h5c_m1_f1bp_ci_lo", "h5c_m1_f1bp_ci_hi", "h5c_m1_f1bp_p", "h5c_m1_f1bp_p_holm"))
    for t, lab, d, lo, hi, p, ph in pooled:
        rows.append(r"%s & \multicolumn{2}{l}{%s} & \multicolumn{2}{c}{%s %s} & \multicolumn{2}{c}{%s} & \multicolumn{2}{c}{%s}\\" % (
            t, lab, v(d), ci(lo, hi), v(p), v(ph) if ph else "--"))
    head = (r" & \multicolumn{2}{c}{F2 (DFL)} & \multicolumn{2}{c}{F1b} & \multicolumn{2}{c}{F1b$'$} & \multicolumn{2}{c}{F2 $-$ rest.}\\"
            r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}"
            r"Model & Gain & DiD & Recov. & Harm O0 [CI] & Recov. & Harm O0 [CI] & F1b & F1b$'$")
    notes = (r"Differences and intervals are computed from exact counts before rounding. Gain = EX(F2) $-$ EX(F0) at OFULL; DiD = Gain at OFULL $-$ Gain at O0. Recov. = EX(restorer) $-$ EX(F0) at OFULL. "
             r"Harm O0 = EX(restorer cell at O0) $-$ EX(F0 at O0), the harm of the strip-then-restore pipeline applied to intact input. "
             r"$^{\ast}$H4 sensitivity: DiD pooled over the four models, sign-flip permutation test over questions, chosen after the data; "
             r"the confirmatory H4 test is the pre-specified binomial mixed model (log odds ratio of the orthography-by-DFL interaction %s, %s\%% CI [%s, %s], $p$ = %s). "
             r"H4 is not in the H5 family and is not Holm-adjusted. "
             r"H5 family (five tests, Holm-adjusted within the family; level, family and test statistic chosen after the data): "
             r"H5a and H5b pooled over the four models, H5c on M1 only. All five use a two-sided sign-flip test over questions on the "
             r"per-question EX difference, with %s random sign flips for H5a and H5b and exact enumeration for H5c, where it equals "
             r"the exact McNemar test." % (v("h4_glmm_logor"), v("ci_level"), v("h4_glmm_ci_lo"), v("h4_glmm_ci_hi"), v("h4_glmm_p"), v("bootstrap_b")))
    return table("repair", "lcccccccc", head, rows, notes, size=r"\scriptsize\setlength{\tabcolsep}{2pt}")


def placed_tables():
    md = "\n".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(R, "04_manuscript", "sections", "*.md")))
    return sorted(set(re.findall(r"^@ref\(tab:([a-z0-9_]+)\)\s*$", md, re.M)))


def main():
    os.makedirs(OUT, exist_ok=True)
    made = {"ex_cells": tab_ex_cells, "h1": tab_h1, "repair": tab_repair}
    want = placed_tables()
    ext = {"deviations": "build_deviation_table.py"}  # placed table written by its own builder (asserted against the D-log there)
    for n in set(want) & set(ext):
        assert os.path.exists(os.path.join(OUT, "tab_%s.tex" % n)), f"run {ext[n]} first"
    assert set(want) <= set(made) | set(ext), f"placed tables without a builder: {set(want) - set(made) - set(ext)}"
    for n in sorted(made):
        p = made[n]()
        print("wrote", os.path.relpath(p, R).replace("\\", "/"))
    print("placed tables", want, "| metrics ids used", len(USED))
    json.dump(sorted(USED), open(os.path.join(OUT, "tables_metric_ids.json"), "w", encoding="utf-8", newline="\n"), indent=0)
    print("DONE")


if __name__ == "__main__":
    main()
