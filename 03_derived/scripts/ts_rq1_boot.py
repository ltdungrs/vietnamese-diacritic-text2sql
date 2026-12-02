# -*- coding: utf-8 -*-
# F16 (PREREG D23): RQ1 under test-suite accuracy (TS), secondary/descriptive. Reads 03_derived/testsuite/ts_flags_M*.csv (per-call TS and EX)
# and evidence/grid/g4p_manifest.csv (idx, db_id) read-only; evidence/grid is not modified.
# Per model, F0 r0 on T1: delta = acc(OFULL) - acc(O0) (sign convention of the H1 block of g4p_analyze.py), exact McNemar two-sided,
# paired item bootstrap 95% CI with the SAME resampling matrix as g4p_analyze.py (B=10000, seed 20261128, first draw rng.integers(0,n,(B,n))
# over sorted T1 idx), so the EX CI printed here must reproduce the H1 EX CI (asserted against 03_derived/g4p_analyze_hiprec_stdout.txt).
# Also: TS accuracy per r0 cell (model x arm x level) and the EX-TS gap over all r0 cells (min/max), and the TS-EX drop difference per model.
# usage: python -I ts_rq1_boot.py
import os, re, csv, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = os.path.abspath(os.path.join(HERE, ".."))
TOPIC = os.path.abspath(os.path.join(D3, ".."))
TSD = os.path.join(D3, "testsuite")
B, SEED, MODELS = 10000, 20261128, ("M1", "M2", "M3", "M4")


def rel(p):
    return os.path.relpath(p, TOPIC).replace("\\", "/")


def mcnemar(a, b):
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n = n10 + n01
    if n == 0:
        return n10, n01, 1.0
    k = min(n10, n01)
    return n10, n01, min(1.0, 2 * sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n)


