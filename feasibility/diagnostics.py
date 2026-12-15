"""Descriptive paired graph differences and deadline plot on the frozen validation."""
import argparse
import csv
import json
from pathlib import Path
from statistics import stdev

import numpy as np

from .study import CELLS, H, ROOT


def data(phase="validation", version="revised"):
    with (ROOT / phase / "games.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["version"] == version]
    return rows


def effects(rows):
    """Report the small number of informative blocks, without model-study inference."""
    wins = {(r["seed"], r["cell"]): int(r["solved"]) for r in rows if r["arm"] == "expert"}
    seeds = sorted({s for s, _ in wins})
    cells = np.asarray([[wins[s, c] for c in CELLS] for s in seeds])
    if (cells.shape != (48, 4) or len(wins) != cells.size
            or sum(r["arm"] == "expert" for r in rows) != len(wins)):
        raise ValueError("Missing paired graph outcomes")
    m4, m6, r4, r6 = cells.T
    values = {
        "topology": ((r4 - m4) + (r6 - m6)) / 2,
        "density": ((m6 - m4) + (r6 - r4)) / 2,
        "interaction": ((r6 - r4) - (m6 - m4)).astype(float),
    }
    return {name: dict(mean=float(x.mean()), se=float(stdev(x.tolist()) / len(x)**.5),
                       n=len(x), tied=int((x == 0).sum()))
            for name, x in values.items()}


def plot(rows, dest):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import PercentFormatter

    navy, green, amber = "#162E43", "#006E66", "#B4490A"
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#A9BFC9", "axes.labelcolor": navy,
                         "xtick.color": navy, "ytick.color": navy, "text.color": navy}):
        fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.8, 4.8), gridspec_kw={"width_ratios": [1.45, 1]})
        fig.subplots_adjust(left=.065, right=.965, top=.77, bottom=.23, wspace=.38)
        fig.text(.065, .91, "Information helps by the deadline. Graph differences are smaller.",
                 fontsize=16, weight="bold")
        ax.set_title("Teams finishing by each round", loc="left", weight="bold", pad=10)
        ax.grid(axis="y", color="#E3EBEF")
        ax.axvline(H, color="#8294A4", linestyle="--", linewidth=1.2)
        for arm, label, colour in (("expert", "All records", green),
                                   ("direct", "Direct only", amber), ("blank", "Blank", navy)):
            group = [r for r in rows if r["arm"] == arm]
            values = np.mean([[int(p) == 42 for p in r["trajectory"].split()] for r in group], axis=0)
            ax.step(range(1, 37), values, where="post", color=colour, linewidth=2.3,
                    label=label)
            at_h = values[H - 1]
            ax.scatter([H], [at_h], color=colour, s=32, zorder=3)
            ax.annotate(f"{at_h:.1%}", (H, at_h), xytext=(-7, 6),
                        textcoords="offset points", ha="right", color=colour, weight="bold",
                        bbox=dict(facecolor="white", alpha=.94, edgecolor="none", pad=1.5))
        ax.set(ylim=(0, 1.04), xlim=(1, 36), xticks=(1, 6, 12, 18, 24, 30, 36))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.legend(loc="upper left", frameon=False)
        bx.set_title("All records, solves by round 24", loc="left", weight="bold", pad=10)
        labels = ["Modular, 4", "Modular, 6", "Random, 4", "Random, 6"]
        counts = [sum(int(r["solved"]) for r in rows if r["arm"] == "expert" and r["cell"] == c)
                  for c in CELLS]
        bx.barh(labels, counts, color=green, height=.55)
        bx.invert_yaxis()
        for y, count in enumerate(counts):
            bx.text(count + .65, y, f"{count}/48", va="center", weight="bold")
        bx.set(xlim=(0, 48), xticks=(0, 12, 24, 36, 48))
        fig.text(.065, .105, "48 fresh fractures × 4 paired graphs. The same script forwards on every available turn. Only payload access changes on the left.", fontsize=9.5)
        fig.text(.065, .05, "The four bars reuse the same fractures. They describe this scripted policy and do not establish which graph works best for LLMs.", fontsize=9.5)
        fig.savefig(dest, dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plot", type=Path)
    parser.add_argument("--challenge", action="store_true",
                        help="Also show all exploratory challenge cells and contrasts")
    args = parser.parse_args()
    rows = data()
    print(json.dumps(effects(rows), indent=2))
    if args.challenge:
        for version in ("reference", "half", "area1", "area10"):
            subset = data("challenge", version)
            counts = {cell: sum(int(r["solved"]) for r in subset
                                if r["arm"] == "expert" and r["cell"] == cell)
                      for cell in CELLS}
            print(version, counts, json.dumps(effects(subset), indent=2))
    if args.plot:
        plot(rows, args.plot)
