# -*- coding: utf-8 -*-
# F16 grid G4' manifest (D11 + D10): enumerates all 60,980 calls cell by cell (text-only, no model, no GPU). Asserts the total.
# Each call carries `requires` = the input that must exist before its prompt can be built; `status` = ready_now | blocked:<tag>.
import os, sys, csv, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))
import p0a_common as C
import p0b_common as P

MODELS = ["M1", "M2", "M3", "M4"]
CHUNK = 500
NT2 = 250
dev = C.load("with_original_value_dev_vi.json")
t1 = sorted(range(len(dev)), key=lambda i: (dev[i]["db_id"], i))
assert len(t1) == 1034
pilot = set(C.sample_t1(dev)[0])
assert len(pilot) == 200
pilot_sorted = [i for i in t1 if i in pilot]
items_all = [("T1", i, dev[i]["db_id"]) for i in t1] + [("T2", k + 1, "~T2") for k in range(NT2)]
items_pilot = [("T1", i, dev[i]["db_id"]) for i in pilot_sorted]
assert len(items_all) == 1284

PASSES_ALL = [("F0", "O0", "r0"), ("F0", "OMIX50", "r0"), ("F0", "OTONE", "r0"), ("F0", "OFULL", "r0"),
              ("F2", "O0", "r0"), ("F2", "OFULL", "r0"), ("F1b", "OFULL", "r0"), ("F1bp", "OFULL", "r0"),
              ("F1c", "O0", "r0"), ("F1c", "OFULL", "r0")]
PASSES_M1 = [("F0", "OMIX25", "r0"), ("F1a_restore", "O0", "r0"), ("F1a", "O0", "r0"), ("F1a_restore", "OFULL", "r0"), ("F1a", "OFULL", "r0")]
PASSES_REP = [("F0", "O0", "r1"), ("F0", "O0", "r2"), ("F0", "OFULL", "r1"), ("F0", "OFULL", "r2")]


def requires(arm, level, kind_set, item_set):
    tags = []
    if item_set == "T2":
        tags.append("T2_items")
    if level in ("OMIX25", "OMIX50", "OTONE"):
        tags.append("level_generator_" + level)
    if arm in ("F1b", "F1bp"):
        tags.append("restorer_" + arm + ("" if kind_set == "pilot200" else "_outputs_outside_pilot200"))
    if arm == "F1c":
        tags.append("MT_F1c_outputs")
    if arm in ("F1a", "F1a_restore"):
        tags.append("F1a_prompt_spec_and_two_step_runner")
    return tags


rows = []
for m in MODELS:
    seq = 0
    plan = [(p, items_all, "all") for p in PASSES_ALL]
    if m == "M1":
        plan += [(p, items_all, "all") for p in PASSES_M1]
    plan += [(p, items_pilot, "pilot200") for p in PASSES_REP]
    for pno, ((arm, level, run), items, kset) in enumerate(plan):
        for (iset, idx, db) in items:
            tags = requires(arm, level, kset, iset)
            if arm in ("F1b", "F1bp") and iset == "T1" and idx in pilot:
                tags = [t for t in tags if not t.startswith("restorer_")]
            rows.append({"model": m, "seq": seq, "chunk": f"{m}-{seq // CHUNK:03d}", "pass_no": pno, "arm": arm, "level": level, "run": run,
                         "item_set": iset, "idx": idx, "db_id": db,
                         "call_id": f"{m}|{arm}|{level}|{run}|{iset}{idx}",
                         "requires": "+".join(tags), "status": "ready_now" if not tags else "blocked"})
            seq += 1
n = len(rows)
cnt = collections.Counter(r["model"] for r in rows)
print("G4' calls:", n, dict(cnt))
assert n == 60980, n
assert len({r["call_id"] for r in rows}) == n
m1 = [r for r in rows if r["model"] == "M1"]
assert len(m1) - len([r for r in rows if r["model"] == "M2"]) == 1284 * 5
ready = [r for r in rows if r["status"] == "ready_now"]
print("ready_now:", len(ready), "blocked:", n - len(ready))
byreq = collections.Counter(r["requires"] or "-" for r in rows)
print("by requirement (first blocking tag set):")
for k, v in sorted(byreq.items(), key=lambda x: -x[1]):
    print(f"  {v:6d}  {k}")
print("ready_now by model:", dict(collections.Counter(r["model"] for r in ready)))
with open(os.path.join(HERE, "g4p_manifest.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("WROTE g4p_manifest.csv sha256", P.sha(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8").read()))
