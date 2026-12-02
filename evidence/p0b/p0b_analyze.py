# -*- coding: utf-8 -*-
# F16 P0b analysis (PREREG D11, D11a, D12; admission round 2 R.8). CPU only. Every derived number below is printed by this script.
import os, sys, json, csv, statistics as st
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p0b_common as P, p0b_exec_eval as E

CAP = 160.0
G4P, G3P, G4_NOREUSE = 60980, 76388, 71252
LADDER = [(4.67, "G1+"), (5.68, "G2+"), (7.54, "G3'"), (9.45, "G4'")]
calls = list(csv.DictReader(open(os.path.join(HERE, "p0b_calls.csv"), encoding="utf-8")))
gen = {}
for line in open(os.path.join(P.GEN, "gen.jsonl"), encoding="utf-8"):
    g = json.loads(line)
    gen[(g["model"], g["arm"], g["level"], g["run"], str(g["idx"]))] = g
items, _ = P.load_items()
gold = {str(it["idx"]): (it["db_id"], it["gold"]) for it in items}
flags = {r["idx"]: r for r in csv.DictReader(open(os.path.join(HERE, "p0b_preflight_flags.csv"), encoding="utf-8"))}
print("CALLS", len(calls), "GEN", len(gen))
assert len(calls) == 3200 and len(gen) == 3200
ex, exs, status = {}, {}, {}
for k, g in gen.items():
    db, q = gold[k[4]]
    path = os.path.join(P.DB, db, db + ".sqlite")
    ex[k], status[k] = E.ex_match(path, g["sql"], q)
    exs[k] = E.ex_match(path, g["sql"], q, keep_distinct=True)[0]
idxs = [str(it["idx"]) for it in items]


def cell_ex(m, arm, lvl, run="r0", d=ex, excl=None):
    ks = [i for i in idxs if not (excl and excl(i))]
    return sum(d[(m, arm, lvl, run, i)] for i in ks), len(ks)


print("\n== s/call (client wall time per /completion call; prefix cache ON; items sorted by db_id) ==")
wall = defaultdict(list)
for c in calls:
    wall[c["model"]].append(float(c["wall_s"]))
for m in ("M1", "M4"):
    pe = [float(c["prompt_ms"]) / 1000 for c in calls if c["model"] == m]
    ge = [float(c["predicted_ms"]) / 1000 for c in calls if c["model"] == m]
    pn = [int(c["prompt_n"]) for c in calls if c["model"] == m]
    gn = [int(c["predicted_n"]) for c in calls if c["model"] == m]
    print(f"{m}: n={len(wall[m])} mean={st.mean(wall[m]):.3f} median={st.median(wall[m]):.3f} p95={sorted(wall[m])[int(0.95 * len(wall[m])) - 1]:.3f} "
          f"max={max(wall[m]):.3f} | prompt_eval mean={st.mean(pe):.3f}s gen mean={st.mean(ge):.3f}s | prompt_n(uncached) mean={st.mean(pn):.1f} "
          f"gen_tokens mean={st.mean(gn):.1f} max={max(gn)} | truncated(n_predict hit)={sum(c['stop_type'] == 'limit' for c in calls if c['model'] == m)}")
    te = [int(c["tokens_evaluated"]) - int(c["hf_tokens"]) for c in calls if c["model"] == m]
    print(f"   tokens_evaluated - HF chat-template length: min={min(te)} max={max(te)}")
allw = wall["M1"] + wall["M4"]
s_pool, s_cons = st.mean(allw), max(st.mean(wall["M1"]), st.mean(wall["M4"]))
print(f"POOLED mean s/call over {len(allw)} calls = {s_pool:.3f}; conservative max(model means) = {s_cons:.3f}")

print("\n== GO criteria (round 2 R.8; s/call rule superseded by the D11 ladder) ==")
m1, n = cell_ex("M1", "F0", "O0"); m4, _ = cell_ex("M4", "F0", "O0")
reps = ["r0", "r1", "r2", "r3"]
nonconst = sum(len({ex[("M1", "F0", "O0", r, i)] for r in reps}) > 1 for i in idxs)
pair = {}
for a in range(4):
    for b in range(a + 1, 4):
        pair[(reps[a], reps[b])] = sum(ex[("M1", "F0", "O0", reps[a], i)] != ex[("M1", "F0", "O0", reps[b], i)] for i in idxs)
flip = nonconst / n
print(f"M1 EX O0/F0 = {m1}/{n} = {m1 / n:.4f} (floor 0.30) -> {'PASS' if m1 / n >= 0.30 else 'FAIL'}")
print(f"M4 EX O0/F0 = {m4}/{n} = {m4 / n:.4f} (floor 0.15) -> {'PASS' if m4 / n >= 0.15 else 'FAIL'}")
print(f"Flip rate (M1 O0/F0, EX not constant over 4 runs r0-r3) = {nonconst}/{n} = {flip:.4f} (<= 0.05) -> {'PASS' if flip <= 0.05 else 'FAIL'}")
print("   pairwise EX flips:", {f"{a}-{b}": v for (a, b), v in pair.items()}, "max pairwise rate", f"{max(pair.values()) / n:.4f}")
print("T2 localisation precision >= 0.60: NOT EVALUATED (T2 / native-speaker check deferred, F16-Q3)")

