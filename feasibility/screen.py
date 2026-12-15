"""Rebuild the complete, exploratory development resolution screen.

This intentionally exposes no validation option. It is for tuning only.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import replace
import json
from pathlib import Path

import numpy as np

from .game import N, draw, play
from .networks import graph

ROOT = Path(__file__).resolve().parents[1] / "results/v3.1"
BOTH = (.125, .15, .175, .2, .25, .35, .5)
AREA = (.125, .2, .25, .35, .5)


def variants(fixture):
    for step in BOTH:
        d = draw(fixture, step)
        arms = ("coarse", "records")
        if step not in (.35, .5):
            arms += ("careful", "expert")
        yield "both", d, arms
        if step in AREA:
            changed = d.coarse.copy()
            changed[:, 1] = d.fine[:, 1]
            yield "area", replace(d, coarse=changed), ("coarse", "records")
    # Same random 1-of-3 partition as the complementary bench diagnostic.
    d = draw(fixture, .5)
    one = d.required[d.shard] != d.tools[d.owner[d.shard]]
    for label, mask in (("one", one), ("two", ~one)):
        changed = np.where(mask[:, None], d.coarse, d.fine)
        yield label, replace(d, coarse=changed), ("coarse", "records")


def block(fixture):
    graphs = [graph(N, k, family, fixture["seed"])
              for family in ("modular", "random") for k in (4, 6)]
    result = []
    for setting, d, arms in variants(fixture):
        for arm in arms:
            games = [play(d, g, arm) for g in (graphs if arm in ("records", "expert") else graphs[:1])]
            result.append(dict(seed=d.seed, setting=setting, grid=d.step, arm=arm, games=len(games),
                               **{f"by{h}": sum(s["curve"][h-1] == 42 for s in games)
                                  for h in (18, 24, 30, 36)},
                               placed24=sum(s["curve"][23] for s in games)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    fixtures = (ROOT / "fixtures/dev.jsonl").read_text().splitlines()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [r for b in pool.map(block, map(json.loads, fixtures)) for r in b]
    with args.output.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
