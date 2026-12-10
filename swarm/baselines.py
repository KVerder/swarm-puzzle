"""Reference agents and a minimal runner.

- OracleAgent: uses ground truth to pick the correct snap. Upper bound; must reach 100 %.
- RandomAgent: snaps a random held face onto a random open face. Floor.
- GreedyAgent: rule-based, uses only the agent-facing API: fit its held shards against open
  faces one comparison at a time; snap at once if a (noisy) score clears `accept`, else snap
  the best of a full scan if it clears `threshold`. No communication yet (comms layer is P2).

Agents implement `act(world, agent_id) -> action tuple | None` and are only called when
idle. Optional: `before_tick(world, agent_id)` runs every tick for every agent (busy or not),
for reading the inbox and sending messages; `observe(agent_id, result)` gets action results.
They read the world through observation methods; only OracleAgent touches truth.
"""
from __future__ import annotations

import numpy as np

from .engine import World


class OracleAgent:
    def __init__(self, puzzle):
        self.partner = puzzle.true_partner()

    def act(self, w: World, me: int):
        for sid in w.held(me):
            for fi in range(w.n_faces(sid)):
                p = self.partner.get((sid, fi))
                if p and w.is_placed(p[0]):
                    return ("snap", sid, fi, p[0], p[1])
        return None


class RandomAgent:
    def __init__(self, seed: int = 0):
        self.rng = np.random.default_rng(seed)

    def act(self, w: World, me: int):
        held = w.held(me)
        open_ = w.open_faces()
        if not held or not open_:
            return None
        sid = int(self.rng.choice(held))
        fi = int(self.rng.integers(w.n_faces(sid)))
        t, tf = open_[int(self.rng.integers(len(open_)))]
        return ("snap", sid, fi, t, tf)


class GreedyAgent:
    """Per agent state: a queue of (my shard, my face, target, target face) comparisons to
    make against the current open faces, and the best result so far."""

    def __init__(self, threshold: float = 0.5, accept: float = 0.8, seed: int = 0, max_candidates: int = 400):
        self.threshold = threshold  # snap the best candidate of a scan if it clears this
        self.accept = accept        # snap immediately (mid-scan) if a candidate clears this
        self.rng = np.random.default_rng(seed)
        self.max_candidates = max_candidates
        self.queue: dict[int, list] = {}
        self.best: dict[int, tuple[float, tuple] | None] = {}
        self.last_fit: dict[int, tuple] = {}
        self.tried: dict[int, set] = {}

    def observe(self, me: int, result: dict) -> None:
        q = self.last_fit.pop(me, None)
        if q is None or not result.get("ok") or "score" not in result:
            return
        s = result["score"]
        b = self.best.get(me)
        if b is None or s > b[0]:
            self.best[me] = (s, q)

    def _refill(self, w: World, me: int):
        open_ = w.open_faces()
        tried = self.tried.setdefault(me, set())
        cands = [(sid, fi, t, tf) for sid in w.held(me) for fi in range(w.n_faces(sid))
                 for t, tf in open_ if (sid, fi, t, tf) not in tried]
        self.rng.shuffle(cands)
        self.queue[me] = cands[: self.max_candidates]
        self.best[me] = None

    def act(self, w: World, me: int):
        held = set(w.held(me))
        if not held:
            return None
        b = self.best.get(me)
        if b is not None and b[0] >= self.accept:
            s, (sid, fi, t, tf) = b
            self.best[me] = None
            if sid in held and (t, tf) in set(w.open_faces()):
                return ("snap", sid, fi, t, tf)
        q = self.queue.get(me)
        if not q:
            b = self.best.get(me)
            if b is not None:
                s, (sid, fi, t, tf) = b
                self.best[me] = None
                if s >= self.threshold and sid in held and (t, tf) in set(w.open_faces()):
                    return ("snap", sid, fi, t, tf)
            self._refill(w, me)
            q = self.queue[me]
            if not q:
                return None
        while q:
            cand = q.pop()
            sid, fi, t, tf = cand
            self.tried[me].add(cand)
            if sid in held and w.is_placed(t):
                self.last_fit[me] = cand
                return ("fit", sid, fi, t, tf)
        return None


