# -*- coding: utf-8 -*-
# F16 C7 POST-HOC (not pre-registered; written AFTER seeing that 191/200 F1b' outputs glue punctuation to the previous word, e.g. "nào?"):
# re-split punctuation in the F1b' output to the MultiSpider spacing, re-apply the D7 re-case, then score with A1 (positional) and with
# a difflib re-alignment. Purpose: check whether F1b' beats F1b once the detokenisation artefact is removed. Does not change D8/C7.
import os, sys, json, re, difflib, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import p0a_common as C
items = json.load(open(os.path.join(C.TEXT, "p0a_c7_items.json"), encoding="utf-8"))
PUN = re.compile(r"\s*([?.,!;:()\"'“”‘’])\s*")
resp = lambda s: " ".join(PUN.sub(r" \1 ", s).split())
norm = lambda s: " ".join(C.nfc(s).split())
TONES = {"̀", "́", "̃", "̉", "̣"}
def tk(w):
    d = unicodedata.normalize("NFD", w); return "".join(c for c in d if c not in TONES), sorted(c for c in d if c in TONES)
def recase(out, src):
    if len(out) == len(src):
        return "".join(o.upper() if s.isupper() else o for o, s in zip(out, src))
    ow, sw = out.split(), src.split()
    if len(ow) == len(sw):
        return " ".join((o.upper() if s.isupper() and len(s) > 1 else (o[:1].upper() + o[1:] if s[:1].isupper() else o)) for o, s in zip(ow, sw))
    return out
def score(get, realign, equiv=False):
    q = ok_n = tot = sent = mis = 0
    for it in items:
        g = norm(it["O0"]).split(); hs = get(it); h = hs.split(); sent += hs == " ".join(g); mis += len(h) != len(g)
        hm = h
        if realign and len(h) != len(g):
            hm = [""] * len(g)
            for a, b, n in difflib.SequenceMatcher(a=[C.fold(x) for x in g], b=[C.fold(x) for x in h], autojunk=False).get_matching_blocks():
                for t in range(n): hm[a + t] = h[b + t]
        w = 0
        for k, m in enumerate(it["rel"]):
            if m:
                hk = hm[k] if k < len(hm) else ""; ok = hk == g[k] or (equiv and tk(hk) == tk(g[k])); tot += 1; ok_n += ok; w += not ok
        q += w > 0
    return q, ok_n / tot, sent, mis
V = {"F1b' card OFULL, re-split": lambda it: resp(norm(it["F1bp_card_OFULL"])),
     "F1b' D7 OFULL, re-split + re-case": lambda it: recase(resp(norm(it["F1bp_D7_OFULL"])).lower(), it["OFULL"]),
     "F1b  D7 OFULL (reference, unchanged)": lambda it: norm(it["F1b_D7_OFULL"])}
for name, get in V.items():
    for ra in (False, True):
        for eq in (False, True):
            q, r, s, mis = score(get, ra, eq)
            print(f"POSTHOC {name:38s} realign={ra!s:5s} tone_equiv={eq!s:5s} Q_rel={q}/200 R_rel={r:.4f} R_sent={s}/200 wordcount_mismatch={mis}")
drop = sum(len(resp(norm(it["F1bp_card_OFULL"])).split()) < len(it["OFULL"].split()) for it in items)
print("F1b' card OFULL items still SHORTER than input after re-split (dropped words):", drop, "/ 200")
