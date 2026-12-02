# -*- coding: utf-8 -*-
# F16 C6 (investor round 4): K3 re-measured WITH 3 sample rows per table (format fixed in PREREG D9). Tokenizer files only, CPU.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["RAYON_NUM_THREADS"] = "4"
import sys, json, hashlib, datetime, sqlite3
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "p0a"))
import numpy as np
from transformers import AutoTokenizer
import p0a_common as C

TOK = r"D:\f16_models\tok"
DB = r"D:\f16_data\spider\spider_data\database"
LIMIT = 3584
SYSTEM = "You are a text-to-SQL assistant for SQLite. Write exactly one SQLite query that answers the question. Return only the SQL."
TEMPLATE = "{schema}\n{rows}\n{hints}-- Question (Vietnamese): {question}\n-- SQLite query:"
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("TEMPLATE_SHA256", hashlib.sha256((SYSTEM + "\n" + TEMPLATE).encode("utf-8")).hexdigest(), "(same SYSTEM+TEMPLATE as p0a_prompt_tokens.py)")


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


def cell(v):
    if v is None:
        return "NULL"
    if isinstance(v, bytes):
        v = v.decode("utf-8", errors="replace")
    return str(v).replace("\r", " ").replace("\n", " ")


ROWS_CACHE, DB_SHA = {}, {}
def sample_rows(t):
    db = t["db_id"]
    if db in ROWS_CACHE:
        return ROWS_CACHE[db]
    p = os.path.join(DB, db, db + ".sqlite")
    DB_SHA[db] = C.sha256_file(p)
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    con.text_factory = lambda b: b.decode("utf-8", errors="replace")
    blocks = []
    for tn in t["table_names_original"]:
        cur = con.execute(f'SELECT * FROM "{tn}" LIMIT 3')
        hdr = [d[0] for d in cur.description]
        rs = cur.fetchall()
        blocks.append(f"/* 3 sample rows from {tn}:\n" + "\t".join(hdr) + "\n" + "\n".join("\t".join(cell(v) for v in r) for r in rs) + "\n*/")
    con.close()
    ROWS_CACHE[db] = "\n".join(blocks)
    return ROWS_CACHE[db]


dev = C.load("with_original_value_dev_vi.json")
tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
picked, _ = C.sample_t1(dev)
sets = {"T1_200": picked, "T1_all1034": list(range(len(dev)))}
print("T1_200 idx_sha256", hashlib.sha256(json.dumps(picked).encode()).hexdigest())
toks = {}
for m in ("M1", "M2", "M3", "M4"):
    d = os.path.join(TOK, m)
    toks[m] = AutoTokenizer.from_pretrained(d)
    print("TOKENIZER", m, "tokenizer.json sha256", C.sha256_file(os.path.join(d, "tokenizer.json")))
rows = []
for name, idxs in sets.items():
    for m, tk in toks.items():
        for lvl in ("O0", "OFULL"):
            for arm in ("F0", "F2pad8"):
                lens = []
                for i in idxs:
                    t = tables[dev[i]["db_id"]]
                    q = " ".join(C.nfc(dev[i]["question"]).split())
                    q = q if lvl == "O0" else C.strip_full(q)
                    user = TEMPLATE.format(schema=schema_text(t), rows=sample_rows(t), hints=hints8(t) if arm == "F2pad8" else "", question=q)
                    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
                    kw = {"enable_thinking": False} if m == "M3" else {}
                    lens.append(len(tk.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, **kw)))
                a = np.array(lens); p95 = float(np.percentile(a, 95))
                over = sorted({dev[i]["db_id"] for i, L in zip(idxs, lens) if L > LIMIT})
                print(f"{name} {m} {lvl} {arm} n={len(a)} mean={a.mean():.1f} p95={p95:.1f} max={a.max()} over_{LIMIT}={int((a > LIMIT).sum())} "
                      f"K3={'PASS' if p95 <= LIMIT else 'FAIL'} dbs_over={over}")
                rows.append({"set": name, "model": m, "level": lvl, "arm": arm, "p95": p95, "max": int(a.max()), "over": int((a > LIMIT).sum())})
for db in sorted(DB_SHA):
    print("DB_SHA256", db, DB_SHA[db])
for s in sets:
    w = max(r["p95"] for r in rows if r["set"] == s); mx = max(r["max"] for r in rows if r["set"] == s); ov = max(r["over"] for r in rows if r["set"] == s)
    print(f"C6_RESULT {s} worst_p95_over_4_tokenizers={w:.1f} worst_max={mx} worst_items_over_limit={ov} limit={LIMIT} -> {'PASS' if w <= LIMIT else 'FAIL'} (WITH 3 sample rows per table, D9)")
print("DONE")
