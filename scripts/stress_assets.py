"""Stress-test the asset pipeline over many (n, heterogeneity, seed) and check invariants.

Usage: uv run python scripts/stress_assets.py --n 10 30 100 --het 0 0.5 0.9 --seeds 5
Prints one JSON line per build and a summary; exit code 1 if any invariant fails.
"""
import argparse
import json
import sys
import time

import networkx as nx
import numpy as np

from swarm import geometry as G
from swarm.asset import build_puzzle, load_vase
from swarm.fit import match_faces


def check(pz) -> list[str]:
    errs = []
    p = pz.params
    if abs(p["shard_volume_sum"] / p["vase_volume"] - 1) > 1e-6:
        errs.append(f"volume ratio {p['shard_volume_sum'] / p['vase_volume']}")
    if p["unmatched_faces"]:
        errs.append(f"unmatched faces {p['unmatched_faces']}")
    seen = set()
    for a, i, b, j in pz.adjacency:
        seen |= {(a, i), (b, j)}
        fa, fb = pz.shards[a].faces[i], pz.shards[b].faces[j]
        ca = G.apply(pz.shards[a].true_pose, fa.centroid[None])[0]
        cb = G.apply(pz.shards[b].true_pose, fb.centroid[None])[0]
        if np.linalg.norm(ca - cb) > 1e-5:
            errs.append(f"partner faces apart {a},{i}-{b},{j}")
        # the engine's alignment must recover the true relative pose (snap correctness)
        m = match_faces(fa, fb)
        Tt = G.inv_pose(pz.shards[a].true_pose) @ pz.shards[b].true_pose
        dt, dr = G.pose_distance(m.rel_pose, Tt, 0)
        if dt > 1e-3 or dr > np.radians(2):
            errs.append(f"alignment wrong for true pair {a},{i}-{b},{j}: {dt * 1e3:.2f} mm {np.degrees(dr):.1f} deg")
    allf = {(s.id, k) for s in pz.shards for k in range(len(s.faces))}
    if seen != allf:
        errs.append(f"{len(allf - seen)} faces without partner")
    bad = [s.id for s in pz.shards if not s.mesh.is_watertight]
    if bad:
        errs.append(f"non-watertight shards {bad}")
    g = nx.Graph()
    g.add_nodes_from(s.id for s in pz.shards)
    g.add_edges_from((a, b) for a, _, b, _ in pz.adjacency)
    if not nx.is_connected(g):
        errs.append("adjacency graph disconnected")
    if len(set(pz.anchors)) != 3:
        errs.append("anchors not distinct")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, nargs="+", default=[10, 30, 100])
    ap.add_argument("--het", type=float, nargs="+", default=[0.0, 0.5, 0.9])
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()
    vase = load_vase("polyhaven-antique-ceramic-vase-01.glb")
    fails = 0
    for n in a.n:
        for h in a.het:
            for s in range(a.seeds):
                t = time.time()
                try:
                    pz = build_puzzle(vase, n, h, s)
                    errs = check(pz)
                    info = dict(n=n, het=h, seed=s, shards=pz.params["n_shards"], raw=pz.params["n_raw_pieces"],
                                pairs=len(pz.adjacency), sec=round(time.time() - t, 1), errors=errs)
                except Exception as e:  # noqa: BLE001
                    errs = [f"exception {type(e).__name__}: {e}"]
                    info = dict(n=n, het=h, seed=s, errors=errs)
                fails += bool(errs)
                print(json.dumps(info), flush=True)
    print(f"SUMMARY builds={len(a.n) * len(a.het) * a.seeds} failed={fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
