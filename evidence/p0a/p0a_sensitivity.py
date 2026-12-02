# -*- coding: utf-8 -*-
# F16 P0a core, POST-HOC sensitivity (not pre-registered, does not replace C1):
#  S1 tone-placement equivalence (hoà == hòa, khoá == khóa);
#  S2 lower-cased restorer input with case restored per character (the card procedure misses capitalised words);
#  S1+S2 combined. CPU only, 4 threads.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["MKL_NUM_THREADS"] = "4"
import sys, json, unicodedata, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import torch
import p0a_common as C

torch.set_num_threads(4)
assert not torch.cuda.is_available() and torch.get_num_threads() == 4
sys.argv = [sys.argv[0]]
TONES = {"̀", "́", "̃", "̉", "̣"}
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat(), "cuda", torch.cuda.is_available(), "threads", torch.get_num_threads())


def tone_key(w):
    d = unicodedata.normalize("NFD", w)
    return unicodedata.normalize("NFC", "".join(c for c in d if c not in TONES)), sorted(c for c in d if c in TONES)


import importlib.util
spec = importlib.util.spec_from_file_location("runmod_src", os.path.join(os.path.dirname(os.path.abspath(__file__)), "p0a_run_models.py"))
src = open(spec.origin, encoding="utf-8").read()
src = src.split("insert_accents(\"Nhin nhung")[0]
src = src.split("items = []")[0] + src[src.index("rdir = os.path.join"):]
ns = {"__file__": spec.origin}
exec(compile(src, spec.origin, "exec"), ns)
insert_accents = ns["insert_accents"]

p = os.path.join(C.TEXT, "p0a_items.json")
items = json.load(open(p, encoding="utf-8"))
print("ITEMS_LOG sha256", C.sha256_file(p))
for it in items:
    src_q = it["OFULL"]
    out, _ = insert_accents(src_q.lower())
    out = C.nfc(out)
    if len(out) == len(src_q):
        out = "".join(o.upper() if s.isupper() else o for o, s in zip(out, src_q))
        it["case_ok"] = True
    else:
        it["case_ok"] = False
    it["F1b_OFULL_lc"] = out


def score(key, equiv):
    q = rel_ok = rel_tot = 0
    for it in items:
        g, h = it["O0"].split(), C.nfc(it[key]).split()
        wrong = 0
        for k, m in enumerate(it["rel"]):
            if not m:
                continue
            hk = h[k] if k < len(h) else ""
            ok = hk == g[k] or (equiv and tone_key(hk) == tone_key(g[k]))
            rel_tot += 1; rel_ok += ok; wrong += not ok
        q += wrong > 0
    return q, rel_ok / rel_tot


for name, key, eq in [("PRIMARY(card procedure, exact)", "F1b_OFULL", False), ("S1 tone-placement equiv", "F1b_OFULL", True),
                      ("S2 lowercase input", "F1b_OFULL_lc", False), ("S1+S2", "F1b_OFULL_lc", True)]:
    q, r = score(key, eq)
    print(f"SENS {name}: Q_rel={q/len(items):.4f} ({q}/{len(items)}) R_rel={r:.4f} C1_threshold(>=10 items) {'MET' if q >= 10 else 'NOT MET'}")
print("case_restore_len_mismatch", sum(not it["case_ok"] for it in items))
print("DONE")
