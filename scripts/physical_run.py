"""One timed physical run: agents work on the PyBullet table for a fixed physical time and the
run is rendered to MP4 (plus a final-frame PNG) and logged (JSONL, replayable).

Usage:
  uv run python scripts/physical_run.py --puzzle build/p30_h0_s1 --agents 6 --graph complete \
      --noise 0.2 --seconds 60 --out runs/physical/p30_complete
"""
import argparse
import json
import time
from pathlib import Path

from swarm.asset import load_puzzle
from swarm.engine import EngineConfig, World
from swarm.fitcache import FitCache
from swarm.physics import PhysicalTable, PhysicsConfig
from swarm.physrun import Recorder, run_physical
from swarm.pooling import PoolAgent
from swarm.runlog import RunLogger
from swarm.render import save_png

import sys
sys.path.insert(0, str(Path(__file__).parent))
from topology_sweep import make_graph  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--agents", type=int, default=6)
    ap.add_argument("--graph", default="complete")
    ap.add_argument("--noise", type=float, default=0.2)
    ap.add_argument("--z", type=float, default=2.0)
    ap.add_argument("--seconds", type=float, default=600.0)  # cap; runs end when solved
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--workers", type=int, default=None, help="render processes (default: cores - 2)")
    ap.add_argument("--vase", default="polyhaven-antique-ceramic-vase-01.glb",
                    help="original model, for textured rendering ('' = flat colours)")
    ap.add_argument("--out", default="runs/physical/run")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pz = load_puzzle(a.puzzle)
    g = make_graph(a.graph, a.agents, a.seed)
    w = World(pz, g, EngineConfig(seed=a.seed, noise_sigma=a.noise), fit_cache=FitCache.for_puzzle_dir(a.puzzle))
    tb = PhysicalTable(w, PhysicsConfig(seed=a.seed))   # rendering builds its own textured scene
    agents = {i: PoolAgent(sigma_hat=a.noise, z=a.z, seed=a.seed * 1000 + i, talk=a.graph != "empty", batch=8)
              for i in range(a.agents)}
    lg = RunLogger(Path(f"{out}.jsonl"), w, {"agent": "pool", "graph": a.graph, "z": a.z,
                                                  "physics": tb.c.__dict__, "seconds": a.seconds})
    title = (f"{Path(a.puzzle).name}: {a.agents} agents, {a.graph} graph, noise {a.noise}, "
             f"{a.seconds:.0f} s limit")
    rec = None if a.no_video else Recorder(tb, Path(f"{out}.mp4"), a.puzzle, vase_path=a.vase or None, cap_s=a.seconds,
                                          fps=a.fps, workers=a.workers, title=title)
    t0 = time.time()
    final = run_physical(w, agents, tb, a.seconds, lg, rec)
    lg.close()
    if rec:
        rec.close()
        save_png(Path(f"{out}.png"), rec.last)
    tb.close()
    final["wall_s"] = round(time.time() - t0, 1)
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in final.items()}))


if __name__ == "__main__":
    main()
