# -*- coding: utf-8 -*-
# F16 G4' analysis (admission round 1 §5.6/§5.9, round 2 R.5-R.7, round 3 H-families; PREREG D10-D15). CPU, text-free inputs only:
# g4p_manifest.csv + g4p_flags_<M>.csv (+ g4p_calls_<M>.csv for timing). Every derived number is printed here.
# Confirmatory: H1 = exact McNemar OFULL vs O0 (F0, T1, r0) per model, Holm over 4 models. Models without scored calls are reported as
# MISSING; with only k<4 models the Holm-adjusted p is bounded by the Bonferroni-4 value p*4 (printed as the conservative bound).
# CIs: paired bootstrap over questions B=10000 (seed 20261128); DB-cluster bootstrap as sensitivity.
import os, sys, csv, json, math, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
B, SEED, MODELS = 10000, 20261128, ("M1", "M2", "M3", "M4")
man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8"))}
EX, EXS, DB = {}, {}, {}
for m in MODELS + ("M1f1a",):
    p = os.path.join(HERE, f"g4p_flags_{m}.csv")
    if not os.path.exists(p):
        continue
    for r in csv.DictReader(open(p, encoding="utf-8")):
        c = man[r["call_id"]]
        k = (c["model"], c["arm"], c["level"], c["run"], int(c["idx"]))
        EX[k], EXS[k] = int(r["ex"]), int(r["ex_strict"])
        DB[int(c["idx"])] = c["db_id"]
have = sorted({k[0] for k in EX})
print("MODELS_SCORED", have, "calls scored", len(EX))
gold_err = sum(1 for m in have + (["M1f1a"] if os.path.exists(os.path.join(HERE, "g4p_flags_M1f1a.csv")) else []) for r in csv.DictReader(open(os.path.join(HERE, f"g4p_flags_{m}.csv"), encoding="utf-8")) if r["status"] == "gold_error")
print("gold_error calls (gold SQL fails to execute; scored 0):", gold_err)
T1 = sorted({k[4] for k in EX})
PILOT = sorted({k[4] for k in EX if k[1] == "F0" and k[3] == "r1"})  # pre-registered 200-item noise/pilot subset (D11 iv); F1b now covers all 1034 (D15)
rng = np.random.default_rng(SEED)
dbs = sorted(set(DB[i] for i in T1))


def vec(m, arm, lvl, items, run="r0", d=EX):
    return np.array([d[(m, arm, lvl, run, i)] for i in items], dtype=float)


def has(m, arm, lvl, items, run="r0"):
    return all((m, arm, lvl, run, i) in EX for i in items)


def mcnemar(a, b):
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n = n10 + n01
    if n == 0:
        return n10, n01, 1.0
    k = min(n10, n01)
    p = sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n
    return n10, n01, min(1.0, 2 * p)


IDX_B = rng.integers(0, len(T1), size=(B, len(T1)))
PIDX_B = rng.integers(0, len(PILOT), size=(B, len(PILOT)))
db_of = np.array([dbs.index(DB[i]) for i in T1])
CL_B = rng.integers(0, len(dbs), size=(B, len(dbs)))


def boot(diff, items):
    ib = IDX_B if len(items) == len(T1) else PIDX_B
    bs = diff[ib].mean(axis=1)
    return np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def cluster_boot(diff):
    groups = [np.where(db_of == g)[0] for g in range(len(dbs))]
    out = np.empty(B)
    for b in range(B):
        sel = np.concatenate([groups[g] for g in CL_B[b]])
        out[b] = diff[sel].mean()
    return np.percentile(out, 2.5), np.percentile(out, 97.5)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


print("\n== EX per cell, T1 (r0; ex = DISTINCT-insensitive EX of D12(6); strict keeps DISTINCT) ==")
cells = sorted({k[:4] for k in EX})
for m, arm, lvl, run in cells:
    its = [i for i in T1 if (m, arm, lvl, run, i) in EX]
    v = vec(m, arm, lvl, its, run); s = vec(m, arm, lvl, its, run, EXS)
    print(f"{m} {arm:4s} {lvl:6s} {run}: n={len(its):4d} EX={int(v.sum()):4d}/{len(its)} = {v.mean():.4f}  strict={s.mean():.4f}")

