# -*- coding: utf-8 -*-
# F16 P0a core scoring: R_sent, R_rel, Q_rel (A1), C1, K4 chrF; CPU ms. Reads the per-item log only.
import os, sys, json, csv, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import sacrebleu
import p0a_common as C

p = os.path.join(C.TEXT, "p0a_items.json")
items = json.load(open(p, encoding="utf-8"))
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("ITEMS_LOG sha256", C.sha256_file(p), "n", len(items))


def norm(s):
    return " ".join(C.nfc(s).split())


res, flags = {}, {it["idx"]: {"idx": it["idx"], "db_id": it["db_id"], "n_rel": sum(1 for m in it["rel"] if m)} for it in items}
for lvl in ("O0", "OFULL"):
    sent_ok = rel_tot = rel_ok = rel_ok_cf = 0
    q_items = q_items_cf = misalign = 0
    wrong_by_src = {"quote": 0, "literal": 0, "gloss": 0}
    for it in items:
        gold = norm(it["O0"]).split()
        hyp = norm(it[f"F1b_{lvl}"]).split()
        if len(hyp) != len(gold):
            misalign += 1
        s_ok = norm(it[f"F1b_{lvl}"]) == norm(it["O0"])
        sent_ok += s_ok
        nw = nw_cf = 0
        for k, m in enumerate(it["rel"]):
            if not m:
                continue
            h = hyp[k] if k < len(hyp) else None
            ok = h == gold[k]
            ok_cf = h is not None and h.casefold() == gold[k].casefold()
            rel_tot += 1; rel_ok += ok; rel_ok_cf += ok_cf
            if not ok:
                nw += 1
                for s in m:
                    wrong_by_src[s] += 1
            nw_cf += not ok_cf
        q_items += nw > 0; q_items_cf += nw_cf > 0
        flags[it["idx"]].update({f"sent_ok_{lvl}": int(s_ok), f"n_rel_wrong_{lvl}": nw, f"n_rel_wrong_casefold_{lvl}": nw_cf})
    n = len(items)
    r = {"R_sent": sent_ok / n, "R_rel": rel_ok / rel_tot, "R_rel_casefold": rel_ok_cf / rel_tot,
         "Q_rel_items": q_items, "Q_rel": q_items / n, "Q_rel_casefold_items": q_items_cf, "Q_rel_casefold": q_items_cf / n,
         "rel_tokens": rel_tot, "misaligned_items": misalign, "wrong_rel_tokens_by_source": wrong_by_src}
    res[lvl] = r
    print(f"F1b input={lvl} vs O0: R_sent={r['R_sent']:.4f} ({sent_ok}/{n}) R_rel={r['R_rel']:.4f} ({rel_ok}/{rel_tot}) "
          f"R_rel_casefold={r['R_rel_casefold']:.4f} Q_rel={r['Q_rel']:.4f} ({q_items}/{n}) "
          f"Q_rel_casefold={r['Q_rel_casefold']:.4f} ({q_items_cf}/{n}) misaligned={misalign} wrong_by_source={wrong_by_src}")

of = res["OFULL"]
r_high = of["R_sent"] >= 0.98 and of["R_rel"] >= 0.99
c1 = of["Q_rel"] >= 0.05 and not r_high
print(f"N3_BRANCH_OFULL R_HIGH_on_OFULL={r_high} (OMIX50 not run: R-HIGH cannot be confirmed, only excluded)")
band = "R-HIGH-candidate" if r_high else ("R-LOW" if of["R_sent"] < 0.80 else "R-MID")
print(f"N3_BRANCH_OFULL_ONLY {band}")
print(f"C1_RESULT Q_rel={of['Q_rel']:.4f} ({of['Q_rel_items']}/200) threshold>=0.05 (>=10 items) AND not R-HIGH(OFULL) -> {'PASS' if c1 else 'FAIL'}")
print(f"C1_SENSITIVITY casefold Q_rel={of['Q_rel_casefold']:.4f} ({of['Q_rel_casefold_items']}/200) -> {'PASS' if of['Q_rel_casefold'] >= 0.05 and not r_high else 'FAIL'}")

for mdl in ("F1b", "F1c"):
    for lvl in ("O0", "OFULL"):
        w = np.array([it[f"{mdl}_{lvl}_wall_ms"] for it in items]); c = np.array([it[f"{mdl}_{lvl}_cpu_ms"] for it in items])
        print(f"TIME {mdl} {lvl} wall_ms mean={w.mean():.1f} median={np.median(w):.1f} p95={np.percentile(w,95):.1f} "
              f"process_cpu_ms mean={c.mean():.1f}")

refs = [it["en"] for it in items]
ch = {lvl: sacrebleu.corpus_chrf([it[f"F1c_{lvl}"] for it in items], [refs]).score for lvl in ("O0", "OFULL")}
k4 = ch["OFULL"] >= ch["O0"] - 1
print(f"K4 chrF(MT(O0),EN)={ch['O0']:.2f} chrF(MT(OFULL),EN)={ch['OFULL']:.2f} diff={ch['OFULL']-ch['O0']:+.2f} "
      f"-> {'MT insensitive to omission (K4 holds)' if k4 else 'MT sensitive to omission (K4 does not hold)'}; reported, non-gating")

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p0a_item_flags.csv")
keys = list(next(iter(flags.values())).keys())
with open(out, "w", newline="\n", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n"); w.writeheader()
    for k in sorted(flags):
        w.writerow(flags[k])
print("ITEM_FLAGS (text-free)", out, "sha256", C.sha256_file(out))
json.dump({"res": res, "C1": c1, "R_HIGH_OFULL": r_high, "chrF": ch, "K4_holds": k4},
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "p0a_score.json"), "w"), indent=1)
print("DONE")
