"""[G] Run logs: append-only JSONL, one file per run, plus deterministic replay.

Line types
- {"type":"header", ...}       puzzle id/params, engine config, graph edges, ownership, agents
- {"type":"action", ...}       every resolved action or message with its result
                               (tick, agent, action | message, result)
- {"type":"eval", ...}         analysis-only truth: each successful placement/removal and
                               whether the placement was correct (agents never see this)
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
from .scoring import pose_ok


def code_version() -> dict:
    """Git commit of the code that produced a log (replays of logs made by other code
    versions are not expected to match: fit/alignment changes alter scores and poses)."""
    import subprocess
    root = Path(__file__).resolve().parents[1]
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True,
                                timeout=5).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "swarm"], cwd=root,
                                    capture_output=True, text=True, timeout=5).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        commit, dirty = "unknown", True
    return {"commit": commit or "unknown", "swarm_dirty": dirty}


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
                    "code": code_version(), "meta": meta or {}})

    def write(self, obj: dict) -> None:
        self.f.write(json.dumps(_jsonable(obj)) + "\n")

    def after_step(self, scores: dict | None = None) -> None:
        w = self.world
        for h in w.history[self._n_hist:]:
            if "busy_extend" in h:
                self.write({"type": "busy", **h})
                continue
            if "cognition" in h:
                self.write({"type": "cognition", **h})
                continue
            self.write({"type": "action", **h})
            if "message" in h:
                continue
            # analysis-only ground truth (never shown to agents): was a placement correct?
            if h["result"].get("ok") and h["action"][0] == "snap" and h["result"].get("placed"):
                # one line per shard placed (a bench group places several); the pose it was
                # placed at, since another agent may already have removed it this tick
                for sid in h["result"].get("members", [int(h["action"][1])]):
                    self.write({"type": "eval", "tick": h["tick"], "event": "placed", "shard": int(sid),
                                "agent": h["agent"],
                                "correct": bool(pose_ok(w.place_pose[sid], w.pz.shards[sid].true_pose))})
            elif h["result"].get("ok") and h["action"][0] == "remove":
                self.write({"type": "eval", "tick": h["tick"], "event": "removed",
                            "shard": int(h["action"][1]), "agent": h["agent"]})
        self._n_hist = len(w.history)
        rec = {"type": "tick", "tick": w.tick, "digest": w.state_digest(), "behavior_digest": w.behavior_digest()}
        if scores is not None:
            rec["scores"] = scores
        self.write(rec)

    def final(self, scores: dict, extra: dict | None = None) -> None:
        self.write({"type": "final", "tick": self.world.tick, "digest": self.world.state_digest(),
                    "behavior_digest": self.world.behavior_digest(),
                    "scores": scores, **(extra or {})})
        self.f.flush()

    def close(self) -> None:
        self.f.close()


def read_log(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


class LoggedTimer:
    """Replays the busy periods a timer (e.g. physics) assigned in the original run."""

    def __init__(self, recs):
        self.busy = {(r["tick"], r["agent"]): r["busy"] for r in recs if r["type"] == "action" and "busy" in r}

    def on_action(self, world, agent, action, result):
        return {int(a): u for a, u in self.busy.get((world.tick, agent), {}).items()} or None


def replay(path: str | Path, puzzle, on_tick=None) -> tuple[World, bool, list[str]]:
    """Re-run the logged actions. Returns (world, all digests matched, mismatch notes).
    `on_tick(world, t)` is called after each replayed tick t (used by the viewer export).
    Physical runs replay with the logged busy periods and extensions."""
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
    now = code_version()
    then = hdr.get("code", {"commit": "unknown"})
    if then.get("commit") != now["commit"] or then.get("swarm_dirty") or now["swarm_dirty"]:
        problems.append(f"note: log made by code {then.get('commit', '?')[:8]}"
                        f"{' (dirty)' if then.get('swarm_dirty') else ''}, replaying with "
                        f"{now['commit'][:8]}{' (dirty)' if now['swarm_dirty'] else ''}")
    pending: dict[int, list] = {}
    extend: dict[int, list] = {}
    if any(r["type"] == "action" and "busy" in r for r in recs):
        w.timer = LoggedTimer(recs)        # durations came from a timer (physics): reuse them
    for r in recs[1:]:
        if r["type"] == "action":
            pending.setdefault(r["tick"], []).append(r)
        elif r["type"] == "busy":
            extend.setdefault(r["tick"], []).append(r)
        elif r["type"] == "tick":
            t = r["tick"] - 1
            for e in extend.pop(t, []):      # extensions made before this tick's actions
                w.extend_busy(e["agent"], e["busy_extend"], e.get("reason", ""))
            logged = pending.pop(t, [])
            for a in logged:
                if "message" in a:
                    w.submit_message(a["agent"], a["message"]["to"], a["message"]["text"])
                else:
                    w.submit(a["agent"], tuple(a["action"]))
            n0 = len(w.history)
            w.step()
            if on_tick is not None:
                on_tick(w, t)
            got = [json.loads(json.dumps(_jsonable({k: v for k, v in h.items() if k != "busy"})))
                   for h in w.history[n0:] if "busy_extend" not in h and "cognition" not in h]
            want = [{k: a[k] for k in ("tick", "agent", "action", "message", "result") if k in a} for a in logged]
            if got != want:
                problems.append(f"action results differ at tick {t}")
            if w.state_digest() != r["digest"]:
                problems.append(f"digest mismatch at tick {r['tick']}")
        if r["type"] in ("tick","final") and "behavior_digest" in r and r["behavior_digest"] != w.behavior_digest():
            problems.append(f"behavior digest mismatch at tick {r['tick']}")
    if recs[-1]["type"] != "final" or pending or extend:
        problems.append("incomplete run log")
    real = [p for p in problems if not p.startswith("note:")]
    ok = not real and (recs[-1]["type"] != "final" or recs[-1]["digest"] == w.state_digest())
    if recs[-1]["type"] == "final" and recs[-1]["digest"] != w.state_digest():
        problems.append("final digest mismatch")
        ok = False
    return w, ok, problems
