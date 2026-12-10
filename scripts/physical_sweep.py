"""Sweep of timed physical runs (no video): same rule-based agents, different graphs, noise
levels and seeds. One JSONL log per run in <out>/, one summary line per run in
<out>/summary.jsonl. Plots: scripts/plot_results.py.

Usage:
  uv run python scripts/physical_sweep.py --puzzle build/p30_h0_s1 --agents 10 \
      --noise 0.2 0.3 --seeds 10 --seconds 600 --out runs/physical_sweep
"""
import argparse
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from topology_sweep import TOPOLOGIES, make_graph  # noqa: E402

from swarm.asset import load_puzzle  # noqa: E402
from swarm.engine import EngineConfig, World  # noqa: E402
from swarm.fitcache import FitCache  # noqa: E402
from swarm.physics import PhysicalTable, PhysicsConfig  # noqa: E402
from swarm.physrun import run_physical  # noqa: E402
from swarm.pooling import PoolAgent  # noqa: E402
from swarm.rules import ALL_RULES, RuleAgent  # noqa: E402
from swarm.runlog import RunLogger  # noqa: E402


def one(job):
    puzzle_dir, topo, n, noise, z, seed, seconds, out, agent_kind, rules_off = job
    pz = load_puzzle(puzzle_dir)
    g = make_graph(topo, n, seed)
    w = World(pz, g, EngineConfig(seed=seed, noise_sigma=noise), fit_cache=FitCache.for_puzzle_dir(puzzle_dir))
    tb = PhysicalTable(w, PhysicsConfig(seed=seed))
    if agent_kind == "rules":
        rules = {r: r not in rules_off for r in ALL_RULES}
        agents = {i: RuleAgent(sigma_hat=noise, z=z, seed=seed * 1000 + i, rules=rules) for i in range(n)}
    else:
        agents = {i: PoolAgent(sigma_hat=noise, z=z, seed=seed * 1000 + i, talk=topo != "empty", batch=8)
                  for i in range(n)}
    name = f"{Path(puzzle_dir).name}_{topo}_a{n}_n{noise}_z{z}_s{seed}"
    path = Path(out) / f"{name}.jsonl"
    lg = RunLogger(path, w, {"agent": agent_kind, "rules_off": list(rules_off), "graph": topo, "z": z, "physics": tb.c.__dict__,
                             "seconds": seconds, "edges_n": g.number_of_edges()})
    t = time.time()
    final = run_physical(w, agents, tb, seconds, lg)
    lg.close()
    tb.close()
    return dict(run=name, log=str(path), agent=agent_kind, rules_off=list(rules_off), puzzle=Path(puzzle_dir).name, topo=topo, n_agents=n,
                edges=g.number_of_edges(), noise=noise, z=z, seed=seed, wall_s=round(time.time() - t, 1),
                **{k: (float(v) if isinstance(v, (int, float)) else v) for k, v in final.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--topo", nargs="+", default=TOPOLOGIES)
    ap.add_argument("--agents", type=int, default=10)
    ap.add_argument("--noise", type=float, nargs="+", default=[0.2, 0.3])
    ap.add_argument("--z", type=float, default=2.0)
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--seconds", type=float, default=600.0)
    ap.add_argument("--workers", type=int, default=11)
    ap.add_argument("--out", default="runs/physical_sweep")
    ap.add_argument("--agent", choices=["pool", "rules"], default="pool")
    ap.add_argument("--rules-off", nargs="*", default=[], choices=list(ALL_RULES))
    ap.add_argument("--seeds-from", type=int, default=0)
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(a.puzzle, t, a.agents, nz, a.z, s, a.seconds, a.out, a.agent, tuple(a.rules_off))
            for nz, s, t in itertools.product(a.noise, range(a.seeds_from, a.seeds_from + a.seeds), a.topo)]
    with ProcessPoolExecutor(a.workers) as ex, open(Path(a.out) / "summary.jsonl", "a") as f:
        for r in ex.map(one, jobs):
            print(json.dumps({k: r[k] for k in ("run", "physical_correct", "physical_wrong", "seconds", "wall_s")}),
                  flush=True)
            f.write(json.dumps(r) + "\n")
            f.flush()


if __name__ == "__main__":
    main()
