# -*- coding: utf-8 -*-
# F16 K4 on all 1034 T1 items (descriptive extension of the P0a 200-item K4; non-gating). chrF = sacrebleu.corpus_chrf as in p0a_score.py.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import sacrebleu, numpy as np
import p0a_common as C
en = C.load("with_english_value_dev_en.json")
it = [json.loads(l) for l in open(os.path.join(HERE, "..", "p0a", "items_text", "s2_mt_items.jsonl"), encoding="utf-8")]
it.sort(key=lambda r: r["idx"])
assert len(it) == len(en) == 1034
refs = [en[r["idx"]]["question"] for r in it]
ch = {l: sacrebleu.corpus_chrf([r[f"F1c_{l}"] for r in it], [refs]).score for l in ("O0", "OFULL")}
print(f"K4_ALL1034 chrF(MT(O0),EN)={ch['O0']:.2f} chrF(MT(OFULL),EN)={ch['OFULL']:.2f} diff={ch['OFULL'] - ch['O0']:+.2f} -> "
      f"{'K4 holds (MT insensitive)' if ch['OFULL'] >= ch['O0'] - 1 else 'MT sensitive to omission (K4 does not hold)'}; non-gating")
for l in ("O0", "OFULL"):
    w = np.array([r[f"F1c_{l}_wall_ms"] for r in it])
    print(f"MT TIME {l} wall_ms mean={w.mean():.1f} median={np.median(w):.1f} p95={np.percentile(w, 95):.1f} total_min={w.sum() / 60000:.1f}")
print("sacrebleu", sacrebleu.__version__)
