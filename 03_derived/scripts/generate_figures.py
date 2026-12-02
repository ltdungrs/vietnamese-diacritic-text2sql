# -*- coding: utf-8 -*-
# F16: redraw 03_derived/figures/fig_<name>.png 100% from the raw grid CSVs (evidence/grid/g4p_manifest.csv + g4p_flags_<M>.csv, run r0, T1);
# reuses the cell aggregation of evidence/grid/g4p_figures.py (not modified). Every plotted EX is asserted equal to metrics.json exk_/n_t1,
# so a figure can never disagree with the tables or prose. fig_pipeline.png is a data-free schematic.
# Palette: categorical slots 1-4 of the dataviz reference palette (validated: CVD/normal-vision PASS; contrast WARN relieved by direct labels,
# distinct markers and tab_ex_cells as the table view). Sized for sn-jnl text width (included at 0.9 linewidth), 300 dpi.
# usage: python -I generate_figures.py
import os, csv, json, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Patch

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = os.path.dirname(HERE)
R = os.path.dirname(D3)
GRID = os.path.join(R, "evidence", "grid")
OUT = os.path.join(D3, "figures")
N = json.load(open(os.path.join(D3, "metrics.json"), encoding="utf-8"))
MODELS = ("M1", "M2", "M3", "M4")
COL = {"M1": "#257de0", "M2": "#f47230", "M3": "#00b894", "M4": "#f2a600"}
JIT = {"M1": -0.18, "M2": -0.06, "M3": 0.06, "M4": 0.18}  # horizontal offsets at OTONE so close values (M1/M2) do not hide each other
MK = {"M1": "o", "M2": "s", "M3": "^", "M4": "D"}
INK, INK2, GRIDC = "#191919", "#666666", "#e3e3e3"
plt.rcParams.update({"font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans", "savefig.facecolor": "white"})
DPI = 300


def load():
    man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, "g4p_manifest.csv"), encoding="utf-8"))}
    acc = collections.defaultdict(list)
    for m in ("M1", "M2", "M3", "M4", "M1f1a"):
        p = os.path.join(GRID, f"g4p_flags_{m}.csv")
        for r in csv.DictReader(open(p, encoding="utf-8")):
            c = man[r["call_id"]]
            if c["run"] == "r0" and c["item_set"] == "T1":
                acc[(c["model"], c["arm"], c["level"])].append(int(r["ex"]))
    n = int(N["n_t1"])
    ex = {}
    for k, xs in acc.items():
        assert len(xs) == n, (k, len(xs))
        i = "exk_%s_%s_%s" % (k[0].lower(), k[1].lower(), k[2].lower())
        assert i in N and int(N[i]) == sum(xs), (i, sum(xs), N.get(i))
        ex[k] = 100.0 * sum(xs) / n
    return ex, n


def style(ax):
    ax.grid(axis="y", color=GRIDC, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=2)


def fig_ex_by_level(ex, n):
    lv = ["O0", "OMIX25", "OMIX50", "OFULL"]
    fig, ax = plt.subplots(figsize=(6.0, 3.0))
    xo = len(lv) + 0.6
    for m in MODELS:
        xs = [i for i, l in enumerate(lv) if (m, "F0", l) in ex]
        ys = [ex[(m, "F0", lv[i])] for i in xs]
        ax.plot(xs, ys, color=COL[m], lw=2, marker=MK[m], ms=6, mec="white", mew=1, zorder=3)
        ax.plot([xo + JIT[m]], [ex[(m, "F0", "OTONE")]], color=COL[m], marker=MK[m], ms=6, mec="white", mew=1, ls="none", zorder=3)
        ax.annotate(m, (xs[0], ys[0]), xytext=(-8, 0), textcoords="offset points", ha="right", va="center", color=INK, fontsize=8)
    ax.axvline(len(lv) - 0.2, color=INK2, lw=0.6, ls=(0, (3, 3)))
    ax.set_xticks(list(range(len(lv))) + [xo])
    ax.set_xticklabels(lv + ["OTONE"])
    ax.set_xlim(-0.7, xo + 0.4)
    ax.set_ylim(0, 80)
    ax.set_ylabel("EX, F0 (%%, n = %d)" % n)
    ax.text((len(lv) - 1) / 2, 77, "dose levels", ha="center", va="top", color=INK2, fontsize=7)
    ax.text(xo, 77, "tone marks only", ha="center", va="top", color=INK2, fontsize=7)
    style(ax)
    ax.legend(handles=[plt.Line2D([], [], color=COL[m], marker=MK[m], lw=2, mec="white", label=m) for m in MODELS],
              loc="lower left", ncol=4, frameon=False, fontsize=7)
    fig.tight_layout()
    p = os.path.join(OUT, "fig_ex_by_level.png")
    fig.savefig(p, dpi=DPI)
    plt.close(fig)
    return p


