# -*- coding: utf-8 -*-
# F16 PREREG D10(iv) / investor round 5 N-14: pre-declared restoration-metric sensitivity, F1b' (yammdd) with num_beams=4.
# Not a SQL arm. CPU only, 4 threads. Same 200 P0a items, same D7 procedure (strip -> lowercase -> restore -> NFC), same D10(ii)
# re-split + re-case and the same scoring code as the greedy confirmatory cell (c7_posthoc_resplit.py). Greedy is NOT regenerated:
# it is read from items_text/p0a_c7_items.json (key F1bp_D7_OFULL). Only change vs c7_run_restorers.py yammdd(): num_beams 1 -> 4.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["MKL_NUM_THREADS"] = "4"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
import sys, json, time, datetime, platform, re, difflib, unicodedata, csv, ctypes
HERE = os.path.dirname(os.path.abspath(__file__))
P0A = os.path.join(HERE, "..", "p0a")
sys.path.insert(0, P0A)
import numpy as np, h5py, torch
from transformers import AutoTokenizer, MBartConfig, MBartForConditionalGeneration, GenerationConfig
import p0a_common as C

MIN_FREE_GB = 4.0


class MEMSTAT(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def free_gb():
    st = MEMSTAT(); st.dwLength = ctypes.sizeof(MEMSTAT)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
    return st.ullAvailPhys / 1024 ** 3


def ram_guard(tag):
    g = free_gb()
    if g < MIN_FREE_GB:
        sys.exit(f"ABORT: free RAM {g:.2f} GB < {MIN_FREE_GB} GB at {tag}")
    return g


torch.set_num_threads(4)
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
print("python", platform.python_version(), "torch", torch.__version__, "torch.version.cuda", torch.version.cuda, "cuda_available",
      torch.cuda.is_available(), "num_threads", torch.get_num_threads(), "OMP", os.environ["OMP_NUM_THREADS"], "MKL",
      os.environ["MKL_NUM_THREADS"], "CUDA_VISIBLE_DEVICES", repr(os.environ["CUDA_VISIBLE_DEVICES"]))
if torch.cuda.is_available() or torch.get_num_threads() != 4:
    sys.exit("ABORT: not CPU-only/4 threads")
print("FREE_RAM_GB start", round(ram_guard("start"), 2))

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
print("FREE_RAM_GB after model load", round(ram_guard("model load"), 2))


def yammdd(text, beams):
    enc = tok([text], return_tensors="pt")
    with torch.no_grad():
        g = m.generate(**enc, max_new_tokens=256, num_beams=beams, do_sample=False)
    return C.nfc(tok.decode(g[0], skip_special_tokens=True, clean_up_tokenization_spaces=True))


card_in = "toi dang xu ly mot bai toan them dau cho tieng Viet"
card_ref = "tôi đang xử lý một bài toán thêm dấu cho tiếng Việt"
for ln in open(os.path.join(HERE, "c7_run_restorers_stdout.txt"), encoding="utf-8"):
    if ln.startswith("CARD_EXAMPLE"):
        print("CARD_EXAMPLE greedy (existing output, c7_run_restorers_stdout.txt, not regenerated):", ln.strip())
o = yammdd(card_in, 4)
print(f"CARD_EXAMPLE num_beams=4 {card_in} -> {o} | contains 'dấu'={'dấu' in o.split()} | contains 'dầu'={'dầu' in o.split()} | "
      f"exact_card_match={o == card_ref}")


def recase_d7(out, src_):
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


def d7(text, beams):
    s = C.strip_full(text)
    out = C.nfc(yammdd(s.lower(), beams))
    return recase_d7(out, s)


PUN = re.compile(r"\s*([?.,!;:()\"'“”‘’])\s*")
resp = lambda s: " ".join(PUN.sub(r" \1 ", s).split())
norm = lambda s: " ".join(C.nfc(s).split())
TONES = {"̀", "́", "̃", "̉", "̣"}


def tk(w):
    d = unicodedata.normalize("NFD", w); return "".join(c for c in d if c not in TONES), sorted(c for c in d if c in TONES)


def recase(out, src):
    if len(out) == len(src):
        return "".join(o.upper() if s.isupper() else o for o, s in zip(out, src))
    ow, sw = out.split(), src.split()
    if len(ow) == len(sw):
        return " ".join((o.upper() if s.isupper() and len(s) > 1 else (o[:1].upper() + o[1:] if s[:1].isupper() else o)) for o, s in zip(ow, sw))
    return out


def final_text(it, key):
    return recase(resp(norm(it[key])).lower(), it["OFULL"])


def score(items, key, realign, equiv=False):
    q = ok_n = tot = sent = mis = 0
    per = {}
    for it in items:
        g = norm(it["O0"]).split(); hs = final_text(it, key); h = hs.split(); s = hs == " ".join(g); sent += s; mis += len(h) != len(g)
        hm = h
        if realign and len(h) != len(g):
            hm = [""] * len(g)
            for a, b, n in difflib.SequenceMatcher(a=[C.fold(x) for x in g], b=[C.fold(x) for x in h], autojunk=False).get_matching_blocks():
                for t in range(n): hm[a + t] = h[b + t]
        w = 0
        for k, mm in enumerate(it["rel"]):
            if mm:
                hk = hm[k] if k < len(hm) else ""; ok = hk == g[k] or (equiv and tk(hk) == tk(g[k])); tot += 1; ok_n += ok; w += not ok
        q += w > 0
        per[it["idx"]] = (int(s), w, int(len(h) < len(it["OFULL"].split())))
    n = len(items)
    return dict(n=n, R_sent=sent / n, sent=sent, R_rel=ok_n / tot, rel_ok=ok_n, rel_tot=tot, Q=q, Q_rel=q / n, wordcount_mismatch=mis), per


p = os.path.join(C.TEXT, "p0a_c7_items.json")
print("ITEMS_LOG_C7 (greedy source, read-only) sha256", C.sha256_file(p))
items = json.load(open(p, encoding="utf-8"))
gq, _ = score(items, "F1bp_D7_OFULL", False)
print("GREEDY_CROSSCHECK (must equal c7_posthoc_resplit_stdout 'F1b\\' D7 OFULL, re-split + re-case' realign=False):", gq)
assert (gq["Q"], gq["sent"], gq["wordcount_mismatch"], round(gq["R_rel"], 4)) == (40, 141, 22, 0.9106), "greedy cross-check failed"

t_all = time.perf_counter()
rows = []
for n, it in enumerate(items):
    assert C.strip_full(it["O0"]) == it["OFULL"]
    ram_guard(f"item {n}")
    t0, c0 = time.perf_counter(), time.process_time()
    it["F1bp_D7_OFULL_beam4"], it["F1bp_D7_OFULL_beam4_recase"] = d7(it["OFULL"], 4)
    it["F1bp_D7_OFULL_beam4_wall_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    it["F1bp_D7_OFULL_beam4_cpu_ms"] = round((time.process_time() - c0) * 1000, 2)
    rows.append({"idx": it["idx"], "F1bp_D7_OFULL_beam4": it["F1bp_D7_OFULL_beam4"],
                 "F1bp_D7_OFULL_beam4_recase": it["F1bp_D7_OFULL_beam4_recase"]})
    if n % 25 == 0:
        print("progress", n, datetime.datetime.now(datetime.timezone.utc).isoformat(), "free_gb", round(free_gb(), 2), flush=True)
print("BEAM4_WALL_TOTAL_S", round(time.perf_counter() - t_all, 1))

outp = os.path.join(C.TEXT, "p0a_c7_beam4_items.jsonl")
with open(outp, "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("ITEMS_LOG_BEAM4 (gitignored text)", outp, "sha256", C.sha256_file(outp))

summary = {"note": "PREREG D10(iv) pre-declared restoration-metric sensitivity; greedy stays confirmatory; not a SQL arm",
           "procedure": "D7 strip->lower->restore->NFC -> D10(ii) re-split -> re-case; input OFULL; max_new_tokens 256; CPU 4 threads",
           "O0": "not run separately: D7 strips the input first and strip_full(O0)==OFULL asserted 200/200, so D7(O0) input is byte-identical to D7(OFULL)",
           "metrics": {}}
per_all = {}
for key, lab in (("F1bp_D7_OFULL", "greedy"), ("F1bp_D7_OFULL_beam4", "beam4")):
    for ra in (False, True):
        r, per = score(items, key, ra)
        name = f"{lab}__{'difflib_realign_sensitivity' if ra else 'positional_confirmatory'}"
        summary["metrics"][name] = r
        if not ra:
            per_all[lab] = per
        print(f"RESULT {name:45s} n={r['n']} R_sent={r['R_sent']:.4f} ({r['sent']}/{r['n']}) R_rel={r['R_rel']:.4f} "
              f"({r['rel_ok']}/{r['rel_tot']}) Q_rel={r['Q_rel']:.4f} ({r['Q']}/{r['n']}) wordcount_mismatch={r['wordcount_mismatch']}")
drop = {lab: sum(v[2] for v in per_all[lab].values()) for lab in per_all}
same = sum(final_text(it, "F1bp_D7_OFULL") == final_text(it, "F1bp_D7_OFULL_beam4") for it in items)
qg = {i for i, v in per_all["greedy"].items() if v[1] > 0}; qb = {i for i, v in per_all["beam4"].items() if v[1] > 0}
sg = {i for i, v in per_all["greedy"].items() if v[0]}; sb = {i for i, v in per_all["beam4"].items() if v[0]}
summary.update({"word_drop_items_D10iii": drop, "identical_final_text_items": same,
                "Q_discordant": {"wrong_greedy_only": len(qg - qb), "wrong_beam4_only": len(qb - qg), "wrong_both": len(qg & qb)},
                "sent_discordant": {"ok_greedy_only": len(sg - sb), "ok_beam4_only": len(sb - sg), "ok_both": len(sg & sb)}})
print("WORD_DROP items (re-split output shorter than input):", drop)
print("IDENTICAL final text greedy vs beam4:", same, "/", len(items))
print("Q_DISCORDANT", summary["Q_discordant"], "SENT_DISCORDANT", summary["sent_discordant"])
rc = {}
for it in items:
    rc[it["F1bp_D7_OFULL_beam4_recase"]] = rc.get(it["F1bp_D7_OFULL_beam4_recase"], 0) + 1
print("RECASE F1bp_D7_OFULL_beam4", rc)
w = np.array([it["F1bp_D7_OFULL_beam4_wall_ms"] for it in items]); wg = np.array([it["F1bp_D7_OFULL_wall_ms"] for it in items])
summary["time_wall_ms"] = {"beam4_mean": float(w.mean()), "beam4_median": float(np.median(w)), "greedy_mean": float(wg.mean())}
print(f"TIME beam4 wall_ms mean={w.mean():.1f} median={np.median(w):.1f} p95={np.percentile(w,95):.1f} | greedy mean={wg.mean():.1f}")

fl = os.path.join(HERE, "c7_beam4_item_flags.csv")
with open(fl, "w", newline="\n", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow(["idx", "db_id", "sent_ok__greedy", "sent_ok__beam4", "n_rel_wrong__greedy", "n_rel_wrong__beam4",
                 "word_drop__greedy", "word_drop__beam4", "final_text_identical", "recase__beam4"])
    for it in sorted(items, key=lambda x: x["idx"]):
        i = it["idx"]; g, b = per_all["greedy"][i], per_all["beam4"][i]
        wr.writerow([i, it["db_id"], g[0], b[0], g[1], b[1], g[2], b[2],
                     int(final_text(it, "F1bp_D7_OFULL") == final_text(it, "F1bp_D7_OFULL_beam4")), it["F1bp_D7_OFULL_beam4_recase"]])
print("ITEM_FLAGS (text-free)", fl, "sha256", C.sha256_file(fl))
js = os.path.join(HERE, "c7_beam4_summary.json")
with open(js, "w", encoding="utf-8", newline="\n") as f:
    json.dump(summary, f, indent=1)
print("SUMMARY_JSON", js, "sha256", C.sha256_file(js))
print("FREE_RAM_GB end", round(free_gb(), 2))
print("DONE", datetime.datetime.now(datetime.timezone.utc).isoformat())
