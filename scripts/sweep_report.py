"""Aggregate a topology sweep summary.jsonl into a markdown table (mean ± SD over seeds).

Usage: uv run python scripts/sweep_report.py runs/sweep1/summary.jsonl
"""
import json
import sys
from collections import defaultdict

import numpy as np

COLS = [("final_correct", "correct"), ("final_wrong", "wrong"), ("t50", "t50"), ("ticks", "ticks"),
        ("joint_compares", "2nd opinions"), ("message_tokens", "msg tokens")]


def fmt(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return "–"
    m = np.mean(vals)
    return f"{m:.0f} ± {np.std(vals, ddof=1):.0f}" if len(vals) > 1 else f"{m:.0f}"


def main(path):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    groups = defaultdict(list)
    for r in rows:
        groups[(r["noise"], r["z"], r["hops"], r["topo"])].append(r)
    order = ["empty", "ring", "smallworld", "lattice4", "star", "complete"]
    for key in sorted({k[:3] for k in groups}):
        noise, z, hops = key
        n = len(next(g for k, g in groups.items() if k[:3] == key))
        print(f"\n**σ = {noise}, z = {z:g}, hops = {hops}** ({n} seeds; n_free = {rows[0]['n_free']})\n")
        print("| graph | edges | " + " | ".join(c[1] for c in COLS) + " | t50 reached |")
        print("|---" * (len(COLS) + 3) + "|")
        for topo in sorted({k[3] for k in groups if k[:3] == key}, key=lambda t: order.index(t) if t in order else 99):
            g = groups[key + (topo,)]
            reached = sum(r["t50"] is not None for r in g)
            print(f"| {topo} | {g[0]['edges']} | " + " | ".join(fmt([r[c] for r in g]) for c, _ in COLS)
                  + f" | {reached}/{len(g)} |")


if __name__ == "__main__":
    main(sys.argv[1])
