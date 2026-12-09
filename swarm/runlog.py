"""[G] Run logs: append-only JSONL, one file per run, plus deterministic replay.

Line types
- {"type":"header", ...}       puzzle id/params, engine config, graph edges, ownership, agents
- {"type":"action", ...}       every resolved action with its result (tick, agent, action, result)
- {"type":"tick", ...}         end-of-tick state digest (and score snapshot every k ticks)
- {"type":"final", ...}        final scores, ticks used, digest

Replay rebuilds a World from the header and re-submits the logged actions tick by tick; the
state digest after every tick must match the logged one (tests/test_runlog.py).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import networkx as nx

from .engine import EngineConfig, World, _jsonable


class RunLogger:
    def __init__(self, path: str | Path, world: World, meta: dict | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.f = self.path.open("w")
        self._n_hist = 0
        self.world = world
        self.write({"type": "header", "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "puzzle_params": world.pz.params, "anchors": world.pz.anchors,
                    "engine": world.config_dict(), "n_agents": world.n_agents,
                    "edges": [list(e) for e in world.graph.edges],
                    "ownership": {str(k): v for k, v in world.initial_ownership.items()},
                    "meta": meta or {}})

    def write(self, obj: dict) -> None:
        self.f.write(json.dumps(_jsonable(obj)) + "\n")

    def after_step(self, scores: dict | None = None) -> None:
        w = self.world
        for h in w.history[self._n_hist:]:
            self.write({"type": "action", **h})
        self._n_hist = len(w.history)
        rec = {"type": "tick", "tick": w.tick, "digest": w.state_digest()}
        if scores is not None:
            rec["scores"] = scores
        self.write(rec)

    def final(self, scores: dict, extra: dict | None = None) -> None:
        self.write({"type": "final", "tick": self.world.tick, "digest": self.world.state_digest(),
                    "scores": scores, **(extra or {})})
        self.f.flush()

    def close(self) -> None:
        self.f.close()


def read_log(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def replay(path: str | Path, puzzle) -> tuple[World, bool, list[str]]:
    """Re-run the logged actions. Returns (world, all digests matched, mismatch notes)."""
    recs = read_log(path)
    hdr = recs[0]
    assert hdr["type"] == "header"
    g = nx.Graph()
    g.add_nodes_from(range(hdr["n_agents"]))
    g.add_edges_from(tuple(e) for e in hdr["edges"])
    cfg = EngineConfig(**hdr["engine"])
    own = {int(k): v for k, v in hdr["ownership"].items()}
    w = World(puzzle, g, cfg, ownership=own)
    problems = []
    pending: dict[int, list] = {}
    for r in recs[1:]:
        if r["type"] == "action":
            pending.setdefault(r["tick"], []).append(r)
        elif r["type"] == "tick":
            t = r["tick"] - 1
            logged = pending.pop(t, [])
            for a in logged:
                w.submit(a["agent"], tuple(a["action"]))
            n0 = len(w.history)
            w.step()
            got = [json.loads(json.dumps(_jsonable(h))) for h in w.history[n0:]]
            want = [{k: a[k] for k in ("tick", "agent", "action", "result")} for a in logged]
            if got != want:
                problems.append(f"action results differ at tick {t}")
            if w.state_digest() != r["digest"]:
                problems.append(f"digest mismatch at tick {r['tick']}")
    ok = not problems and (recs[-1]["type"] != "final" or recs[-1]["digest"] == w.state_digest())
    if recs[-1]["type"] == "final" and recs[-1]["digest"] != w.state_digest():
        problems.append("final digest mismatch")
    return w, ok, problems
