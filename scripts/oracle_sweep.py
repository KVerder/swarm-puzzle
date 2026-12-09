"""End-to-end check: the oracle must place every shard correctly on every build.

Builds each (n, h, seed) in memory, runs the oracle on a random small-world graph with a
logged run, replays the log, and reports. Exit code 1 if any run is imperfect.
Usage: uv run python scripts/oracle_sweep.py --n 30 100 300 --het 0 0.5 0.9 --seeds 3
"""
import argparse
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx

from swarm.asset import build_puzzle, load_vase, save_puzzle
from swarm.baselines import OracleAgent, run
from swarm.engine import EngineConfig, World
from swarm.runlog import RunLogger, replay


def one(job):
    n, h, seed, out = job
    t = time.time()
    try:
        pz = build_puzzle(load_vase("polyhaven-antique-ceramic-vase-01.glb"), n, h, seed)
        n_agents = max(2, min(20, n // 5))
        g = nx.connected_watts_strogatz_graph(n_agents, min(4, n_agents - 1), 0.2, seed=seed)
        w = World(pz, g, EngineConfig(seed=seed))
        path = Path(out) / f"oracle_p{n}_h{h:g}_s{seed}.jsonl"
        lg = RunLogger(path, w, {"agent": "oracle"})
        sc = run(w, OracleAgent(pz), 5000, lg)
        lg.close()
        _, ok, problems = replay(path, pz)
        errs = []
        if sc["placed_correct"] != 1.0 or sc["n_wrong"] or sc["adjacency_accuracy"] != 1.0:
            errs.append(f"imperfect: {sc}")
            save_puzzle(pz, Path(out) / f"failed_p{n}_h{h:g}_s{seed}")
        if not ok:
            errs.append(f"replay: {problems[:3]}")
        return dict(n=n, het=h, seed=seed, shards=len(pz.shards), agents=n_agents, ticks=w.tick,
                    sec=round(time.time() - t, 1), errors=errs)
    except Exception as e:  # noqa: BLE001
        return dict(n=n, het=h, seed=seed, errors=[f"exception {type(e).__name__}: {e}"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, nargs="+", default=[30, 100, 300])
    ap.add_argument("--het", type=float, nargs="+", default=[0.0, 0.5, 0.9])
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default="runs/oracle_sweep")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(n, h, s, a.out) for n, h, s in itertools.product(a.n, a.het, range(a.seeds))]
    fails = 0
    with ProcessPoolExecutor(a.workers) as ex:
        for r in ex.map(one, jobs):
            fails += bool(r["errors"])
            print(json.dumps(r), flush=True)
    print(f"SUMMARY runs={len(jobs)} failed={fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
