# -*- coding: utf-8 -*-
# F16 P0a core: licence + disk check, then pinned download of F1b, F1c and tokenizer-only files (M1-M4).
import hashlib, json, os, shutil, sys, datetime
from huggingface_hub import HfApi, hf_hub_download

ROOT = r"D:\f16_models"
NEED_FREE_GB = 10.0
api = HfApi()

MODELS = [
    ("F1b", "peterhung/vietnamese-accent-marker-xlm-roberta", "3c8f1900acd7", "license:apache-2.0",
     {"pytorch_model.bin": "fdb398edb23ad185a8d90e67476161390d821a2d4cc4f287752cc1b71d18600c"}),
    ("F1c", "Helsinki-NLP/opus-mt-vi-en", "c8d2853e77f5", "license:apache-2.0",
     {"pytorch_model.bin": None}),
]
EXPECT_PREFIX = {"F1c": ("b824e712", "e58d")}
TOKENIZERS = [
    ("M1", "Qwen/Qwen2.5-Coder-7B-Instruct", None, "license:apache-2.0"),
    ("M2", "Qwen/Qwen2.5-7B-Instruct", None, "license:apache-2.0"),
    ("M3", "Qwen/Qwen3-4B", None, "license:apache-2.0"),
    ("M4", "microsoft/Phi-4-mini-instruct", "cfbefacb9925", "license:mit"),
]
TOK_FILES = ["tokenizer.json", "tokenizer_config.json"]
SKIP_WEIGHTS = (".safetensors", ".h5", ".msgpack", ".ot", "tf_model", "flax_model", "rust_model", ".onnx")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def resolve(repo, short):
    info = api.model_info(repo, revision=short or "main", files_metadata=True)
    if short and not info.sha.startswith(short):
        sys.exit(f"REV MISMATCH {repo} {short} {info.sha}")
    return info


print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
free_gb = shutil.disk_usage("D:\\").free / 1e9
print(f"DISK D: free_GB={free_gb:.1f} need>={NEED_FREE_GB}")
if free_gb < NEED_FREE_GB:
    sys.exit("ABORT: not enough free disk")

plan = []
for tag, repo, short, lic, _ in MODELS:
    info = resolve(repo, short)
    tags = [t for t in info.tags if t.startswith("license:")]
    print(f"{tag} {repo} rev={info.sha} licence={tags} gated={info.gated}")
    if lic not in tags or info.gated:
        sys.exit(f"ABORT: licence/gating check failed for {repo}")
    files = [s for s in info.siblings if not s.rfilename.endswith(SKIP_WEIGHTS) and not s.rfilename.startswith(".")]
    total = sum((s.size or 0) for s in files)
    print(f"   files={len(files)} bytes={total}")
    plan.append((tag, repo, info.sha, files))

tok_plan = []
for tag, repo, short, lic in TOKENIZERS:
    info = resolve(repo, short)
    tags = [t for t in info.tags if t.startswith("license:")]
    print(f"{tag} {repo} rev={info.sha} licence={tags} gated={info.gated} (tokenizer files only)")
    if lic not in tags or info.gated:
        sys.exit(f"ABORT: licence/gating check failed for {repo}")
    tok_plan.append((tag, repo, info.sha))

for tag, repo, rev, files in plan:
    d = os.path.join(ROOT, tag)
    for s in files:
        p = hf_hub_download(repo, s.rfilename, revision=rev, local_dir=d)
        lfs = s.lfs.sha256 if s.lfs else None
        got = sha256(p)
        ok = "" if lfs is None else ("LFS_MATCH" if got == lfs else "LFS_MISMATCH")
        print(f"   {tag} {s.rfilename} size={os.path.getsize(p)} sha256={got} {ok}")

for tag, repo, rev in tok_plan:
    d = os.path.join(ROOT, "tok", tag)
    for fn in TOK_FILES:
        p = hf_hub_download(repo, fn, revision=rev, local_dir=d)
        print(f"   {tag} {fn} size={os.path.getsize(p)} sha256={sha256(p)}")

for tag, repo, short, lic, expect in MODELS:
    for fn, full in expect.items():
        got = sha256(os.path.join(ROOT, tag, fn))
        if full:
            print(f"C3_CHECK {tag} {fn} expected_full={full} got={got} {'PASS' if got == full else 'FAIL'}")
        else:
            a, b = EXPECT_PREFIX[tag]
            print(f"C3_CHECK {tag} {fn} expected={a}...{b} got={got} {'PASS' if got.startswith(a) and got.endswith(b) else 'FAIL'}")
print("DONE")
