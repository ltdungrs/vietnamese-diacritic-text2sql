# -*- coding: utf-8 -*-
# F16 D15(4): F1c MT outputs (Helsinki-NLP/opus-mt-vi-en, repo generation_config, D6) for all 1034 T1 dev items x {O0, OFULL}.
# Same code path as p0a_run_models.py lines 95-108. CPU only, 4 threads. No SQL. The SQL prompt for F1c is NOT built here
# (template choice pending, D15(4)). Output (gitignored): ../p0a/items_text/s2_mt_items.jsonl, resumable.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["MKL_NUM_THREADS"] = "4"
import sys, json, time, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import torch
from transformers import MarianTokenizer, MarianMTModel
import p0a_common as C
torch.set_num_threads(4)
assert not torch.cuda.is_available() and torch.get_num_threads() == 4
mdir = r"D:\f16_models\F1c"
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat(), "pytorch_model.bin sha256", C.sha256_file(os.path.join(mdir, "pytorch_model.bin")), flush=True)
mtok = MarianTokenizer.from_pretrained(mdir)
mmod = MarianMTModel.from_pretrained(mdir).eval()
print("num_beams", mmod.generation_config.num_beams, "max_length", mmod.generation_config.max_length, flush=True)
dev = C.load("with_original_value_dev_vi.json")
out = os.path.join(HERE, "..", "p0a", "items_text", "s2_mt_items.jsonl")
done = {json.loads(l)["idx"] for l in open(out, encoding="utf-8")} if os.path.exists(out) else set()
print("resume done", len(done), flush=True)
with open(out, "a", encoding="utf-8", newline="\n") as f:
    for i, d in enumerate(dev):
        if i in done:
            continue
        q0 = " ".join(C.nfc(d["question"]).split())
        it = {"idx": i, "O0": q0, "OFULL": C.strip_full(q0)}
        for lvl in ("O0", "OFULL"):
            t0, c0 = time.perf_counter(), time.process_time()
            with torch.no_grad():
                g = mmod.generate(**mtok([it[lvl]], return_tensors="pt"))
            it[f"F1c_{lvl}"] = mtok.decode(g[0], skip_special_tokens=True)
            it[f"F1c_{lvl}_wall_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            it[f"F1c_{lvl}_cpu_ms"] = round((time.process_time() - c0) * 1000, 2)
        f.write(json.dumps(it, ensure_ascii=False) + "\n"); f.flush()
        if i % 100 == 0:
            print("progress", i, datetime.datetime.now(datetime.timezone.utc).isoformat(), flush=True)
print("DONE", datetime.datetime.now(datetime.timezone.utc).isoformat(), flush=True)
