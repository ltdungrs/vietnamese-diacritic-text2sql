# -*- coding: utf-8 -*-
# F16 P0b: HF API metadata for the pinned GGUFs (lfs sha256, size, repo sha). No download.
import json, urllib.request, datetime
print("RUN_UTC", datetime.datetime.now(datetime.timezone.utc).isoformat())
for repo, rev, pat in (("Qwen/Qwen2.5-Coder-7B-Instruct-GGUF", "13fb94bfda8c8cf22497dc57b78f391a9acb426a", "q4_k_m"),
                       ("unsloth/Phi-4-mini-instruct-GGUF", "main", "Q4_K_M")):
    u = f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
    d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "f16-probe"}), timeout=60))
    print("REPO", repo, "sha", d.get("sha"), "license", [t for t in d.get("tags", []) if t.startswith("license")])
    for s in d.get("siblings", []):
        if pat in s["rfilename"]:
            print("  FILE", s["rfilename"], "size", s.get("size"), "lfs_sha256", (s.get("lfs") or {}).get("sha256"))
