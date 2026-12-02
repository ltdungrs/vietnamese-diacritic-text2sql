# -*- coding: utf-8 -*-
# F16 C7 (investor round 4; PREREG D7/D8): F1b' yammdd/vietnamese-diacritic-restoration-v2 @3469b8cd4ea1 (MIT) on the same 200 T1 items,
# plus F1b under the D7 procedure, plus an F1b card-procedure re-run (determinism check for N-12). CPU only, 4 threads. No SQL generated.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["MKL_NUM_THREADS"] = "4"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
import sys, json, time, datetime, platform, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
P0A = os.path.join(HERE, "..", "p0a")
sys.path.insert(0, P0A)
import numpy as np, h5py, torch
from transformers import AutoTokenizer, MBartConfig, MBartForConditionalGeneration, GenerationConfig
import p0a_common as C

torch.set_num_threads(4)
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("python", platform.python_version(), "torch", torch.__version__, "torch.version.cuda", torch.version.cuda, "cuda_available",
      torch.cuda.is_available(), "num_threads", torch.get_num_threads(), "OMP", os.environ["OMP_NUM_THREADS"], "MKL",
      os.environ["MKL_NUM_THREADS"], "CUDA_VISIBLE_DEVICES", repr(os.environ["CUDA_VISIBLE_DEVICES"]))
if torch.cuda.is_available() or torch.get_num_threads() != 4:
    sys.exit("ABORT: not CPU-only/4 threads")

D = r"D:\f16_models\F1bp"
for f in ("tf_model.h5", "sentencepiece.bpe.model", "dict.txt", "config.json", "generation_config.json", "tokenizer_config.json"):
    print("F1bp_FILE_SHA256", f, C.sha256_file(os.path.join(D, f)))
cfg = MBartConfig.from_pretrained(D)
m = MBartForConditionalGeneration(cfg).eval()
sd = {}
PFX = "model/tfm_bart_for_conditional_generation/"
with h5py.File(os.path.join(D, "tf_model.h5"), "r") as f:
    def visit(n, o):
        if not isinstance(o, h5py.Dataset):
            return
        a = np.array(o)
        if n == "final_logits_bias/final_logits_bias:0":
            sd["final_logits_bias"] = a; return
        if n == "model/model.shared/model.shared/embeddings:0":
            sd["model.shared.weight"] = a; return
        assert n.startswith(PFX), n
        k = n[len(PFX):].replace(":0", "").replace("/", ".")
        if k.endswith(".kernel"):
            k, a = k[:-7] + ".weight", a.T
        elif k.endswith(".gamma"):
            k = k[:-6] + ".weight"
        elif k.endswith(".beta"):
            k = k[:-5] + ".bias"
        elif k.endswith(".embeddings"):
            k = k[:-11] + ".weight"
        sd[k] = a
    f.visititems(visit)
for k in ("model.encoder.embed_tokens.weight", "model.decoder.embed_tokens.weight", "lm_head.weight"):
    sd[k] = sd["model.shared.weight"]
tsd = m.state_dict()
missing = [k for k in tsd if k not in sd]
unexpected = [k for k in sd if k not in tsd]
shape_bad = [k for k in sd if k in tsd and tuple(tsd[k].shape) != tuple(sd[k].shape)]
print("TF->PT tensors", len(sd), "missing", missing, "unexpected", unexpected, "shape_mismatch", shape_bad)
assert not missing and not unexpected and not shape_bad
m.load_state_dict({k: torch.from_numpy(np.ascontiguousarray(v)) for k, v in sd.items()}, strict=True)
m.generation_config = GenerationConfig.from_pretrained(D)
print("F1bp param_device", next(m.parameters()).device, "gen", m.generation_config.to_dict())
tok = AutoTokenizer.from_pretrained(D)
print("F1bp tokenizer", type(tok).__name__)


def yammdd(text):
    enc = tok([text], return_tensors="pt")
    with torch.no_grad():
        g = m.generate(**enc, max_new_tokens=256, num_beams=1, do_sample=False)
    return C.nfc(tok.decode(g[0], skip_special_tokens=True, clean_up_tokenization_spaces=True))


card_in = "toi dang xu ly mot bai toan them dau cho tieng Viet"
print("CARD_EXAMPLE", card_in, "->", yammdd(card_in), "| card says: tôi đang xử lý một bài toán thêm dấu cho tiếng Việt")

ns = {"__file__": os.path.join(P0A, "p0a_run_models.py")}
src = open(ns["__file__"], encoding="utf-8").read()
src = src.split("insert_accents(\"Nhin nhung")[0]
src = src.split("items = []")[0] + src[src.index("rdir = os.path.join"):]
exec(compile(src, ns["__file__"], "exec"), ns)
peterhung = lambda s: C.nfc(ns["insert_accents"](s)[0])


def recase(out, src_):
    if len(out) == len(src_):
        return "".join(o.upper() if s.isupper() else o for o, s in zip(out, src_)), "char"
    ow, sw = out.split(), src_.split()
    if len(ow) == len(sw):
        r = []
        for o, s in zip(ow, sw):
            if s.isupper() and len(s) > 1:
                r.append(o.upper())
            elif s[:1].isupper():
                r.append(o[:1].upper() + o[1:])
            else:
                r.append(o)
        return " ".join(r), "word"
    return out, "none"


def d7(restorer, text):
    s = C.strip_full(text)
    out = C.nfc(restorer(s.lower()))
    return recase(out, s)


p = os.path.join(C.TEXT, "p0a_items.json")
print("ITEMS_LOG_IN sha256", C.sha256_file(p))
items = json.load(open(p, encoding="utf-8"))
det_same = 0
for n, it in enumerate(items):
    assert C.strip_full(it["O0"]) == it["OFULL"]
    rec = {}
    for name, fn in (("F1bp_card_O0", lambda: yammdd(it["O0"])), ("F1bp_card_OFULL", lambda: yammdd(it["OFULL"])),
                     ("F1bp_D7_OFULL", lambda: d7(yammdd, it["OFULL"])), ("F1bp_D7_O0", lambda: d7(yammdd, it["O0"])),
                     ("F1b_D7_OFULL", lambda: d7(peterhung, it["OFULL"])), ("F1b_card_OFULL_rerun", lambda: peterhung(it["OFULL"]))):
        t0, c0 = time.perf_counter(), time.process_time()
        r = fn()
        if isinstance(r, tuple):
            it[name], it[name + "_recase"] = r
        else:
            it[name] = r
        it[name + "_wall_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        it[name + "_cpu_ms"] = round((time.process_time() - c0) * 1000, 2)
    det_same += it["F1b_card_OFULL_rerun"] == it["F1b_OFULL"]
    if n % 50 == 0:
        print("progress", n, datetime.datetime.now(datetime.timezone.utc).isoformat(), flush=True)
print("DETERMINISM F1b card OFULL re-run == P0a-core stored output:", det_same, "/", len(items))
print("D7_O0_equals_D7_OFULL (F1bp):", sum(it["F1bp_D7_O0"] == it["F1bp_D7_OFULL"] for it in items), "/", len(items))
outp = os.path.join(C.TEXT, "p0a_c7_items.json")
with open(outp, "w", encoding="utf-8", newline="\n") as f:
    json.dump(items, f, ensure_ascii=False, indent=1)
print("ITEMS_LOG_C7", outp, "sha256", C.sha256_file(outp))
print("DONE", datetime.datetime.now(datetime.timezone.utc).isoformat())
