# -*- coding: utf-8 -*-
# F16: write 03_derived/tables/tab_deviations.tex, the deviation summary asked by investor_results_S2.md R-1.
# Rows are the dated deviation entries of PREREG_P0a_N3.md (D-log) plus the post-data analysis choices that the manuscript labels.
# Each row's short wording is prose (no digits); its timing label is ASSERTED against the D-log text it summarises, so a row cannot
# claim "before any SQL" unless the logged entry says so. Caption comes from 04_manuscript/captions.yaml via mdtex.inline.
# usage: python -I build_deviation_table.py
import os, re, sys
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = os.path.dirname(HERE)
R = os.path.dirname(D3)
sys.path.insert(0, os.path.join(R, "05_build"))
from mdtex import Ctx, inline  # noqa: E402

LOG = open(os.path.join(R, "PREREG_P0a_N3.md"), encoding="utf-8").read()
SECS = os.path.join(R, "04_manuscript", "sections")
MS = "\n".join(open(os.path.join(SECS, f), encoding="utf-8").read() for f in sorted(os.listdir(SECS)) if f.endswith(".md"))
CAP = yaml.safe_load(open(os.path.join(R, "04_manuscript", "captions.yaml"), encoding="utf-8"))

T_PILOT_RESTORE = "After pilot restorations; before any SQL"
T_BEFORE_SQL = "Before any SQL"
T_AFTER_PILOT_SQL = "After pilot SQL; before the grid"
T_GRID = "In the grid; before affected outputs"
T_AFTER = "After grid outputs"
T_AFTER_RULE_FIRST = "After grid outputs; counting rule before the test-suite run"
T_BEFORE_LABEL = "After grid outputs; before any human label"