def fig_ex_by_arm(ex, n):
    arms = [("F0", "F0"), ("F2", "F2"), ("F1b", "F1b"), ("F1bp", "F1b′"), ("F1c", "F1c"), ("F1a", "F1a")]
    c0, c1 = "#84b9f3", "#1b64be"
    fig, axs = plt.subplots(1, 4, figsize=(6.6, 2.7), sharey=True)
    w = 0.38
    for ax, m in zip(axs, MODELS):
        am = [(a, lab) for a, lab in arms if (m, a, "OFULL") in ex]
        for j, (a, lab) in enumerate(am):
            o0 = ex.get((m, a, "O0"))
            copy = o0 is None and a in ("F1b", "F1bp")
            if copy:
                o0 = ex[(m, a, "OFULL")]
            ax.bar(j - w / 2 - 0.01, o0, w, color="white" if copy else c0, edgecolor=c0, hatch="////" if copy else None, lw=0.8)
            ax.bar(j + w / 2 + 0.01, ex[(m, a, "OFULL")], w, color=c1, lw=0)
        ax.axhline(ex[(m, "F0", "OFULL")], color=INK2, lw=0.6, ls=(0, (3, 3)), zorder=0)
        ax.set_xticks(range(len(am)))
        ax.set_xticklabels([lab for _, lab in am], rotation=90, fontsize=7)
        ax.set_title(m, fontsize=8, color=INK)
        ax.set_ylim(0, 80)
        style(ax)
    axs[0].set_ylabel("EX (%%, n = %d)" % n)
    fig.legend(handles=[Patch(color=c0, label="O0 (intact)"), Patch(color=c1, label="OFULL (stripped)"),
                        Patch(facecolor="white", edgecolor=c0, hatch="////", label="O0 restorer cell = copy of OFULL"),
                        plt.Line2D([], [], color=INK2, lw=0.6, ls=(0, (3, 3)), label="F0 at OFULL")],
               loc="upper center", ncol=4, frameon=False, fontsize=7, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    p = os.path.join(OUT, "fig_ex_by_arm.png")
    fig.savefig(p, dpi=DPI)
    plt.close(fig)
    return p


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 40)
    ax.axis("off")

    def box(x, y, w, h, t, fc="#f4f4f4"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec=INK2, lw=0.7))
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=6.8, color=INK, linespacing=1.25)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=0.7, shrinkA=0, shrinkB=0))

    box(1, 15, 13, 10, "Vietnamese\nquestion (O0)")
    box(19, 15, 15, 10, "Orthography\nperturbation\nOTONE, OMIX25,\nOMIX50, OFULL")
    arrow(14.8, 20, 18.6, 20)
    routes = [("F0  no repair", 34), ("F1a  same-model restoration", 27.5), ("F1b / F1b′  dedicated restorer", 21),
              ("F1c  translate to English", 14.5), ("F2  diacritic-folded linking", 8)]
    for t, y in routes:
        box(40, y - 2.4, 25, 4.8, t, fc="#e8f1fc" if t.startswith("F2") else "#f4f4f4")
        arrow(34.8, 20, 39.6, y)
        arrow(65.4, y, 70.2, 20)
    box(70.6, 15, 12, 10, "LLM\ntext-to-SQL\n(local GGUF)")
    box(87, 15, 12, 10, "Execute on\noriginal DB\nvs gold: EX")
    arrow(83.4, 20, 86.6, 20)
    ax.text(52.5, 1.0, "input-side repair routes (F1x)  |  schema-linking route (F2)", ha="center", fontsize=6.5, color=INK2)
    fig.tight_layout(pad=0.2)
    p = os.path.join(OUT, "fig_pipeline.png")
    fig.savefig(p, dpi=DPI)
    plt.close(fig)
    return p


def main():
    os.makedirs(OUT, exist_ok=True)
    ex, n = load()
    for p in (fig_ex_by_level(ex, n), fig_ex_by_arm(ex, n), fig_pipeline()):
        print("wrote", os.path.relpath(p, R).replace("\\", "/"))
    print("cells plotted", len(ex), "| all asserted equal to metrics.json exk_* / n_t1 =", n)
    print("DONE")


if __name__ == "__main__":
    main()
