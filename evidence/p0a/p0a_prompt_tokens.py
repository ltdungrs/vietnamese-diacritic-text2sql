# -*- coding: utf-8 -*-
# F16 P0a core step 6 / K3 (C2): full-prompt token counts under the 4 tokenizers (tokenizer files only, CPU).
import os, sys, json, hashlib, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from transformers import AutoTokenizer
import p0a_common as C

TOK = r"D:\f16_models\tok"
LIMIT = 3584
SYSTEM = "You are a text-to-SQL assistant for SQLite. Write exactly one SQLite query that answers the question. Return only the SQL."
SAMPLE_ROWS = "/* 3 sample rows per table: NOT INCLUDED in P0a core (Spider SQLite DBs not downloaded) */"
TEMPLATE = "{schema}\n{rows}\n{hints}-- Question (Vietnamese): {question}\n-- SQLite query:"
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("TEMPLATE_SHA256", hashlib.sha256((SYSTEM + "\n" + TEMPLATE).encode("utf-8")).hexdigest())


def schema_text(t):
    out = []
    for ti, tn in enumerate(t["table_names_original"]):
        cols = []
        for ci, (tix, cn) in enumerate(t["column_names_original"]):
            if tix != ti:
                continue
            pk = " PRIMARY KEY" if ci in t["primary_keys"] else ""
            cols.append(f"  {cn} {t['column_types'][ci]}{pk}, -- {t['column_names'][ci][1]}")
        for a, b in t["foreign_keys"]:
            if t["column_names_original"][a][0] == ti:
                rt = t["table_names_original"][t["column_names_original"][b][0]]
                cols.append(f"  FOREIGN KEY ({t['column_names_original'][a][1]}) REFERENCES {rt}({t['column_names_original'][b][1]}),")
        out.append(f"-- table: {t['table_names'][ti]}\nCREATE TABLE {tn} (\n" + "\n".join(cols).rstrip(",") + "\n);")
    return "\n".join(out)


def hints8(t):
    hs = []
    for ci, (tix, cn) in enumerate(t["column_names_original"]):
        if tix < 0:
            continue
        hs.append(f"'{t['column_names'][ci][1]}' -> {t['table_names_original'][tix]}.{cn}")
        if len(hs) == 8:
            break
    return "-- possible columns/values: " + "; ".join(hs) + "\n"


dev = C.load("with_original_value_dev_vi.json")
tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
picked, _ = C.sample_t1(dev)
sets = {"T1_200": picked, "T1_all1034": list(range(len(dev)))}

toks = {}
for m in ("M1", "M2", "M3", "M4"):
    d = os.path.join(TOK, m)
    toks[m] = AutoTokenizer.from_pretrained(d)
    print("TOKENIZER", m, "tokenizer.json sha256", C.sha256_file(os.path.join(d, "tokenizer.json")),
          "has_chat_template", bool(toks[m].chat_template))

rows = []
for name, idxs in sets.items():
    for m, tk in toks.items():
        for lvl in ("O0", "OFULL"):
            for arm in ("F0", "F2pad8"):
                lens, budget = [], []
                for i in idxs:
                    t = tables[dev[i]["db_id"]]
                    q = " ".join(C.nfc(dev[i]["question"]).split())
                    q = q if lvl == "O0" else C.strip_full(q)
                    user = TEMPLATE.format(schema=schema_text(t), rows=SAMPLE_ROWS,
                                           hints=hints8(t) if arm == "F2pad8" else "", question=q)
                    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
                    kw = {"enable_thinking": False} if m == "M3" else {}
                    ids = tk.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, **kw)
                    lens.append(len(ids))
                    budget.append((LIMIT - len(ids)) / (3 * len(t["table_names_original"])))
                a = np.array(lens)
                p95 = float(np.percentile(a, 95))
                print(f"{name} {m} {lvl} {arm} n={len(a)} mean={a.mean():.1f} p95={p95:.1f} max={a.max()} "
                      f"over_{LIMIT}={int((a > LIMIT).sum())} K3={'PASS' if p95 <= LIMIT else 'FAIL'} "
                      f"row_budget_tok_per_sample_row_p5={np.percentile(budget, 5):.1f} min={min(budget):.1f}")
                rows.append({"set": name, "model": m, "level": lvl, "arm": arm, "p95": p95, "max": int(a.max())})
worst = max(r["p95"] for r in rows if r["set"] == "T1_200")
print(f"C2_RESULT T1_200 worst_p95_over_4_tokenizers={worst:.1f} limit={LIMIT} -> {'PASS' if worst <= LIMIT else 'FAIL'} "
      f"(without the 3 sample rows per table; see SAMPLE_ROWS)")
print("DONE")
