# -*- coding: utf-8 -*-
# F16 D15(3): stage-2 prompt store for G4' calls whose inputs now exist (OTONE/OMIX levels; F1b/F1b' outside the pilot).
# Same builder as g4p_build_prompts.py (D12(3)); writes gen_text/g4p_prompts_s2.jsonl (gitignored) and the overlay g4p_unblock_s2.csv.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TOKENIZERS_PARALLELISM"] = "false"
import sys, csv, json, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))
from transformers import AutoTokenizer
import p0b_common as P
import p0a_common as C

TXT = os.path.join(HERE, "..", "p0a", "items_text")
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
dev = C.load("with_original_value_dev_vi.json")
tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
lv = {int(k): v for k, v in json.load(open(os.path.join(TXT, "s2_levels.json"), encoding="utf-8")).items()}
rs = {}
p = os.path.join(TXT, "s2_restorer_items.jsonl")
if os.path.exists(p):
    for l in open(p, encoding="utf-8"):
        r = json.loads(l)
        rs[r["idx"]] = r
mt = {}
pm = os.path.join(TXT, "s2_mt_items.jsonl")
if os.path.exists(pm):
    for l in open(pm, encoding="utf-8"):
        r = json.loads(l)
        mt[r["idx"]] = r
TEMPLATE_EN = P.TEMPLATE.replace("-- Question (Vietnamese):", "-- Question (English):")
assert TEMPLATE_EN != P.TEMPLATE
print("levels items", len(lv), "restorer items (non-pilot)", len(rs), "MT items", len(mt))


def item(i):
    q0 = " ".join(C.nfc(dev[i]["question"]).split())
    it = {"idx": i, "db_id": dev[i]["db_id"], "O0": q0, "OFULL": C.strip_full(q0)}
    assert lv[i]["O0"] == q0 and lv[i]["OFULL"] == it["OFULL"]
    it.update({k: lv[i][k] for k in ("OTONE", "OMIX25", "OMIX50")})
    if i in rs:
        assert rs[i]["OFULL"] == it["OFULL"]
        it["F1b"], it["F1bp"] = P.d10(rs[i]["F1b_D7_OFULL"], it["OFULL"]), P.d10(rs[i]["F1bp_D7_OFULL"], it["OFULL"])
    return it


def ready(r):
    if r["status"] != "blocked" or r["item_set"] != "T1" or r["requires"] == "" :
        return False
    if r["arm"] == "F0" and r["level"] in ("OTONE", "OMIX25", "OMIX50"):
        return True
    if r["arm"] == "F1c" and r["level"] in ("O0", "OFULL") and int(r["idx"]) in mt:
        return True
    return r["arm"] in ("F1b", "F1bp") and r["level"] == "OFULL" and int(r["idx"]) in rs


def umsg(it, t, arm, level):
    if arm == "F1c":
        r = mt[it["idx"]]
        assert r["O0"] == it["O0"] and r["OFULL"] == it["OFULL"]
        return TEMPLATE_EN.format(schema=P.schema_text(t), rows=P.sample_rows(t), hints="", question=r["F1c_" + level])
    return P.user_msg(it, t, arm, level)


rows = [r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8")) if ready(r)]
toks = {m: AutoTokenizer.from_pretrained(os.path.join(P.TOK, m)) for m in sorted({r["model"] for r in rows})}
cache, over, ident, drop = {}, [], collections.Counter(), collections.Counter()
with open(os.path.join(HERE, "gen_text", "g4p_prompts_s2.jsonl"), "w", encoding="utf-8") as f:
    for r in rows:
        i, m = int(r["idx"]), r["model"]
        it = cache.setdefault(i, item(i))
        t = tables[it["db_id"]]
        kw = {"enable_thinking": False} if m == "M3" else {}
        s = toks[m].apply_chat_template([{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": umsg(it, t, r["arm"], r["level"])}],
                                        tokenize=False, add_generation_prompt=True, **kw)
        n = len(toks[m](s, add_special_tokens=False)["input_ids"])
        if r["arm"] in ("F1b", "F1bp"):
            s0 = toks[m].apply_chat_template([{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": P.user_msg(it, t, r["arm"], "O0")}],
                                             tokenize=False, add_generation_prompt=True, **kw)
            ident[(m, r["arm"])] += P.sha(s0) == P.sha(s)
        if n > 4096 - 512:
            over.append(r["call_id"])
        f.write(json.dumps({"call_id": r["call_id"], "prompt": s, "sha256": P.sha(s), "hf_tokens": n}, ensure_ascii=False) + "\n")
for i, it in cache.items():
    for a in ("F1b", "F1bp"):
        if a in it and len(it[a].split()) < len(it["OFULL"].split()):
            drop[a] += 1
with open(os.path.join(HERE, "g4p_unblock_s2.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["call_id", "reason"])
    for r in rows:
        w.writerow([r["call_id"], "D17" if r["arm"] == "F1c" else ("D15(1)" if r["arm"] in ("F1b", "F1bp") else "D15(2)")])
cnt = collections.Counter((r["model"], r["arm"], r["level"]) for r in rows)
for k, v in sorted(cnt.items()):
    print("UNBLOCKED", k, v)
print("UNBLOCKED_TOTAL", len(rows), "| over ctx budget:", len(over), over[:5])
for k, v in sorted(ident.items()):
    print("D11a(3) PROMPT_IDENTITY", k, f"{v}/{cnt[(k[0], k[1], 'OFULL')]}")
print("WORD_DROP flags (non-pilot items, before any SQL):", dict(drop), "of", sum(1 for it in cache.values() if "F1b" in it))
print("END_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
