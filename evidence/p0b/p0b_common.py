# -*- coding: utf-8 -*-
# F16 P0b shared code (PREREG D12). Prompt = C6 builder verbatim (D9); DFL F2 = D12(1)-(2); restorer form = D10; extraction = D12(3).
import os, sys, json, re, hashlib, sqlite3
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import p0a_common as C
from rapidfuzz import fuzz

DB = r"D:\f16_data\spider\spider_data\database"
TOK = r"D:\f16_models\tok"
GEN = os.path.join(HERE, "gen_text")
SEED = 20261128
SYSTEM = "You are a text-to-SQL assistant for SQLite. Write exactly one SQLite query that answers the question. Return only the SQL."
TEMPLATE = "{schema}\n{rows}\n{hints}-- Question (Vietnamese): {question}\n-- SQLite query:"
TEMPLATE_SHA256 = hashlib.sha256((SYSTEM + "\n" + TEMPLATE).encode("utf-8")).hexdigest()
assert TEMPLATE_SHA256 == "59b9c55539e2b8a5cdfdbb9ed87e91d3525d4550da2c78db153add483627222f", TEMPLATE_SHA256
IDX_SHA256 = "19cf5a058eb7006cbfaefdf7ece24fca0e0e499ef7b1d3efda25d9cd1d46243f"
K_HINTS, FUZZ_MIN, NMAX = 8, 90.0, 4


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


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


def cell(v):
    if v is None:
        return "NULL"
    if isinstance(v, bytes):
        v = v.decode("utf-8", errors="replace")
    return str(v).replace("\r", " ").replace("\n", " ")


ROWS_CACHE = {}
def sample_rows(t):
    db = t["db_id"]
    if db in ROWS_CACHE:
        return ROWS_CACHE[db]
    p = os.path.join(DB, db, db + ".sqlite")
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


def fwords(s):
    return [w for w in (C.core(C.fold(x)) for x in s.split()) if w]


def dfl_hints(question, t):
    qw = fwords(question)
    grams = {" ".join(qw[s:s + n]) for n in range(1, NMAX + 1) for s in range(len(qw) - n + 1)}
    cands = []
    for ti, tn in enumerate(t["table_names_original"]):
        cands.append((t["table_names"][ti], tn))
    for ci, (tix, cn) in enumerate(t["column_names_original"]):
        if tix >= 0:
            cands.append((t["column_names"][ci][1], f"{t['table_names_original'][tix]}.{cn}"))
    hits, seen = [], set()
    for order, (gloss, target) in enumerate(cands):
        g = " ".join(fwords(gloss))
        if not g:
            continue
        if g in grams:
            tier, sc = 0, 100.0
        else:
            sc = max((fuzz.ratio(g, x) for x in grams), default=0.0)
            if sc < FUZZ_MIN:
                continue
            tier = 1
        h = f"'{' '.join(C.nfc(gloss).split())}' -> {target}"
        if h in seen:
            continue
        seen.add(h)
        hits.append((tier, -len(g.split()), -sc, order, h))
    hits.sort()
    chosen = [h[-1] for h in hits[:K_HINTS]]
    line = ("-- possible columns/values: " + "; ".join(chosen) + "\n") if chosen else ""
    return line, len(hits), sum(1 for h in hits if h[0] == 0)


PUN = re.compile(r"\s*([?.,!;:()\"'“”‘’])\s*")
def resp(s):
    return " ".join(PUN.sub(r" \1 ", s).split())


def recase(out, src):
    if len(out) == len(src):
        return "".join(o.upper() if s.isupper() else o for o, s in zip(out, src))
    ow, sw = out.split(), src.split()
    if len(ow) == len(sw):
        return " ".join((o.upper() if s.isupper() and len(s) > 1 else (o[:1].upper() + o[1:] if s[:1].isupper() else o)) for o, s in zip(ow, sw))
    return out


def d10(out, ofull):
    return recase(resp(C.nfc(out.lower())), ofull)


FENCE = re.compile(r"```[ \t]*(?:sqlite|sql)?[ \t]*\n?(.*?)```", re.S | re.I)
START = re.compile(r"\b(with|select)\b", re.I)
def extract_sql(text):
    m = FENCE.search(text)
    if m:
        s = m.group(1)
    else:
        s = re.sub(r"^\s*```[ \t]*(?:sqlite|sql)?[ \t]*\n?", "", text, flags=re.I)
        s = s.replace("```", "")
    m = START.search(s)
    if m:
        s = s[m.start():]
    s = s.split(";")[0]
    return " ".join(s.split())


def load_items():
    dev = C.load("with_original_value_dev_vi.json")
    tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
    picked, _ = C.sample_t1(dev)
    assert sha(json.dumps(picked)) == IDX_SHA256
    rest = {it["idx"]: it for it in json.load(open(os.path.join(C.TEXT, "p0a_c7_items.json"), encoding="utf-8"))}
    items = []
    for i in picked:
        q0 = " ".join(C.nfc(dev[i]["question"]).split())
        qf = C.strip_full(q0)
        r = rest[i]
        assert r["O0"] == q0 and r["OFULL"] == qf, i
        items.append({"idx": i, "db_id": dev[i]["db_id"], "O0": q0, "OFULL": qf, "gold": dev[i]["query"],
                      "F1b": d10(r["F1b_D7_OFULL"], qf), "F1bp": d10(r["F1bp_D7_OFULL"], qf),
                      "F1bp_D7_O0_eq_OFULL": r["F1bp_D7_O0"] == r["F1bp_D7_OFULL"]})
    items.sort(key=lambda it: (it["db_id"], it["idx"]))
    return items, tables


def user_msg(it, t, arm, level):
    if arm == "F0":
        q, hints = it[level], ""
    elif arm == "F2":
        q, hints = it[level], dfl_hints(it[level], t)[0]
    elif arm in ("F1b", "F1bp"):
        assert C.strip_full(it[level]) == it["OFULL"]
        q, hints = it[arm], ""
    else:
        raise ValueError(arm)
    return TEMPLATE.format(schema=schema_text(t), rows=sample_rows(t), hints=hints, question=q)
