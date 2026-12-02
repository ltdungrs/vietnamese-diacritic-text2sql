# -*- coding: utf-8 -*-
# F16 H6 manual audit (A-H6-5, PREREG D22(a)): reproduce the 200-call_id sample, text-free and BLIND (no automatic class written).
# Pool = pooled E1 errors (F0 items with EX=1 at O0 and EX=0 at OFULL, run r0), models M1..M4 in order, items in T1 index order;
# draw = numpy default_rng(20261128).choice(len(pool), 200, replace=False), sorted - identical to analyze_extra.py's H6 block.
# Needs only the released EX flags + manifest (no SQL text). Asserts equality with 03_derived/h6_manual_audit_sample.csv.
# usage: python -I sample_200.py      -> writes sample_200_call_ids.txt and annotation_template.csv next to this script
import os, csv, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
SEED, MODELS, N = 20261128, ("M1", "M2", "M3", "M4"), 200

man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, "g4p_manifest.csv"), encoding="utf-8"))}
EX = {}
for m in MODELS:
    for r in csv.DictReader(open(os.path.join(GRID, f"g4p_flags_{m}.csv"), encoding="utf-8")):
        c = man[r["call_id"]]
        EX[(c["model"], c["arm"], c["level"], c["run"], int(c["idx"]))] = int(r["ex"])
T1 = sorted({k[4] for k in EX})
pool = [(m, i) for m in MODELS for i in T1 if EX[(m, "F0", "O0", "r0", i)] == 1 and EX[(m, "F0", "OFULL", "r0", i)] == 0]
pick = sorted(np.random.default_rng(SEED).choice(len(pool), size=min(N, len(pool)), replace=False).tolist())
ids = [f"{pool[j][0]}|F0|OFULL|r0|T1{pool[j][1]}" for j in pick]
assert all(x in man for x in ids), "call_id not in manifest"
ref = [r["call_id"] for r in csv.DictReader(open(os.path.join(TOPIC, "03_derived", "h6_manual_audit_sample.csv"), encoding="utf-8"))]
assert ids == ref, "sample differs from analyze_extra.py output"
with open(os.path.join(HERE, "sample_200_call_ids.txt"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(ids) + "\n")
tp = os.path.join(HERE, "annotation_template.csv")
if os.path.exists(tp):
    print("annotation_template.csv exists - NOT overwritten (may hold human labels)")
else:
    with open(tp, "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["call_id", "rater1_class", "rater2_class", "notes"])
        for x in ids:
            w.writerow([x, "", "", ""])
print(f"pool E1 errors={len(pool)} drawn={len(ids)} seed={SEED}; matches 03_derived/h6_manual_audit_sample.csv: True")
print("per-model drawn:", {m: sum(x.startswith(m + "|") for x in ids) for m in MODELS})
