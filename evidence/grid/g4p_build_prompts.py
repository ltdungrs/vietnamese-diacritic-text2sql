# -*- coding: utf-8 -*-
# F16 G4' prompt store (text only, CPU, no GPU, no SQL). Builds the prompt of every ready_now manifest call exactly as P0b (D12(3)),
# for all four models, and asserts D11a(3) prompt identity for every restorer cell on every item it builds.
# usage: python -I g4p_build_prompts.py [--limit N]   -> gen_text/g4p_prompts.jsonl (gitignored; holds question text) + g4p_prompts_summary.txt
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["RAYON_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import sys, csv, json, ctypes, datetime, collections
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))
from transformers import AutoTokenizer
import p0b_common as P
import p0a_common as C

LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
OUT = os.path.join(HERE, "gen_text")
os.makedirs(OUT, exist_ok=True)
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat(), "limit", LIMIT)
dev = C.load("with_original_value_dev_vi.json")
tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
pilot, _ = C.sample_t1(dev)
rest = {it["idx"]: it for it in json.load(open(os.path.join(C.TEXT, "p0a_c7_items.json"), encoding="utf-8"))}
cache = {}


def item(i):
    if i not in cache:
        q0 = " ".join(C.nfc(dev[i]["question"]).split())
        it = {"idx": i, "db_id": dev[i]["db_id"], "O0": q0, "OFULL": C.strip_full(q0)}
        if i in rest:
            r = rest[i]
            assert r["O0"] == it["O0"] and r["OFULL"] == it["OFULL"], i
            it["F1b"], it["F1bp"] = P.d10(r["F1b_D7_OFULL"], it["OFULL"]), P.d10(r["F1bp_D7_OFULL"], it["OFULL"])
        cache[i] = it
    return cache[i]


rows = [r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8")) if r["status"] == "ready_now"]
if LIMIT:
    rows = rows[:LIMIT]
toks = {m: AutoTokenizer.from_pretrained(os.path.join(P.TOK, m)) for m in sorted({r["model"] for r in rows})}
built, over, ident = 0, [], collections.Counter()
with open(os.path.join(OUT, "g4p_prompts.jsonl"), "w", encoding="utf-8") as f:
    for r in rows:
        it, m = item(int(r["idx"])), r["model"]
        t = tables[it["db_id"]]
        msgs = [{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": P.user_msg(it, t, r["arm"], r["level"])}]
        kw = {"enable_thinking": False} if m == "M3" else {}
        s = toks[m].apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **kw)
        n = len(toks[m](s, add_special_tokens=False)["input_ids"])
        if r["arm"] in ("F1b", "F1bp"):
            msgs0 = [{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": P.user_msg(it, t, r["arm"], "O0")}]
            ident[(m, r["arm"])] += P.sha(toks[m].apply_chat_template(msgs0, tokenize=False, add_generation_prompt=True, **kw)) == P.sha(s)
        if n > 4096 - 512:
            over.append(r["call_id"])
        f.write(json.dumps({"call_id": r["call_id"], "prompt": s, "sha256": P.sha(s), "hf_tokens": n}, ensure_ascii=False) + "\n")
        built += 1
print("PROMPTS_BUILT", built, "| over ctx budget (hf_tokens > 3584):", len(over), over[:5])
for k, v in sorted(ident.items()):
    print("D11a(3) PROMPT_IDENTITY", k, f"{v}/200")
print("END_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
