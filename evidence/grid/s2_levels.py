# -*- coding: utf-8 -*-
# F16 D15(2): seeded level generator OTONE / OMIX25 / OMIX50 for the 1034 T1 dev items. CPU, no model.
# Writes ../p0a/items_text/s2_levels.json (gitignored, text) and s2_levels_counts.csv (text-free: idx, n_eligible, k25, k50, otone_changed).
import os, sys, json, csv, math, random, unicodedata, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import p0a_common as C
TONES = {"̀", "́", "̃", "̉", "̣"}


def otone(s):
    return C.nfc("".join(c for c in unicodedata.normalize("NFD", s) if c not in TONES))


def omix(q0, idx):
    w = q0.split()
    elig = [i for i, x in enumerate(w) if C.strip_full(x) != x]
    n = len(elig)
    rng = random.Random(f"20261128|OMIX|{idx}")
    perm = rng.sample(elig, n)
    u = rng.random()
    out, pos = {}, {}
    for name, p in (("OMIX25", 0.25), ("OMIX50", 0.5)):
        k = math.floor(p * n + u)
        sel = set(perm[:k])
        pos[name] = sel
        out[name] = " ".join(C.strip_full(x) if i in sel else x for i, x in enumerate(w))
    assert pos["OMIX25"] <= pos["OMIX50"] <= set(elig)
    assert " ".join(C.strip_full(x) if i in set(elig) else x for i, x in enumerate(w)) == C.strip_full(q0)
    return out, n, len(pos["OMIX25"]), len(pos["OMIX50"])


dev = C.load("with_original_value_dev_vi.json")
rec, rows = {}, []
for i, d in enumerate(dev):
    q0 = " ".join(C.nfc(d["question"]).split())
    o, n, k25, k50 = omix(q0, i)
    rec[i] = {"O0": q0, "OFULL": C.strip_full(q0), "OTONE": otone(q0), **o}
    rows.append([i, d["db_id"], n, k25, k50, int(rec[i]["OTONE"] != q0)])
p = os.path.join(HERE, "..", "p0a", "items_text", "s2_levels.json")
with open(p, "w", encoding="utf-8", newline="\n") as f:
    json.dump(rec, f, ensure_ascii=False, indent=0)
with open(os.path.join(HERE, "s2_levels_counts.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["idx", "db_id", "n_eligible", "k25", "k50", "otone_changed"])
    w.writerows(rows)
N = sum(r[2] for r in rows)
print("ITEMS", len(rows), "eligible words", N, "stripped OMIX25", sum(r[3] for r in rows), f"({sum(r[3] for r in rows) / N:.4f})",
      "OMIX50", sum(r[4] for r in rows), f"({sum(r[4] for r in rows) / N:.4f})", "items with OTONE != O0", sum(r[5] for r in rows))
print("items with n_eligible = 0:", sum(r[2] == 0 for r in rows))
print("LEVELS_JSON sha256", hashlib.sha256(open(p, "rb").read()).hexdigest())
