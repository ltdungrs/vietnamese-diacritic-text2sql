# -*- coding: utf-8 -*-
# F16 P0b pre-flight (text only, CPU, no GPU, no SQL generated): builds every pilot prompt, asserts D11a(3) prompt identity,
# flags D10(iii) word drops, logs DFL hint statistics and prompt token lengths. Writes gen_text/prompts.json (gitignored)
# and the text-free p0b_preflight_flags.csv.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["RAYON_NUM_THREADS"] = "4"
import sys, json, csv, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from transformers import AutoTokenizer
import p0b_common as P
import p0a_common as C

print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("TEMPLATE_SHA256", P.TEMPLATE_SHA256)
items, tables = P.load_items()
print("ITEMS", len(items), "idx_sha256", P.IDX_SHA256, "(asserted)")
CELLS = [("F0", "O0"), ("F0", "OFULL"), ("F2", "O0"), ("F2", "OFULL"), ("F1b", "OFULL"), ("F1bp", "OFULL"), ("F1b", "O0"), ("F1bp", "O0")]
toks = {m: AutoTokenizer.from_pretrained(os.path.join(P.TOK, m)) for m in ("M1", "M4")}
prompts = {}
for m, tk in toks.items():
    for arm, lvl in CELLS:
        for it in items:
            t = tables[it["db_id"]]
            u = P.user_msg(it, t, arm, lvl)
            msgs = [{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": u}]
            s = tk.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            n = len(tk.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True))
            prompts[f"{m}|{arm}|{lvl}|{it['idx']}"] = {"prompt": s, "sha256": P.sha(s), "hf_tokens": n}
for m in toks:
    for arm in ("F1b", "F1bp"):
        same = sum(prompts[f"{m}|{arm}|O0|{it['idx']}"]["sha256"] == prompts[f"{m}|{arm}|OFULL|{it['idx']}"]["sha256"] for it in items)
        print(f"D11a(3) PROMPT_IDENTITY {m} {arm} O0==OFULL sha256: {same}/{len(items)} -> {'REUSE_HOLDS' if same == len(items) else 'REUSE_WITHDRAWN'}")
print("F1b' D7 O0==OFULL restorer output (C7 store):", sum(it["F1bp_D7_O0_eq_OFULL"] for it in items), "/", len(items))
for m in toks:
    for arm, lvl in CELLS[:6]:
        a = np.array([prompts[f"{m}|{arm}|{lvl}|{it['idx']}"]["hf_tokens"] for it in items])
        print(f"PROMPT_TOKENS {m} {arm} {lvl} mean={a.mean():.1f} p95={np.percentile(a, 95):.1f} max={a.max()}")
drop = {"F1b": 0, "F1bp": 0}
rows = []
for it in items:
    t = tables[it["db_id"]]
    n_in = len(it["OFULL"].split())
    r = {"idx": it["idx"], "db_id": it["db_id"]}
    for arm in ("F1b", "F1bp"):
        n_out = len(it[arm].split())
        r[f"{arm}_words_out_minus_in"] = n_out - n_in
        r[f"{arm}_word_drop"] = int(n_out < n_in)
        drop[arm] += n_out < n_in
    for lvl in ("O0", "OFULL"):
        line, nh, nex = P.dfl_hints(it[lvl], t)
        r[f"F2_{lvl}_matches"], r[f"F2_{lvl}_exact"], r[f"F2_{lvl}_hints"] = nh, nex, min(nh, P.K_HINTS)
    r["F2_hints_identical_O0_OFULL"] = int(P.dfl_hints(it["O0"], t)[0] == P.dfl_hints(it["OFULL"], t)[0])
    rows.append(r)
print("D10(iii) WORD_DROP flagged before SQL: F1b", drop["F1b"], "/ 200; F1b'", drop["F1bp"], "/ 200")
for lvl in ("O0", "OFULL"):
    h = np.array([r[f"F2_{lvl}_hints"] for r in rows])
    print(f"DFL {lvl}: items with >=1 hint {int((h > 0).sum())}/200, mean hints {h.mean():.2f}, items at cap 8: {int((h == 8).sum())}")
print("DFL hint line identical O0 vs OFULL:", sum(r["F2_hints_identical_O0_OFULL"] for r in rows), "/ 200")
os.makedirs(P.GEN, exist_ok=True)
json.dump(prompts, open(os.path.join(P.GEN, "prompts.json"), "w", encoding="utf-8"), ensure_ascii=False)
with open(os.path.join(P.HERE, "p0b_preflight_flags.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
print("DONE")
