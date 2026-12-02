# -*- coding: utf-8 -*-
# F16 G4' figures + table (descriptive). Inputs: g4p_manifest.csv + g4p_flags_<M>.csv only. Outputs: figures/*.png, g4p_table_ex.csv.
import os, csv, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8"))}
acc = collections.defaultdict(list)
for m in ("M1", "M2", "M3", "M4", "M1f1a"):
    p = os.path.join(HERE, f"g4p_flags_{m}.csv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            c = man[r["call_id"]]
            if c["run"] == "r0":
                acc[(c["model"], c["arm"], c["level"])].append(int(r["ex"]))
models = sorted({k[0] for k in acc})
with open(os.path.join(HERE, "g4p_table_ex.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["model", "arm", "level", "n", "ex_correct", "ex"])
    for k in sorted(acc):
        w.writerow([*k, len(acc[k]), sum(acc[k]), f"{sum(acc[k]) / len(acc[k]):.4f}"])
os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
LV = ["O0", "OMIX25", "OMIX50", "OTONE", "OFULL"]
fig, ax = plt.subplots(figsize=(6.4, 3.8))
for m, mk in zip(models, "os^D"):
    xs = [i for i, l in enumerate(LV) if (m, "F0", l) in acc and len(acc[(m, "F0", l)]) == 1034]
    ax.plot(xs, [sum(acc[(m, "F0", LV[i])]) / 1034 for i in xs], marker=mk, label=m)
ax.set_xticks(range(len(LV))); ax.set_xticklabels(LV); ax.set_ylabel("EX (T1, n=1034)"); ax.set_ylim(0, 0.8)
ax.set_title("F0 execution accuracy by orthography level"); ax.grid(alpha=.3); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(HERE, "figures", "fig_ex_by_level.png"), dpi=150)
ARMS = [("F0", "O0"), ("F0", "OFULL"), ("F2", "OFULL"), ("F1b", "OFULL"), ("F1bp", "OFULL"), ("F1c", "OFULL"), ("F1a", "OFULL")]
fig, ax = plt.subplots(figsize=(6.4, 3.8))
wdt = 0.8 / len(models)
for j, m in enumerate(models):
    ys = [sum(acc[(m, a, l)]) / len(acc[(m, a, l)]) if (m, a, l) in acc else 0 for a, l in ARMS]
    ax.bar([i + j * wdt for i in range(len(ARMS))], ys, wdt, label=m)
ax.set_xticks([i + wdt * (len(models) - 1) / 2 for i in range(len(ARMS))]); ax.set_xticklabels([f"{a}@{l}" for a, l in ARMS])
ax.set_ylabel("EX (T1, n=1034)"); ax.set_title("Repair routes at OFULL vs intact O0"); ax.grid(axis="y", alpha=.3); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(HERE, "figures", "fig_ex_by_arm.png"), dpi=150)
print("models", models, "cells", len(acc), "-> g4p_table_ex.csv, figures/fig_ex_by_level.png, figures/fig_ex_by_arm.png")
