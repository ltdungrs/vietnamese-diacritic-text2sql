# -*- coding: utf-8 -*-
# F16 S2 round-2 fix 1: list metrics.json ids whose formatted value differs between a git revision and the working tree.
# usage: python diff_metrics_vs_head.py <rev> <out.txt>   (reads `git show <rev>:<metrics.json>`; never touches .git directly)
import os, sys, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.abspath(os.path.join(HERE, ".."))
rev, out = sys.argv[1], sys.argv[2]
rp = subprocess.run(["git", "ls-files", "--full-name", "metrics.json"], cwd=D, capture_output=True, text=True, check=True).stdout.strip()
old = json.loads(subprocess.run(["git", "show", f"{rev}:{rp}"], cwd=D, capture_output=True, check=True).stdout.decode("utf-8"))
new = json.load(open(os.path.join(D, "metrics.json"), encoding="utf-8"))
ch = [(k, old[k], new[k]) for k in sorted(set(old) & set(new)) if old[k] != new[k]]
lines = [f"metrics.json formatted-value changes, {rev} -> working tree (S2 r2 fix 1, double rounding): {len(ch)} changed; "
         f"added {sorted(set(new) - set(old))}; removed {sorted(set(old) - set(new))}"] + [f"{k}: {a} -> {b}" for k, a, b in ch]
open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("\n".join(lines))
