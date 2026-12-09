"""Build puzzle variants from the vase GLB.

Usage: uv run python scripts/build_assets.py --n 30 100 --het 0 0.5 --seed 1
Writes build/p{n}_h{het}_s{seed}/puzzle.{npz,json} and a preview PNG.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from swarm.asset import build_puzzle, load_vase, save_puzzle
from swarm.render import contact_sheet, render_views, save_png


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", default="polyhaven-antique-ceramic-vase-01.glb")
    ap.add_argument("--n", type=int, nargs="+", default=[30])
    ap.add_argument("--het", type=float, nargs="+", default=[0.0])
    ap.add_argument("--seed", type=int, nargs="+", default=[1])
    ap.add_argument("--out", default="build")
    ap.add_argument("--no-preview", action="store_true")
    a = ap.parse_args()
    vase = load_vase(a.glb)
    for n in a.n:
        for h in a.het:
            for s in a.seed:
                t = time.time()
                pz = build_puzzle(vase, n, h, s)
                d = Path(a.out) / f"p{n}_h{h:g}_s{s}"
                save_puzzle(pz, d)
                if not a.no_preview:
                    ex = {}
                    for sh in pz.shards:
                        P = sh.true_pose.copy()
                        c = P[:3, 3]
                        P[:3, 3] = c + np.array([c[0], 0, c[2]]) * 0.6
                        ex[sh.id] = P
                    imgs = [im for im, _ in render_views(pz, ex, views=[(0, 10), (120, 10), (240, 10), (30, 70)], size=256)]
                    save_png(d / "exploded.png", contact_sheet(imgs))
                info = dict(pz.params, anchors=pz.anchors, n_adjacent_pairs=len(pz.adjacency),
                            seconds=round(time.time() - t, 1))
                print(d, json.dumps(info))


if __name__ == "__main__":
    main()
