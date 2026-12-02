# -*- coding: utf-8 -*-
# F16 P0a core: F1b (peterhung restorer) and F1c (opus-mt-vi-en) on 200 T1 items x {O0, OFULL}. CPU only, 4 threads.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["MKL_NUM_THREADS"] = "4"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
import sys, json, time, datetime, platform
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForTokenClassification, MarianMTModel, MarianTokenizer
import p0a_common as C

torch.set_num_threads(4)
MROOT = r"D:\f16_models"
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("python", platform.python_version(), "torch", torch.__version__, "torch.version.cuda", torch.version.cuda,
      "cuda_available", torch.cuda.is_available(), "num_threads", torch.get_num_threads(),
      "OMP", os.environ["OMP_NUM_THREADS"], "MKL", os.environ["MKL_NUM_THREADS"], "CUDA_VISIBLE_DEVICES", repr(os.environ["CUDA_VISIBLE_DEVICES"]))
if torch.cuda.is_available() or torch.get_num_threads() != 4:
    sys.exit("ABORT: not CPU-only/4 threads")

dev = C.load("with_original_value_dev_vi.json")
en = C.load("with_english_value_dev_en.json")
tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
for name in ["with_original_value_dev_vi.json", "with_english_value_dev_en.json", "with_original_value_tables_vi.json"]:
    print("DATA_SHA256", name, C.sha256_file(os.path.join(C.RAW, name)))
picked, quota = C.sample_t1(dev)
print("T1_SAMPLE n", len(picked), "seed", C.SEED, "dbs", len(quota), "quota", json.dumps(dict(sorted(quota.items()))))
print("T1_SAMPLE idx_sha256", __import__("hashlib").sha256(json.dumps(picked).encode()).hexdigest())

items = []
for i in picked:
    q0 = " ".join(C.nfc(dev[i]["question"]).split())
    qf = C.strip_full(q0)
    assert len(q0.split()) == len(qf.split())
    items.append({"idx": i, "db_id": dev[i]["db_id"], "O0": q0, "OFULL": qf, "en": en[i]["question"],
                  "rel": C.relevant_mask(q0, dev[i]["query"], tables[dev[i]["db_id"]])})

rdir = os.path.join(MROOT, "F1b")
rtok = AutoTokenizer.from_pretrained(rdir, add_prefix_space=True)
rmod = AutoModelForTokenClassification.from_pretrained(rdir).eval()
print("F1b param_device", next(rmod.parameters()).device)
with open(os.path.join(rdir, "selected_tags_names.txt"), encoding="utf-8") as f:
    label_list = [l.strip() for l in f if l.strip()]
assert len(label_list) == 528
PFX = "\u2581"


def insert_accents(text):
    our = text.strip().split()
    inputs = rtok(our, is_split_into_words=True, truncation=True, padding=True, return_tensors="pt")
    toks = rtok.convert_ids_to_tokens(inputs["input_ids"][0])[1:-1]
    with torch.no_grad():
        out = rmod(**inputs)
    pred = np.argmax(out["logits"].cpu().numpy(), axis=2)[0][1:-1]
    assert len(toks) == len(pred)
    merged, i = [], 0
    while i < len(toks):
        tok = toks[i]
        labs = [pred[i]]
        if tok.startswith(PFX):
            cur = [tok[len(PFX):]]
            j = i + 1
            while j < len(toks) and not toks[j].startswith(PFX):
                cur.append(toks[j]); labs.append(pred[j]); j += 1
            merged.append(("".join(cur), labs)); i = j
        else:
            merged.append((tok, labs)); i += 1
    words = []
    for raw_w, labs in merged:
        for li in set(int(l) for l in labs):
            raw, vowel = label_list[int(li)].split("-")
            if raw and raw in raw_w:
                raw_w2 = raw_w.replace(raw, vowel); break
        else:
            raw_w2 = raw_w
        words.append(raw_w2)
    return " ".join(words), len(merged) == len(our)


insert_accents("Nhin nhung mua thu di, em nghe sau len trong nang.")
for it in items:
    for lvl in ("O0", "OFULL"):
        t0, c0 = time.perf_counter(), time.process_time()
        out, aligned = insert_accents(it[lvl])
        it[f"F1b_{lvl}"] = C.nfc(out)
        it[f"F1b_{lvl}_aligned"] = aligned
        it[f"F1b_{lvl}_wall_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        it[f"F1b_{lvl}_cpu_ms"] = round((time.process_time() - c0) * 1000, 2)
print("F1b done; card example ->", insert_accents("Nhin nhung mua thu di, em nghe sau len trong nang.")[0])
del rmod

mdir = os.path.join(MROOT, "F1c")
mtok = MarianTokenizer.from_pretrained(mdir)
mmod = MarianMTModel.from_pretrained(mdir).eval()
print("F1c param_device", next(mmod.parameters()).device, "gen_config num_beams", mmod.generation_config.num_beams,
      "max_length", mmod.generation_config.max_length)
for it in items:
    for lvl in ("O0", "OFULL"):
        t0, c0 = time.perf_counter(), time.process_time()
        with torch.no_grad():
            enc = mtok([it[lvl]], return_tensors="pt")
            gen = mmod.generate(**enc)
        it[f"F1c_{lvl}"] = mtok.decode(gen[0], skip_special_tokens=True)
        it[f"F1c_{lvl}_wall_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        it[f"F1c_{lvl}_cpu_ms"] = round((time.process_time() - c0) * 1000, 2)
print("F1c done")

os.makedirs(C.TEXT, exist_ok=True)
outp = os.path.join(C.TEXT, "p0a_items.json")
with open(outp, "w", encoding="utf-8", newline="\n") as f:
    json.dump(items, f, ensure_ascii=False, indent=1)
print("ITEMS_LOG", outp, "sha256", C.sha256_file(outp))
print("DONE", datetime.datetime.now(datetime.timezone.utc).isoformat())