print("\n== H1 (confirmatory): F0, OFULL vs O0, T1 n=1034, exact McNemar two-sided, Holm over 4 models ==")
h1 = {}
for m in MODELS:
    if m not in have or not (has(m, "F0", "O0", T1) and has(m, "F0", "OFULL", T1)):
        print(f"{m}: MISSING (not run: no pinned GGUF on disk)")
        continue
    a, b = vec(m, "F0", "O0", T1), vec(m, "F0", "OFULL", T1)
    n10, n01, p = mcnemar(a, b)
    d = b - a
    lo, hi = boot(d, T1); clo, chi = cluster_boot(d)
    h1[m] = p
    print(f"{m}: EX O0={a.mean():.4f} OFULL={b.mean():.4f} delta={d.mean():+.4f} (pp {100 * d.mean():+.1f}) 95%CI paired[{lo:+.4f},{hi:+.4f}] "
          f"DB-cluster[{clo:+.4f},{chi:+.4f}] | discordant O0-only={n10} OFULL-only={n01} psi={(n10 + n01) / len(T1):.4f} | p_exact={p:.3g}")
if h1:
    ks = list(h1)
    if len(ks) == 4:
        for m, a in zip(ks, holm([h1[k] for k in ks])):
            print(f"H1 Holm-adjusted {m}: {a:.3g}")
    else:
        print(f"H1 family incomplete ({len(ks)}/4 models). Conservative bound on the 4-test Holm-adjusted p (Bonferroni-4):",
              {m: f"{min(1.0, 4 * h1[m]):.3g}" for m in ks})

print("\n== Noise floor: F0 repeats r0-r2 on the 200 pilot items ==")
for m in have:
    for lvl in ("O0", "OFULL"):
        if not all(has(m, "F0", lvl, PILOT, r) for r in ("r0", "r1", "r2")):
            continue
        R = [vec(m, "F0", lvl, PILOT, r) for r in ("r0", "r1", "r2")]
        nonconst = int(sum(len({R[0][j], R[1][j], R[2][j]}) > 1 for j in range(len(PILOT))))
        pair = {f"{x}-{y}": f"{(R[i] - R[j]).mean():+.4f}" for (i, x), (j, y) in [((0, "r0"), (1, "r1")), ((0, "r0"), (2, "r2")), ((1, "r1"), (2, "r2"))]}
        print(f"{m} F0 {lvl}: EX not constant over r0-r2 = {nonconst}/{len(PILOT)} = {nonconst / len(PILOT):.4f}; dEX(run_i-run_j) {pair}")

print("\n== H4 (DiD, pooled over scored models): (F2-F0 @OFULL) - (F2-F0 @O0), T1 ==")
pm = [m for m in have if all(has(m, a, l, T1) for a in ("F0", "F2") for l in ("O0", "OFULL"))]
if pm:
    did_items = np.mean([(vec(m, "F2", "OFULL", T1) - vec(m, "F0", "OFULL", T1)) - (vec(m, "F2", "O0", T1) - vec(m, "F0", "O0", T1)) for m in pm], axis=0)
    lo, hi = boot(did_items, T1); clo, chi = cluster_boot(did_items)
    sf = rng.choice([-1.0, 1.0], size=(B, len(T1)))
    perm = (sf * did_items).mean(axis=1)
    p = (np.sum(np.abs(perm) >= abs(did_items.mean())) + 1) / (B + 1)
    print(f"models {pm}: DiD={did_items.mean():+.4f} 95%CI paired[{lo:+.4f},{hi:+.4f}] DB-cluster[{clo:+.4f},{chi:+.4f}] sign-flip p={p:.4g} (B={B})")
    for m in pm:
        f0o, f0f, f2o, f2f = (vec(m, a, l, T1).mean() for a, l in (("F0", "O0"), ("F0", "OFULL"), ("F2", "O0"), ("F2", "OFULL")))
        _, _, pf = mcnemar(vec(m, "F2", "OFULL", T1), vec(m, "F0", "OFULL", T1))
        print(f"  {m}: F2-F0 @O0={f2o - f0o:+.4f} @OFULL={f2f - f0f:+.4f} DiD={(f2f - f0f) - (f2o - f0o):+.4f}; "
              f"recovered share of OFULL loss = {(f2f - f0f) / (f0o - f0f) if f0o != f0f else float('nan'):.3f}; McNemar F2 vs F0 @OFULL p={pf:.3g}")
    print("  NOTE: pooled over", len(pm), "of 4 models; the pre-registered pooled H4 needs all 4.")

