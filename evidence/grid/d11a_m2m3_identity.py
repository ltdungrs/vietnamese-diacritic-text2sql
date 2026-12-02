# -*- coding: utf-8 -*-
# F16 D11a(3) for M2 and M3 (text only, CPU, no GPU, no SQL): sha256 prompt identity O0 vs OFULL for F1b and F1b' on the 200 T1 items.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["RAYON_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import sys, ctypes, datetime
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "p0b"))
from transformers import AutoTokenizer
import p0b_common as P

print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
items, tables = P.load_items()
print("ITEMS", len(items), "idx_sha256", P.IDX_SHA256, "(asserted)")
ok_all = True
for m in ("M2", "M3"):
    tk = AutoTokenizer.from_pretrained(os.path.join(P.TOK, m))
    kw = {"enable_thinking": False} if m == "M3" else {}
    for arm in ("F1b", "F1bp"):
        same = 0
        for it in items:
            t = tables[it["db_id"]]
            sh = []
            for lvl in ("O0", "OFULL"):
                msgs = [{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": P.user_msg(it, t, arm, lvl)}]
                sh.append(P.sha(tk.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **kw)))
            same += sh[0] == sh[1]
        ok_all &= same == len(items)
        print(f"D11a(3) PROMPT_IDENTITY {m} {arm} O0==OFULL sha256: {same}/{len(items)} -> {'REUSE_HOLDS' if same == len(items) else 'REUSE_WITHDRAWN'}")
print("D11a(3) ALL_FOUR_MODELS: M1,M4 per p0b_preflight_stdout.txt; M2,M3 above ->", "REUSE_HOLDS" if ok_all else "REUSE_WITHDRAWN for the failing model(s)")
print("END_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
