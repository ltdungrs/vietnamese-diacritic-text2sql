# -*- coding: utf-8 -*-
# F16 C7 scoring (PREREG A1 unchanged + D8 promotion rule). Reads items_text/p0a_c7_items.json only. CPU, no model.
import os, sys, json, csv, datetime, unicodedata, difflib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import numpy as np
import p0a_common as C

p = os.path.join(C.TEXT, "p0a_c7_items.json")
items = json.load(open(p, encoding="utf-8"))
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("ITEMS_LOG_C7 sha256", C.sha256_file(p), "n", len(items))
TONES = {"̀", "́", "̃", "̉", "̣"}
norm = lambda s: " ".join(C.nfc(s).split())


def tone_key(w):
    d = unicodedata.normalize("NFD", w)
    return unicodedata.normalize("NFC", "".join(c for c in d if c not in TONES)), sorted(c for c in d if c in TONES)


def score(key, equiv=False, realign=False):
    sent = tot = ok_n = q = mis = 0
    src = {"quote": 0, "literal": 0, "gloss": 0}
    per = {}
    for it in items:
        g, h = norm(it["O0"]).split(), norm(it[key]).split()
        mis += len(h) != len(g)
        hm = h
        if realign and len(h) != len(g):
            fg, fh = [C.fold(x) for x in g], [C.fold(x) for x in h]
            hm = [""] * len(g)
            for a, b, n in difflib.SequenceMatcher(a=fg, b=fh, autojunk=False).get_matching_blocks():
                for t in range(n):
                    hm[a + t] = h[b + t]
        s = norm(it[key]) == norm(it["O0"]); sent += s
        w = 0
        for k, m in enumerate(it["rel"]):
            if not m:
                continue
            hk = hm[k] if k < len(hm) else ""
            ok = hk == g[k] or (equiv and tone_key(hk) == tone_key(g[k]))
            tot += 1; ok_n += ok
            if not ok:
                w += 1
                for x in m:
                    src[x] += 1
        q += w > 0
        per[it["idx"]] = (int(s), w, int(len(h) == len(g)))
    n = len(items)
    return dict(R_sent=sent / n, sent=sent, R_rel=ok_n / tot, rel_ok=ok_n, rel_tot=tot, Q=q, Q_rel=q / n, mis=mis, src=src), per


KEYS = [("F1b_OFULL", "F1b  card procedure, input OFULL (P0a-core stored)"),
        ("F1b_card_OFULL_rerun", "F1b  card procedure, input OFULL (re-run today)"),
        ("F1b_D7_OFULL", "F1b  D7 strip-lower-restore-recase, OFULL"),
        ("F1bp_card_O0", "F1b' card procedure, input O0 (original, sensitivity)"),
        ("F1bp_card_OFULL", "F1b' card procedure, input OFULL (stripped, sensitivity)"),
        ("F1bp_D7_OFULL", "F1b' D7 strip-lower-restore-recase, OFULL"),
        ("F1bp_D7_O0", "F1b' D7 on O0 input (= strip-then-restore; input identical to OFULL)")]
res, flags = {}, {it["idx"]: {"idx": it["idx"], "db_id": it["db_id"]} for it in items}
for k, lab in KEYS:
    r, per = score(k); res[k] = r
    print(f"{k:22s} {lab}\n   R_sent={r['R_sent']:.4f} ({r['sent']}/200) R_rel={r['R_rel']:.4f} ({r['rel_ok']}/{r['rel_tot']}) "
          f"Q_rel={r['Q_rel']:.4f} ({r['Q']}/200) word-count-mismatch items={r['mis']} wrong_by_source={r['src']}")
    for i, (s, w, a) in per.items():
        flags[i].update({f"sent_ok__{k}": s, f"n_rel_wrong__{k}": w, f"wordcount_ok__{k}": a})
for k in ("F1b_D7_OFULL", "F1bp_D7_OFULL", "F1bp_D7_O0"):
    c = {}
    for it in items:
        c[it[k + "_recase"]] = c.get(it[k + "_recase"], 0) + 1
    print("RECASE", k, c)

a, b = res["F1b_D7_OFULL"], res["F1bp_D7_OFULL"]
if a["R_rel"] != b["R_rel"]:
    prom = "F1b" if a["R_rel"] > b["R_rel"] else "F1b'"
elif a["R_sent"] != b["R_sent"]:
    prom = "F1b" if a["R_sent"] > b["R_sent"] else "F1b'"
else:
    prom = "F1b"
pr = a if prom == "F1b" else b
print(f"D8_PROMOTION (D7 procedure, OFULL): F1b R_rel={a['R_rel']:.4f} R_sent={a['R_sent']:.4f} vs F1b' R_rel={b['R_rel']:.4f} "
      f"R_sent={b['R_sent']:.4f} -> confirmatory restorer = {prom}")
rh = pr["R_sent"] >= 0.98 and pr["R_rel"] >= 0.99
band = "R-HIGH-candidate" if rh else ("R-LOW" if pr["R_sent"] < 0.80 else "R-MID")
c7 = pr["Q"] >= 10 and not rh
print(f"C7_RESULT promoted={prom} Q_rel={pr['Q_rel']:.4f} ({pr['Q']}/200) threshold>=10 AND not R-HIGH(OFULL)[R_HIGH={rh}, band {band}] -> {'PASS' if c7 else 'FAIL'}")
print("--- POST-HOC sensitivities (not pre-registered; do not replace C7) ---")
for k in ("F1b_D7_OFULL", "F1bp_D7_OFULL", "F1bp_card_OFULL"):
    r1, _ = score(k, equiv=True); r2, _ = score(k, realign=True); r3, _ = score(k, equiv=True, realign=True)
    print(f"SENS {k}: tone-equiv Q_rel={r1['Q']}/200 R_rel={r1['R_rel']:.4f} | difflib-realign Q_rel={r2['Q']}/200 R_rel={r2['R_rel']:.4f} "
          f"| both Q_rel={r3['Q']}/200 R_rel={r3['R_rel']:.4f}")
ens = 0
for it in items:
    g = norm(it["O0"]).split(); h1 = norm(it["F1b_D7_OFULL"]).split(); h2 = norm(it["F1bp_D7_OFULL"]).split()
    bad = any(m and (k >= len(h1) or h1[k] != g[k]) and (k >= len(h2) or h2[k] != g[k]) for k, m in enumerate(it["rel"]))
    ens += bad
print(f"SENS oracle-of-two (an SQL-relevant token wrong under BOTH restorers, D7): {ens}/200")
for k in ("F1bp_card_OFULL", "F1bp_D7_OFULL", "F1b_D7_OFULL"):
    w = np.array([it[k + "_wall_ms"] for it in items]); c = np.array([it[k + "_cpu_ms"] for it in items])
    print(f"TIME {k} wall_ms mean={w.mean():.1f} median={np.median(w):.1f} p95={np.percentile(w,95):.1f} process_cpu_ms mean={c.mean():.1f}")
out = os.path.join(HERE, "c7_item_flags.csv")
keys = list(next(iter(flags.values())).keys())
with open(out, "w", newline="\n", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=keys, lineterminator="\n"); wr.writeheader()
    for k in sorted(flags):
        wr.writerow(flags[k])
print("ITEM_FLAGS (text-free)", out, "sha256", C.sha256_file(out))
json.dump({"res": res, "promoted": prom, "C7": c7, "R_HIGH": rh, "band": band}, open(os.path.join(HERE, "c7_score.json"), "w"), indent=1)
print("DONE")