# (display id, D-log ids checked, kind, change, timing, evidence list). Each evidence item is (where, string): "log" strings must occur
# in the D-log entries or section headers of the listed ids (or of the extra ids given as ("log:Dxx", string)); "ms" strings in the
# manuscript. Every dated D-log entry D1..D24 is covered by at least one row (asserted below; D22/D23 added 2026-12-02, D24 2026-12-02 after Gate I-2 B1).
T_PILOT_ONE_RESTORER = "After one restorer's pilot; before the other's and any SQL"
ROWS = [
    ("D1", ["D1"], "Design", "Questions used without the planned literal repair (native-speaker check unavailable)", T_PILOT_RESTORE,
     [("log", "logged AFTER P0a-core output exists")]),
    ("D2--D6", ["D2", "D3", "D4", "D5", "D6"], "Pilot", "Pilot implementation details: sampling rule, tokenizer sources, prompt without sample rows, "
     "a post-hoc sensitivity, translation decoding", T_PILOT_RESTORE, [("log", "logged AFTER P0a-core output exists")]),
    ("D7", ["D7"], "Design", "Restorer procedure fixed (strip, lower-case, restore, recompose, re-case), so the O0 restorer input equals OFULL",
     T_PILOT_ONE_RESTORER, [("log", "BEFORE any F1b' (yammdd) output exists"), ("log:D8", "no SQL is generated before this choice")]),
    ("D8, D10", ["D8", "D10"], "Design", "Both dedicated restorers made confirmatory; single-restorer promotion rule retired; families enlarged",
     T_PILOT_RESTORE, [("log:D10", "BEFORE any P0b run or any SQL generation")]),
    ("D9", ["D9"], "Design", "Format of the sample rows in the prompt fixed", T_BEFORE_SQL,
     [("log", "BEFORE the sample-row prompt length is measured")]),
    ("D11, D11a", ["D11", "D11a"], "Design", "Restorer cells at O0 defined as copies of OFULL; harm defined for the strip-then-restore pipeline",
     T_BEFORE_SQL, [("log", "committed on its own BEFORE any P0b run")]),
    ("D12", ["D12"], "Design", "Linking rules, prompt template and server settings fixed", T_BEFORE_SQL,
     [("log", "BEFORE any P0b GPU call")]),
    ("D13, D13a", ["D13", "D13a"], "Runtime", "Flash attention forced on for every grid run", T_AFTER_PILOT_SQL,
     [("log", "BEFORE any further F16 GPU call")]),
    ("D14", ["D14"], "Design", "Smallest candidate grid kept as the confirmatory grid; exact call counts and run manifest fixed by script",
     T_AFTER_PILOT_SQL, [("log", "before any GPU call"), ("log", "G4' stays the confirmatory grid")]),
    ("D15(1)", ["D15"], "Design", "Restorers run on the non-pilot questions with the pilot code paths", T_GRID,
     [("log", "BEFORE any output of the steps below exists")]),
    ("D15(2)", ["D15"], "Design", "Generator of the OTONE and OMIX levels specified, after the M1 and M4 outputs at O0 and OFULL existed "
     "and M1 had been scored, and before any OTONE or OMIX output", T_GRID,
     [("score", "M1 scored before D15 commit"), ("log", "details not fixed until now"), ("log", "BEFORE any output of the steps below exists"),
      ("log:D21", "after the M1/M4 F2 outputs"), ("log:D14", "the OMIX25/OMIX50/OTONE level generator")]),
    ("D16", ["D16"], "Runtime", "Model files of M2 and M3 pinned by hash", T_GRID, [("log", "BEFORE any M2/M3 GPU call")]),
    ("D17", ["D17"], "Arm", "F1c question line labelled English instead of Vietnamese", T_GRID, [("log", "BEFORE any F1c SQL call")]),
    ("D18", ["D18"], "Arm added", "Same-model restoration (F1a) added on M1 only", T_GRID,
     [("log", "NO F1a CALL MAY RUN until the user's approval")]),
    ("D19", ["D19"], "Arm dropped", "Second testbed with localised database values dropped", T_GRID,
     [("log", "stated before any analysis of the 4-model grid")]),
    ("D20", ["D20"], "Incident", "Rows written during a server lock race quarantined and regenerated", T_GRID,
     [("log", "before the queue is restarted")]),
    ("D21(a)", ["D21"], "Test", "Pre-specified mixed model for H4 not fitted; sign-flip test used instead", T_AFTER,
     [("log", "AFTER all grid outputs exist")]),
    ("D21(b)", ["D21"], "Analysis", "Word-drop sensitivity of the two restorers computed", T_AFTER,
     [("log", "AFTER all grid outputs exist"), ("log", "D10(iii) sensitivity computed")]),
    ("D22(a)", ["D22"], "Analysis", "H6 error-class rules and readings frozen as post-data choices, before any class or share was computed", T_AFTER,
     [("log", "POST-DATA READINGS, FROZEN"), ("log", "BEFORE any sqlglot class, H6 share or GLMM fit exists")]),
    ("D22(b)", ["D22"], "Test", "Pre-specified mixed model for H4 fitted by Laplace maximum likelihood; sign-flip test kept as sensitivity", T_AFTER,
     [("log", "H4 = THE PRE-REGISTERED GLMM, sign-flip = SENSITIVITY"), ("log", "BEFORE any sqlglot class, H6 share or GLMM fit exists")]),
    ("D23", ["D23"], "Metric added", "Test-suite accuracy added as a secondary, descriptive metric; test databases on which the gold query "
     "fails are dropped per question and counted", T_AFTER_RULE_FIRST,
     [("log", "BEFORE the full re-scoring run started"), ("log", "paragraph (3) (observed counts) was written AFTER the run"),
      ("log", "secondary, descriptive metric"), ("log", "no confirmatory claim is moved to TS")]),
    ("D24", ["D24"], "Validation", "Planned two-rater audit of the H6 classes replaced by a blind single-rater (native-speaker author) "
     "validation of the automatic classifier against its hidden labels; no inter-rater reliability claimed",
     T_BEFORE_LABEL, [("log", "BEFORE any human label exists"), ("log", "the user (first author, native Vietnamese speaker) is the SOLE human rater"),
                      ("log", "NOT inter-rater reliability"), ("log", "the rater labels without seeing the automatic class")]),
    ("text only", [], "Analysis", "H2 linear-trend test; H5 test level, family and statistic", T_AFTER,
     [("ms", "only the statistic of a post-data test for a decreasing trend"), ("ms", "were chosen after the data and are post-data choices")]),
]