print("\n== Restorer arms (D10: F1b and F1b' both confirmatory) on the items where they exist ==")
print("F1b / F1b' at O0 = copy of OFULL (D7 identity, D11a(2)); not generated, not tested, not counted in any Holm family")
for m in have:
    for arm in ("F1b", "F1bp"):
        its = [i for i in T1 if (m, arm, "OFULL", "r0", i) in EX]
        if not its:
            continue
        r = vec(m, arm, "OFULL", its); f0o = vec(m, "F0", "O0", its); f0f = vec(m, "F0", "OFULL", its); f2f = vec(m, "F2", "OFULL", its)
        lo, hi = boot(r - f0o, its) if len(its) in (len(T1), len(PILOT)) else (float("nan"),) * 2
        _, _, p5a = mcnemar(f2f, r)
        print(f"{m} {arm}: n={len(its)} EX={r.mean():.4f} | claim(iv) harm of strip-then-restore on intact input = EX({arm}@O0 copy) - EX(F0@O0) = "
              f"{(r - f0o).mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] | recovery vs F0@OFULL {(r - f0f).mean():+.4f} | H5a F2-{arm} @OFULL {(f2f - r).mean():+.4f} McNemar p={p5a:.3g}")

print("\n== Orthography levels (H2 dose on M1; H3 OTONE vs OFULL) ==")
for m in have:
    lv = [l for l in ("O0", "OTONE", "OMIX25", "OMIX50", "OFULL") if has(m, "F0", l, T1)]
    if len(lv) <= 2:
        continue
    print(m, "F0 EX:", {l: f"{vec(m, 'F0', l, T1).mean():.4f}" for l in lv})
    if "OTONE" in lv:
        a, b = vec(m, "F0", "OTONE", T1), vec(m, "F0", "OFULL", T1)
        n10, n01, p = mcnemar(a, b)
        lo, hi = boot(a - b, T1)
        print(f"  H3 {m}: EX(OTONE)-EX(OFULL) = {(a - b).mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] McNemar p={p:.3g} (OTONE-only {n10}, OFULL-only {n01})")
    dose = [l for l in ("O0", "OMIX25", "OMIX50", "OFULL") if l in lv]
    if len(dose) == 4:
        M = np.stack([vec(m, "F0", l, T1) for l in dose])
        steps = {f"{dose[j]}->{dose[j + 1]}": f"{(M[j + 1] - M[j]).mean():+.4f}" for j in range(3)}
        w = np.array([0, 0.25, 0.5, 1.0]); w = w - w.mean()
        tr = (w[:, None] * M).sum(axis=0)
        sf = rng.choice([-1.0, 1.0], size=(B, len(T1)))
        p = (np.sum(np.abs((sf * tr).mean(axis=1)) >= abs(tr.mean())) + 1) / (B + 1)
        print(f"  H2 {m}: steps {steps}; monotone non-increasing: {all((M[j + 1] - M[j]).mean() <= 0 for j in range(3))}; "
              f"linear trend in omitted share (contrast weights centred 0/.25/.5/1) = {tr.mean():+.4f}, sign-flip p={p:.4g} [trend test: analysis choice made after D15, labelled]")

