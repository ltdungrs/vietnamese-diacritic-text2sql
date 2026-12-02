# -*- coding: utf-8 -*-
# F16 D10(iii) sensitivity (producer S2 fix #4): EX of the restorer arms F1b / F1b' on all T1 items (confirmatory) and excluding items whose
# D12(2)-form restored question has fewer whitespace words than OFULL (word-drop flag, rule fixed in D10(iii)/D12(2) before any SQL).
# Flags are recomputed for all 1034 items from the stored restorer outputs (pilot: p0a_c7_items.json; non-pilot: s2_restorer_items.jsonl) and
# cross-checked against p0b_preflight_flags.csv on the pilot. Writes text-free s2_worddrop_flags.csv. CPU, no model call.
import os, sys, csv, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))
import p0b_common as P
import p0a_common as C
TXT = os.path.join(HERE, "..", "p0a", "items_text")
out = {}
for r in json.load(open(os.path.join(TXT, "p0a_c7_items.json"), encoding="utf-8")):
    out[r["idx"]] = (r["OFULL"], r["F1b_D7_OFULL"], r["F1bp_D7_OFULL"])
for l in open(os.path.join(TXT, "s2_restorer_items.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    assert r["idx"] not in out
    out[r["idx"]] = (r["OFULL"], r["F1b_D7_OFULL"], r["F1bp_D7_OFULL"])
assert len(out) == 1034
flag = {}
for i, (of, b, bp) in out.items():
    flag[i] = {a: int(len(P.d10(o, of).split()) < len(of.split())) for a, o in (("F1b", b), ("F1bp", bp))}
pre = {int(r["idx"]): r for r in csv.DictReader(open(os.path.join(HERE, "..", "p0b", "p0b_preflight_flags.csv"), encoding="utf-8"))}
agree = sum(flag[i]["F1b"] == int(pre[i]["F1b_word_drop"]) and flag[i]["F1bp"] == int(pre[i]["F1bp_word_drop"]) for i in pre)
print(f"pilot cross-check vs p0b_preflight_flags.csv: {agree}/{len(pre)} identical")
with open(os.path.join(HERE, "s2_worddrop_flags.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["idx", "F1b_word_drop", "F1bp_word_drop"])
    for i in sorted(flag):
        w.writerow([i, flag[i]["F1b"], flag[i]["F1bp"]])
print("WORD_DROP flags, all 1034 T1 items:", {a: sum(v[a] for v in flag.values()) for a in ("F1b", "F1bp")},
      "| pilot 200:", {a: sum(flag[i][a] for i in pre) for a in ("F1b", "F1bp")})
man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8"))}
ex = collections.defaultdict(dict)
for m in ("M1", "M2", "M3", "M4"):
    for r in csv.DictReader(open(os.path.join(HERE, f"g4p_flags_{m}.csv"), encoding="utf-8")):
        c = man[r["call_id"]]
        if c["run"] == "r0":
            ex[(m, c["arm"], c["level"])][int(c["idx"])] = int(r["ex"])
print("\nmodel arm  level  EX_all(n=1034)  EX_excl_flagged(n)  F0@O0_same_items  F0@OFULL_same_items  [D10(iii) sensitivity; confirmatory = all items]")
for m in ("M1", "M2", "M3", "M4"):
    for a in ("F1b", "F1bp"):
        d = ex[(m, a, "OFULL")]
        keep = [i for i in d if not flag[i][a]]
        f0o, f0f = ex[(m, "F0", "O0")], ex[(m, "F0", "OFULL")]
        print(f"{m} {a:4s} OFULL  {sum(d.values()) / len(d):.4f}          {sum(d[i] for i in keep) / len(keep):.4f} ({len(keep)})   "
              f"{sum(f0o[i] for i in keep) / len(keep):.4f}            {sum(f0f[i] for i in keep) / len(keep):.4f}")
print("DONE")