def main():
    man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(TOPIC, "evidence", "grid", "g4p_manifest.csv"), encoding="utf-8"))}
    TS, EX, DB = {}, {}, {}
    srcs = [os.path.join(TSD, f"ts_flags_{m}.csv") for m in MODELS + ("M1f1a",)]
    for p in srcs:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            c = man[r["call_id"]]
            k = (c["model"], c["arm"], c["level"], c["run"], int(c["idx"]))
            assert r["call_id"].split("|")[:4] == list(k[:4]), r["call_id"]
            TS[k], EX[k] = int(r["ts"]), int(r["ex"])
            DB[int(c["idx"])] = c["db_id"]
    T1 = sorted({k[4] for k in TS})
    rng = np.random.default_rng(SEED)
    IDX_B = rng.integers(0, len(T1), size=(B, len(T1)))
    rng.integers(0, 200, size=(B, 200))  # PIDX_B draw of g4p_analyze.py (kept so CL_B below matches its stream)
    dbs = sorted(set(DB[i] for i in T1))
    CL_B = rng.integers(0, len(dbs), size=(B, len(dbs)))
    db_of = np.array([dbs.index(DB[i]) for i in T1])
    groups = [np.where(db_of == g)[0] for g in range(len(dbs))]
    print("T1 items", len(T1), "dbs", len(dbs), "B", B, "seed", SEED, "calls", len(TS))
    out = {}
    src = [rel(p) for p in srcs] + ["evidence/grid/g4p_manifest.csv"]
    hip = open(os.path.join(D3, "g4p_analyze_hiprec_stdout.txt"), encoding="utf-8").read()
    print("\n== RQ1 under TS and EX: F0 r0, delta = acc(OFULL) - acc(O0), paired on T1 ==")
    for m in MODELS:
        for name, d in (("ts", TS), ("ex", EX)):
            a0 = np.array([d[(m, "F0", "O0", "r0", i)] for i in T1], dtype=float)
            a1 = np.array([d[(m, "F0", "OFULL", "r0", i)] for i in T1], dtype=float)
            diff = a1 - a0
            bs = diff[IDX_B].mean(axis=1)
            lo, hi = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
            cl = np.empty(B)
            for b in range(B):
                cl[b] = diff[np.concatenate([groups[g] for g in CL_B[b]])].mean()
            clo, chi = np.percentile(cl, 2.5), np.percentile(cl, 97.5)
            n10, n01, p = mcnemar(a0, a1)
            k0, k1, n = int(a0.sum()), int(a1.sum()), len(T1)
            print(f"{m} {name.upper()}: O0={k0}/{n}={k0 / n:.10f} OFULL={k1}/{n}={k1 / n:.10f} delta={diff.mean():+.10f} 95%CI paired[{lo:+.10f},{hi:+.10f}] "
                  f"DB-cluster[{clo:+.10f},{chi:+.10f}] O0-only={n10} OFULL-only={n01} p_exact={p:.6g}")
            if name == "ex":
                mm = re.search(rf"^{m}: EX O0=\S+ OFULL=\S+ delta=(\S+) \(pp \S+\) 95%CI paired\[(\S+),(\S+)\] DB-cluster\[(\S+),(\S+)\]", hip, re.M)
                ref = [float(x) for x in mm.groups()]
                got = [diff.mean(), lo, hi, clo, chi]
                assert all(abs(x - y) < 1e-9 for x, y in zip(ref, got)), (m, ref, got)
                print(f"  cross-check {m} EX delta/CI == g4p_analyze_hiprec_stdout.txt H1 line: OK")
            out[f"ts_rq1_{m.lower()}_{name}"] = {"value": float(diff.mean()), "ci_lo": float(lo), "ci_hi": float(hi), "cidb_lo": float(clo), "cidb_hi": float(chi),
                                                 "k_o0": k0, "k_ofull": k1, "n": n, "n10": n10, "n01": n01, "p_exact": p,
                                                 "formula": f"mean over T1 of {name.upper()}(F0,OFULL,r0) - {name.upper()}(F0,O0,r0); paired item bootstrap B={B} seed {SEED} "
                                                            "(g4p_analyze.py resampling matrix); DB-cluster bootstrap as sensitivity; exact McNemar two-sided",
                                                 "numerator": k1 - k0, "denominator": n, "ddof": None, "source_file": src}
        dd = out[f"ts_rq1_{m.lower()}_ts"]["value"] - out[f"ts_rq1_{m.lower()}_ex"]["value"]
        out[f"ts_rq1_{m.lower()}_ts_minus_ex"] = {"value": dd, "formula": "delta_TS - delta_EX (both OFULL - O0, F0 r0 T1)",
                                                   "numerator": out[f"ts_rq1_{m.lower()}_ts"]["numerator"] - out[f"ts_rq1_{m.lower()}_ex"]["numerator"],
                                                   "denominator": len(T1), "ddof": None, "source_file": src}
        print(f"  {m} delta_TS - delta_EX = {dd:+.10f}")
    print("\n== TS per r0 cell (model x arm x level), T1 ==")
    cells = sorted({k[:3] for k in TS if k[3] == "r0"})
    gaps = []
    for c in cells:
        its = sorted(k[4] for k in TS if k[:3] == c and k[3] == "r0")
        t, e, n = sum(TS[c + ("r0", i)] for i in its), sum(EX[c + ("r0", i)] for i in its), len(its)
        out[f"ts_{c[0].lower()}_{c[1].lower()}_{c[2].lower()}"] = {"value": t / n, "numerator": t, "denominator": n, "ex_k": e, "ddof": None, "source_file": src,
                                                                  "formula": "TS=1 calls / calls in cell (run r0, T1)"}
        gaps.append(((e - t) / n, c, e, t, n))
        print(f"{c[0]} {c[1]:5s} {c[2]:6s}: TS={t}/{n}={t / n:.10f} EX={e}/{n}={e / n:.10f} EX-TS={(e - t) / n:.10f}")
    lo, hi = min(gaps), max(gaps)
    for nm, g in (("min", lo), ("max", hi)):
        out[f"ts_gap_{nm}"] = {"value": g[0], "numerator": g[2] - g[3], "denominator": g[4], "cell": "|".join(g[1]) + "|r0", "ddof": None, "source_file": src,
                               "formula": f"{nm} over {len(gaps)} r0 cells of (EX k - TS k)/n"}
    out["ts_gap_n_cells"] = {"value": len(gaps), "formula": "number of r0 cells (model x arm x level) in ts_flags_M1..M4 + M1f1a", "numerator": None, "denominator": None,
                             "ddof": None, "source_file": src}
    allts = [k for k in TS]
    out["ts_ex1_ts0_calls"] = {"value": sum(1 for k in allts if EX[k] == 1 and TS[k] == 0), "numerator": None, "denominator": len(allts), "ddof": None,
                               "source_file": src, "formula": "calls with EX=1 and TS=0 (M1-M4 + M1f1a, all runs)"}
    out["ts_ex0_ts1_calls"] = {"value": sum(1 for k in allts if EX[k] == 0 and TS[k] == 1), "numerator": None, "denominator": len(allts), "ddof": None,
                               "source_file": src, "formula": "calls with EX=0 and TS=1 (M1-M4 + M1f1a, all runs)"}
    print(f"\nEX-TS gap over {len(gaps)} r0 cells: min {lo[0]:.10f} ({'|'.join(lo[1])}) max {hi[0]:.10f} ({'|'.join(hi[1])})")
    print("calls EX=1&TS=0", out["ts_ex1_ts0_calls"]["value"], "EX=0&TS=1", out["ts_ex0_ts1_calls"]["value"], "of", len(allts))
    json.dump(dict(sorted(out.items())), open(os.path.join(TSD, "ts_rq1_boot.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print("WROTE", rel(os.path.join(TSD, "ts_rq1_boot.json")), len(out), "keys")


if __name__ == "__main__":
    main()