print("\n== F1c (D17, MT then SQL, English label) and H5b F2 vs F1c ==")
for m in have:
    if not (has(m, "F1c", "O0", T1) and has(m, "F1c", "OFULL", T1)):
        continue
    c0, cf = vec(m, "F1c", "O0", T1), vec(m, "F1c", "OFULL", T1)
    f0o, f0f, f2f = vec(m, "F0", "O0", T1), vec(m, "F0", "OFULL", T1), vec(m, "F2", "OFULL", T1)
    n10, n01, p = mcnemar(f2f, cf)
    print(f"{m} F1c EX @O0={c0.mean():.4f} @OFULL={cf.mean():.4f} | F1c@O0-F0@O0={(c0 - f0o).mean():+.4f} | F1c@OFULL-F0@OFULL={(cf - f0f).mean():+.4f} "
          f"| H5b F2-F1c @OFULL={(f2f - cf).mean():+.4f} McNemar p={p:.3g}")

print("\n== F1a (D18-APPROVED, M1 only): same-model two-step restoration ==")
if has("M1", "F1a", "OFULL", T1) and has("M1", "F1a", "O0", T1):
    a0, af = vec("M1", "F1a", "O0", T1), vec("M1", "F1a", "OFULL", T1)
    f0o, f0f, f2f = vec("M1", "F0", "O0", T1), vec("M1", "F0", "OFULL", T1), vec("M1", "F2", "OFULL", T1)
    lo, hi = boot(a0 - f0o, T1)
    print(f"M1 F1a EX @O0={a0.mean():.4f} @OFULL={af.mean():.4f} | harm on intact input EX(F1a@O0)-EX(F0@O0)={(a0 - f0o).mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] "
          f"| recovery @OFULL vs F0 {(af - f0f).mean():+.4f}")
    ps = []
    for nm in ("F1b", "F1bp"):
        v = vec("M1", nm, "OFULL", T1)
        n10, n01, p = mcnemar(v, af)
        lo, hi = boot(v - af, T1)
        ps.append(p)
        print(f"  H5c M1 {nm} - F1a @OFULL = {(v - af).mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] McNemar p={p:.3g} ({nm}-only {n10}, F1a-only {n01})")
    print("  H5c 2-test Holm here is DESCRIPTIVE ONLY (superseded); the confirmatory H5 family (5 tests, D10 per-restorer rule) and its Holm values are in 03_derived/analyze_extra.json:", [f"{x:.3g}" for x in holm(ps)])
    n10, n01, p = mcnemar(f2f, af)
    print(f"  F2 - F1a @OFULL = {(f2f - af).mean():+.4f} McNemar p={p:.3g}")
    w = [float(r["wall_s"]) for r in csv.DictReader(open(os.path.join(HERE, "g4p_calls_M1f1a.csv"), encoding="utf-8"))]
    print(f"  F1a calls={len(w)} (2068 restore + 2068 SQL) sum={sum(w) / 3600:.2f} GPU-h")
else:
    print("not run / incomplete")

print("\n== Timing (client wall s/call, all grid calls so far) ==")
tot = 0.0
for m in have:
    w = [float(r["wall_s"]) for r in csv.DictReader(open(os.path.join(HERE, f"g4p_calls_{m}.csv"), encoding="utf-8"))]
    tot += sum(w)
    print(f"{m}: calls={len(w)} mean={np.mean(w):.3f} median={np.median(w):.3f} p95={np.percentile(w, 95):.3f} sum={sum(w) / 3600:.2f} GPU-h")
print(f"TOTAL measured generation time = {tot / 3600:.2f} GPU-h")
print()
print("== Limitations fixed by deviations ==")
print("L-T2 (PREREG D19): T2 localized-value subset NOT run (no native-speaker value mapping / localized DB copies); value linking over localized values, R_val and H6 value-linking part untested; RQ2 answered on T1 only.")
print("F1a (PREREG D18-APPROVED): run on M1 only; flags in g4p_f1a_stdout.txt (word_drop, edit, empty) are reported, never used to exclude items.")
print("DONE")
