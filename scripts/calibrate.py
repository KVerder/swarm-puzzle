"""Calibration sweep with rule-based agents (no LLM): how do noise, texture and team size
move the rule-based solver? Purpose: pick a noise level at which a lone solver and a
no-communication swarm stay clearly below ceiling, leaving room for communication to help.

Every run writes a full JSONL log to runs/calibration/<run>.jsonl and one summary line to
runs/calibration/summary.jsonl.

Usage: uv run python scripts/calibrate.py --puzzle build/p30_h0_s1 --ticks 1500 --workers 10
"""
import argparse
import itertools
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx

from swarm.asset import load_puzzle
from swarm.baselines import GreedyAgent, run
from swarm.engine import EngineConfig, World
from swarm.fitcache import FitCache
from swarm.runlog import RunLogger


def one(job):
    puzzle_dir, n_agents, noise, texture, seed, ticks, out = job
    pz = load_puzzle(puzzle_dir)
    g = nx.empty_graph(n_agents)  # no communication at all
    cfg = EngineConfig(seed=seed, noise_sigma=noise, use_texture=texture)
    cache = FitCache.for_puzzle_dir(puzzle_dir)  # shared across runs/processes; results identical
    w = World(pz, g, cfg, fit_cache=cache)
    name = f"{Path(puzzle_dir).name}_a{n_agents}_n{noise}_t{int(texture)}_s{seed}"
    lg = RunLogger(Path(out) / f"{name}.jsonl", w, {"agent": "greedy", "graph": "empty"})
    t = time.time()
    sc = run(w, {a: GreedyAgent(0.5, 0.8, seed=seed * 100 + a) for a in range(n_agents)}, ticks, lg, score_every=100)
    lg.close()
    cache.close()
    return dict(run=name, puzzle=Path(puzzle_dir).name, n_agents=n_agents, noise=noise, texture=texture,
                seed=seed, ticks=w.tick, sec=round(time.time() - t, 1),
                **{k: float(v) for k, v in sc.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--agents", type=int, nargs="+", default=[1, 10])
    ap.add_argument("--noise", type=float, nargs="+", default=[0.0, 0.1, 0.2, 0.3])
    ap.add_argument("--texture", type=int, nargs="+", default=[1, 0])
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--ticks", type=int, default=1500)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", default="runs/calibration")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(a.puzzle, n, z, bool(t), s, a.ticks, a.out)
            for n, z, t, s in itertools.product(a.agents, a.noise, a.texture, range(a.seeds))]
    with ProcessPoolExecutor(a.workers) as ex, open(Path(a.out) / "summary.jsonl", "a") as f:
        for r in ex.map(one, jobs):
            print(json.dumps(r), flush=True)
            f.write(json.dumps(r) + "\n")
            f.flush()


if __name__ == "__main__":
    main()
