# -*- coding: utf-8 -*-
# F16 S2 r2 fix 4 (runner side): show that for the single-model H5c tests the exact (fully enumerated) two-sided sign-flip test on per-question
# EX differences equals the exact McNemar p stored by analyze_extra.py, so the H5 family can name ONE statistic (sign-flip over questions):
# Monte Carlo B for the pooled H5a/H5b, exact enumeration for H5c. Reads only evidence/grid flags + manifest and 03_derived/analyze_extra.json.
# usage: python -I h5c_signflip_equiv.py
import os, csv, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, "g4p_manifest.csv"), encoding="utf-8"))}
EX = {}
for f in ("g4p_flags_M1.csv", "g4p_flags_M1f1a.csv"):
    for r in csv.DictReader(open(os.path.join(GRID, f), encoding="utf-8")):
        c = man[r["call_id"]]
        if c["model"] == "M1" and c["run"] == "r0" and c["level"] == "OFULL" and c["item_set"] == "T1":
            EX[(c["arm"], int(c["idx"]))] = int(r["ex"])
items = sorted({i for a, i in EX if a == "F1a"})
X = json.load(open(os.path.join(TOPIC, "03_derived", "analyze_extra.json"), encoding="utf-8"))
for arm, key in (("F1b", "h5c_f1b_ofull"), ("F1bp", "h5c_f1bp_ofull")):
    d = np.array([EX[(arm, i)] - EX[("F1a", i)] for i in items])
    n10, n01 = int((d == 1).sum()), int((d == -1).sum())
    n, s = n10 + n01, abs(n10 - n01)
    p_enum = sum(math.comb(n, x) for x in range(n + 1) if abs(2 * x - n) >= s) / 2 ** n
    p_mcn = min(1.0, 2 * sum(math.comb(n, j) for j in range(min(n10, n01) + 1)) / 2 ** n)
    sf = np.random.default_rng(20261128).choice([-1.0, 1.0], size=(10000, len(d)))
    p_mc = (np.sum(np.abs((sf * d).mean(axis=1)) >= abs(d.mean())) + 1) / 10001
    stored = X[key]["p_P1_signflip"]
    print(f"{key}: n_items={len(items)} n10={n10} n01={n01} | exact sign-flip (enumerated) p={p_enum:.10g} | exact McNemar p={p_mcn:.10g} "
          f"| metrics.json source (analyze_extra p_P1_signflip slot) p={stored:.10g} | Monte Carlo sign-flip B=10000 p={p_mc:.4g}")
    assert abs(p_enum - p_mcn) < 1e-15 and abs(p_enum - stored) < 1e-15
print("H5a/H5b: pooled two-sided sign-flip over questions on the 4-model mean difference, Monte Carlo B=10000 (analyze_extra.py signflip()).")
print("H5c: the value used is the exact McNemar p, which equals the exactly enumerated sign-flip p (asserted above).")
print("DONE")
