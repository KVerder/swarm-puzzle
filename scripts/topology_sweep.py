"""Topology sweep with rule-based evidence-pooling agents (swarm/pooling.py).

Same agents, same puzzle, same noise; only the communication graph changes. Each run writes
a full JSONL log to <out>/<run>.jsonl and one summary line to <out>/summary.jsonl.

Usage:
  uv run python scripts/topology_sweep.py --puzzle build/p100_h0_s1 --agents 10 \
      --noise 0.2 0.3 --z 1 2 --seeds 3 --ticks 3000 --out runs/sweep1
"""
import argparse
import itertools
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx

from swarm.analysis import timeline
from swarm.asset import load_puzzle
from swarm.baselines import run
from swarm.engine import EngineConfig, World
from swarm.fitcache import FitCache
from swarm.pooling import PoolAgent
from swarm.runlog import RunLogger

TOPOLOGIES = ["empty", "ring", "lattice4", "smallworld", "star", "complete"]


def make_graph(name: str, n: int, seed: int) -> nx.Graph:
    if name == "empty":
        return nx.empty_graph(n)
    if name == "ring":
        return nx.cycle_graph(n)
    if name == "lattice4":
        return nx.watts_strogatz_graph(n, 4, 0.0)
    if name == "smallworld":   # ring (degree 2) plus rewired shortcuts, same edge count as ring
        return nx.connected_watts_strogatz_graph(n, 2, 0.3, seed=seed) if n > 3 else nx.cycle_graph(n)
    if name == "star":
        return nx.star_graph(n - 1)
    if name == "complete":
        return nx.complete_graph(n)
    raise ValueError(name)


def one(job):
    puzzle_dir, topo, n, noise, z, hops, seed, ticks, out = job
    pz = load_puzzle(puzzle_dir)
    g = make_graph(topo, n, seed)
    cfg = EngineConfig(seed=seed, noise_sigma=noise)
    cache = FitCache.for_puzzle_dir(puzzle_dir)
    w = World(pz, g, cfg, fit_cache=cache)
    name = f"{Path(puzzle_dir).name}_{topo}_a{n}_n{noise}_z{z}_h{hops}_s{seed}"
    agents = {a: PoolAgent(sigma_hat=noise, z=z, hops=hops, seed=seed * 1000 + a) for a in range(n)}
    meta = {"agent": "pool", "graph": topo, "z": z, "hops": hops,
            "edges": [list(e) for e in g.edges]}
    path = Path(out) / f"{name}.jsonl"
    lg = RunLogger(path, w, meta)
    t = time.time()
    sc = run(w, agents, ticks, lg)
    lg.close()
    cache.close()
    tl = timeline(path)
    keep = ("final_correct", "final_wrong", "wrong_placements_total", "t50", "t90", "t100", "fits",
            "joint_compares", "failed_actions", "messages_sent", "message_tokens")
    return dict(run=name, puzzle=Path(puzzle_dir).name, topo=topo, n_agents=n, edges=g.number_of_edges(),
                noise=noise, z=z, hops=hops, seed=seed, ticks=w.tick, sec=round(time.time() - t, 1),
                adjacency_accuracy=float(sc["adjacency_accuracy"]), n_free=int(sc["n_free"]),
                **{k: tl[k] for k in keep})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puzzle", default="build/p100_h0_s1")
    ap.add_argument("--topo", nargs="+", default=TOPOLOGIES)
    ap.add_argument("--agents", type=int, default=10)
    ap.add_argument("--noise", type=float, nargs="+", default=[0.2, 0.3])
    ap.add_argument("--z", type=float, nargs="+", default=[1.0, 2.0])
    ap.add_argument("--hops", type=int, nargs="+", default=[1])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--ticks", type=int, default=3000)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", default="runs/sweep1")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(a.puzzle, t, a.agents, nz, z, h, s, a.ticks, a.out)
            for nz, z, h, s, t in itertools.product(a.noise, a.z, a.hops, a.seeds, a.topo)]
    with ProcessPoolExecutor(a.workers) as ex, open(Path(a.out) / "summary.jsonl", "a") as f:
        for r in ex.map(one, jobs):
            print(json.dumps(r), flush=True)
            f.write(json.dumps(r) + "\n")
            f.flush()


if __name__ == "__main__":
    main()