def run(world: World, agents, max_ticks: int, logger=None, score_every: int = 0, scorer=None,
        stop_when_idle: int = 5):
    """Drive the world. `agents` is one policy object for all agents or a dict id -> policy.
    Stops at max_ticks, or after `stop_when_idle` consecutive ticks with no action submitted
    by anyone and nobody busy."""
    from .scoring import score_state
    idle_streak = 0
    policy = (lambda a: agents[a]) if isinstance(agents, dict) else (lambda a: agents)
    while world.tick < max_ticks:
        submitted = 0
        for a in world.agents:   # optional per-tick hook (read inbox, send messages), busy or not
            hook = getattr(policy(a), "before_tick", None)
            if hook:
                hook(world, a)
        sent = len(world._pending_msgs)
        for a in world.agents:
            if world.is_idle(a):
                act = policy(a).act(world, a)
                if act is not None:
                    world.submit(a, act)
                    submitted += 1
        res = world.step()
        for a, r in res.items():
            obs = getattr(policy(a), "observe", None)
            if obs:
                obs(a, r)
        snap = None
        if score_every and world.tick % score_every == 0:
            snap = score_state(world.pz, world.poses(), scorer)
        if logger:
            logger.after_step(snap)
        busy = any(not world.is_idle(a) for a in world.agents)
        idle_streak = 0 if (submitted or busy or sent) else idle_streak + 1
        if idle_streak >= stop_when_idle:
            break
    final = score_state(world.pz, world.poses(), scorer)
    if logger:
        logger.final(final)
    return final


class ShareAgent(GreedyAgent):
    """Greedy, plus the physical-sharing actions (no messages; the comms layer isn't built):
    - accepts incoming compare requests when idle;
    - after a full scan finds nothing above `threshold` for a held shard, gives that shard to a
      random graph neighbour (shards wander through the network until someone can place them);
    - occasionally asks a neighbour to jointly compare one of its shards with one of theirs.
    Mainly a load test for give / joint compare; not a research agent."""

    def __init__(self, *a, p_request: float = 0.05, **kw):
        super().__init__(*a, **kw)
        self.p_request = p_request
        self.failed: dict[int, dict[int, int]] = {}   # agent -> shard -> scans without a match
        self.known_pairs: list[tuple] = []             # (agent, my shard, my face, other, face, score)

    def act(self, w: World, me: int):
        for m in w.read_inbox(me):
            if m["type"] == "compare_request" and w.holds(me, m["your_shard"]):
                return ("accept_compare", m["rid"])
            if m["type"] == "compare_result":
                self.known_pairs.append((me, m["my_shard"], m["my_face"], m["their_shard"], m["their_face"], m["score"]))
        held = w.held(me)
        nb = w.neighbours(me)
        if held and nb and self.rng.random() < self.p_request:
            to = int(self.rng.choice(nb))
            theirs = w.held(to)
            if theirs:
                s = int(self.rng.choice(held))
                t = int(self.rng.choice(theirs))
                return ("request_compare", s, int(self.rng.integers(w.n_faces(s))), to, t,
                        int(self.rng.integers(w.n_faces(t))))
        # give away a shard that failed two full scans
        fails = self.failed.setdefault(me, {})
        for sid in held:
            if fails.get(sid, 0) >= 2 and nb:
                fails.pop(sid)
                return ("give", sid, int(self.rng.choice(nb)))
        q = self.queue.get(me)
        if q is not None and not q and self.best.get(me) is None:
            for sid in held:  # a whole scan ended without a usable candidate
                fails[sid] = fails.get(sid, 0) + 1
            self.tried[me] = {c for c in self.tried.get(me, set()) if c[0] not in held}
        return super().act(w, me)