print("\n== Reuse check (D11 ii, D11a 3-4) ==")
ps = {(c["model"], c["arm"], c["level"], c["run"], c["idx"]): c["prompt_sha256"] for c in calls}
same_p = sum(ps[("M1", "F1b", "O0", "reuse", i)] == ps[("M1", "F1b", "OFULL", "r0", i)] for i in idxs)
same_sql = sum(" ".join(gen[("M1", "F1b", "O0", "reuse", i)]["sql"].split()) == " ".join(gen[("M1", "F1b", "OFULL", "r0", i)]["sql"].split()) for i in idxs)
same_ex = sum(ex[("M1", "F1b", "O0", "reuse", i)] == ex[("M1", "F1b", "OFULL", "r0", i)] for i in idxs)
reuse_ok = same_p == n and same_sql / n >= 0.99
print(f"prompt sha256 identical (generated M1 F1b O0 vs M1 F1b OFULL) = {same_p}/{n}")
print(f"extracted-SQL agreement (whitespace-collapsed) = {same_sql}/{n} = {same_sql / n:.4f} (>= 0.99); EX agreement = {same_ex}/{n} = {same_ex / n:.4f}")
rep_agree = {r: sum(" ".join(gen[("M1", "F0", "O0", "r0", i)]["sql"].split()) == " ".join(gen[("M1", "F0", "O0", r, i)]["sql"].split()) for i in idxs) for r in reps[1:]}
all4 = sum(len({" ".join(gen[("M1", "F0", "O0", r, i)]["sql"].split()) for r in reps}) == 1 for i in idxs)
print(f"F0 repeat SQL agreement (M1 O0/F0) r0 vs r1/r2/r3 = {rep_agree}; all 4 identical = {all4}/{n} = {all4 / n:.4f}"
      f" -> {'>= 0.99' if all4 / n >= 0.99 else '< 0.99 (D11a 4: D11 rule applies)'}")
print("RESULT reuse:", "STANDS" if reuse_ok and all4 / n >= 0.99 else "WITHDRAWN (new logged deviation must shift the ladder before the grid)")

print("\n== EX per cell (descriptive only; r0) ==")
for m in ("M1", "M4"):
    for arm, lvl in (("F0", "O0"), ("F0", "OFULL"), ("F2", "O0"), ("F2", "OFULL"), ("F1b", "OFULL"), ("F1bp", "OFULL")):
        a, n_ = cell_ex(m, arm, lvl); s_, _ = cell_ex(m, arm, lvl, d=exs)
        extra = ""
        if arm == "F1bp":
            b, nb = cell_ex(m, arm, lvl, excl=lambda i: flags[i]["F1bp_word_drop"] == "1")
            extra = f" | excl. word-drop flagged: {b}/{nb} = {b / nb:.4f}"
        print(f"{m} {arm:4s} {lvl:5s} EX={a}/{n_} = {a / n_:.4f}  strict(keep DISTINCT)={s_ / n_:.4f}{extra}")
    for arm in ("F1b", "F1bp"):
        print(f"{m} {arm:4s} O0    = copy of OFULL (D7 identity), not generated except the M1 F1b reuse check")
a, _ = cell_ex("M1", "F1b", "O0", "reuse"); print(f"M1 F1b  O0 (reuse-check generation) EX={a}/{n} = {a / n:.4f}")
for m in ("M1", "M4"):
    st_ = defaultdict(int)
    for k in gen:
        if k[0] == m:
            st_[status[k]] += 1
    print(f"{m} EX status counts over all its calls: {dict(st_)}")

print("\n== Ladder (D11 iii) and projected GPU-h ==")
def rung(s):
    for thr, name in LADDER:
        if s <= thr:
            return name
    return "STOP (REDESIGN decision)"
print(f"pooled s={s_pool:.3f} -> {rung(s_pool)}; conservative s={s_cons:.3f} -> {rung(s_cons)}")
for name, c in (("G4'", G4P), ("G3'", G3P), ("G4+D10 no-reuse", G4_NOREUSE)):
    print(f"{name}: {c} calls -> {c * s_pool / 3600:.1f} GPU-h (pooled) / {c * s_cons / 3600:.1f} GPU-h (conservative); cap {CAP:.0f}; "
          f"break-even {CAP * 3600 / c:.2f} s/call")
dec = rung(s_pool)
if dec.startswith("G") and dec in ("G4'", "G3'"):
    c = G4P if dec == "G4'" else G3P
    if c * s_cons / 3600 > CAP:
        dec += " -> stepped down (conservative projection over cap)"
print("LADDER_DECISION (D12 rule: pooled mean; step down one rung if the conservative projection exceeds the cap):", dec,
      "" if reuse_ok else "[PROVISIONAL: reuse withdrawn -> ladder must be shifted by a new deviation]")
go = m1 / n >= 0.30 and m4 / n >= 0.15 and flip <= 0.05 and not dec.startswith("STOP")
print("P0b OUTCOME:", "GO (T2 precision criterion not evaluated; deferred)" if go else "REDESIGN (see failing criteria above)")

with open(os.path.join(HERE, "p0b_item_flags.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["model", "arm", "level", "run", "idx", "db_id", "ex", "ex_strict", "status", "sql_sha256"])
    for c in calls:
        k = (c["model"], c["arm"], c["level"], c["run"], c["idx"])
        w.writerow([*k, c["db_id"], ex[k], exs[k], status[k], c["sql_sha256"]])
print("DONE")
