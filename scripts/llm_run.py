"""One physical try with LLM agents (local Ollama model). Logs everything (JSONL, replayable),
optionally renders the 10x video, and prints the result plus thinking spend.

Usage:
  uv run python scripts/llm_run.py --model qwen3.5:4b --agents 4 --graph ring --seconds 30 --out runs/llm/smoke
"""
import argparse
import json
import time
from pathlib import Path

from swarm.analysis import timeline
from swarm.asset import load_puzzle
from swarm.engine import EngineConfig, World
from swarm.fitcache import FitCache
from swarm.graphs import GRAPHS, make_graph
from swarm.llm import OllamaBackend
from swarm.llm_agent import LLMAgent
from swarm.physics import PhysicalTable, PhysicsConfig
from swarm.physrun import Recorder, run_physical
from swarm.render import save_png
from swarm.runlog import RunLogger


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--agents", type=int, default=4)
    ap.add_argument("--graph", default="ring", choices=GRAPHS)
    ap.add_argument("--noise", type=float, default=0.2)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--num-ctx", type=int, default=16384)
    ap.add_argument("--log-file", default="", help="strategy log text file given to every agent")
    ap.add_argument("--video", action="store_true")
    ap.add_argument("--out", default="runs/llm/smoke")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pz = load_puzzle(a.puzzle)
    g = make_graph(a.graph, a.agents, a.seed)
    w = World(pz, g, EngineConfig(seed=a.seed, noise_sigma=a.noise), fit_cache=FitCache.for_puzzle_dir(a.puzzle))
    tb = PhysicalTable(w, PhysicsConfig(seed=a.seed))
    log_text = Path(a.log_file).read_text() if a.log_file else ""
    agents = {i: LLMAgent(backend=OllamaBackend(a.model, num_ctx=a.num_ctx, seed=a.seed * 1000 + i),
                          strategy_log=log_text, think=a.think, cap_s=a.seconds) for i in range(a.agents)}
    lg = RunLogger(Path(f"{out}.jsonl"), w, {"agent": "llm", "model": a.model, "graph": a.graph, "think": a.think,
                                            "seconds": a.seconds, "physics": tb.c.__dict__})
    rec = Recorder(tb, Path(f"{out}.mp4"), a.puzzle, vase_path="polyhaven-antique-ceramic-vase-01.glb",
                   cap_s=a.seconds, title=f"{a.model}: {a.agents} agents, {a.graph}") if a.video else None
    t0 = time.time()
    final = run_physical(w, agents, tb, a.seconds, lg, rec)
    lg.close()
    if rec:
        rec.close()
        save_png(Path(f"{out}.png"), rec.last)
    tb.close()
    tl = timeline(Path(f"{out}.jsonl"))
    kinds = {}
    for h in w.history:
        if "action" in h:
            k = (h["action"][0], h["result"]["ok"])
            kinds[k] = kinds.get(k, 0) + 1
    print(json.dumps({"final": {k: final[k] for k in ("physical_correct", "physical_wrong", "seconds")},
                      "wall_s": round(time.time() - t0, 1),
                      "actions (kind, ok)": {f"{k[0]}:{k[1]}": v for k, v in sorted(kinds.items())},
                      "messages": tl["messages_sent"], "invalid tool calls": sum(x.invalid_calls for x in agents.values()),
                      "thinking": tl["cognition"].get("total", {})}, indent=1))


if __name__ == "__main__":
    main()