def score_before_d15():
    # S2 round-5 fix 1: the "M1 had been scored" wording of D15(2) is asserted against the first SCORE_DONE M1 time in the released
    # g4p_score_stdout.txt and the D15 commit time in 03_derived/git_timing_stdout.txt (same +07:00 local clock); M4 scoring still ran.
    L = open(os.path.join(R, "evidence", "grid", "g4p_score_stdout.txt"), encoding="utf-8").read().splitlines()
    done = {m: next(x.split()[-1] for x in L if x.startswith("SCORE_DONE %s " % m)) for m in ("M1", "M4")}
    G = open(os.path.join(D3, "git_timing_stdout.txt"), encoding="utf-8").read().splitlines()
    d15 = next(g.split()[1] for g in G if "PREREG D15" in g)
    assert d15.endswith("+07:00") and done["M1"][:10] == d15[:10] == done["M4"][:10]
    assert done["M1"][11:19] < d15[11:19] < done["M4"][11:19], (done, d15)
    return True


def entry(did):
    m = re.search(r"^- %s\b.*$" % re.escape(did), LOG, re.M)
    assert m, "D-log entry %s not found" % did
    return m.group(0)


def section_of(did):
    pos = re.search(r"^- %s\b" % re.escape(did), LOG, re.M).start()
    return LOG[:pos].rsplit("\n## ", 1)[-1].split("\n", 1)[0]


def text_of(ids):
    return "\n".join(entry(i) + "\n" + section_of(i) for i in ids)


logged = set(re.findall(r"^- (D\d+)\b", LOG, re.M))
covered = set()
rows = []
for ref, ids, kind, change, timing, evs in ROWS:
    assert not re.search(r"(?<![A-Za-z])\d", change + timing + kind), change  # labels O0, F1c, H4, G4' allowed; no bare numbers
    for where, ev in evs:
        if where == "score":
            assert "M1 had been scored" in change and score_before_d15(), (ref, ev)
        elif where == "ms":
            assert ev in MS, (change, ev)
        else:
            src = text_of([where.split(":", 1)[1]]) if ":" in where else text_of(ids)
            assert ev in src, (ref, ev)
    covered.update(i for i in ids if re.fullmatch(r"D\d+", i))
    rows.append("%s & %s & %s & %s\\\\" % (ref, kind, change, timing))
assert covered == logged and {"D%d" % k for k in range(1, 25)} <= logged, ("uncovered D-log entries", sorted(logged - covered), sorted(covered - logged))

C = Ctx({}, {}, set(), CAP, False)
cap = CAP["tab:deviations"]
assert not re.search(r"\d", cap)
capt = inline(cap, C)
assert not C.errors, C.errors
for part in ("(c)", "(d)", "(e)"):
    assert part in entry("D21"), part
note = ("Every dated deviation entry of the version-controlled protocol file is listed, summarised, with the pilot details grouped; "
        "entries D21(c)--(e) only add an integrity manifest, a log note and labels and change no analysis. \\emph{text only} marks a "
        "post-data choice that is labelled in the text but has no dated entry. Pilot outputs are from the pilot subset, which lies "
        "inside the confirmatory question set.")
t = [r"\begin{table}[!tp]", r"\centering", r"\fontsize{7}{8}\selectfont\setlength{\tabcolsep}{2.5pt}"  # Gate I-2 B2: scriptsize (9pt in sn-jnl) overflowed the page into the folio,
     r"\caption{%s}\label{tab:deviations}" % capt,
     r"\begin{tabular}{@{}l l >{\raggedright\arraybackslash}p{0.50\linewidth} >{\raggedright\arraybackslash}p{0.22\linewidth}@{}}", r"\toprule",
     r"Entry & Kind & Change & Logged\\", r"\midrule"] + rows + [r"\bottomrule", r"\end{tabular}",
     r"\par\smallskip\parbox{\linewidth}{\fontsize{7}{8}\selectfont %s}" % note, r"\end{table}"]
p = os.path.join(D3, "tables", "tab_deviations.tex")
open(p, "w", encoding="utf-8", newline="\n").write("\n".join(t) + "\n")
print("wrote", os.path.relpath(p, R), "rows", len(rows))
