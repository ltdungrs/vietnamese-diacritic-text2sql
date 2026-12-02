# -*- coding: utf-8 -*-
# F16 P0a core C3 manifest: raw-byte sha256 (no newline normalisation) of models, data, scripts, logs.
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p0a_common as C

HERE = os.path.dirname(os.path.abspath(__file__))
groups = []
for root, dirs, files in os.walk(r"D:\f16_models"):
    dirs[:] = [d for d in dirs if d not in (".cache", ".hf_home")]
    for fn in sorted(files):
        groups.append(("model", os.path.join(root, fn)))
for fn in ["with_original_value_dev_vi.json", "with_english_value_dev_en.json", "with_original_value_tables_vi.json"]:
    groups.append(("data_gitignored", os.path.join(C.RAW, fn)))
groups.append(("item_log_gitignored", os.path.join(C.TEXT, "p0a_items.json")))
for p in sorted(glob.glob(os.path.join(HERE, "*"))):
    if os.path.isfile(p) and not p.endswith("SHA256SUMS_p0a.txt"):
        groups.append(("evidence", p))
out = os.path.join(HERE, "SHA256SUMS_p0a.txt")
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("# raw-byte sha256, no newline normalisation; group  sha256  size  path\n")
    for g, p in sorted(groups, key=lambda x: (x[0], sorted(x[1]) and x[1])):
        f.write(f"{g}  {C.sha256_file(p)}  {os.path.getsize(p)}  {os.path.relpath(p, HERE) if g == 'evidence' else p}\n")
print("WROTE", out, "entries", len(groups))
