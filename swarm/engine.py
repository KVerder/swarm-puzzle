"""[B] World engine: shared physical state, ticks, and the actions agents can take.

Rules (decided 2026-12-09, see BUILD_PLAN.md):
- Shards are split equally among agents at t=0; anchors (3) are pre-placed at their true
  pose and owned by nobody.
- An agent acts only on shards it holds. Any agent may remove any placed shard (it goes into
  the remover's hand; decided 2026-12-10). Anchors can never be removed.
- check: inspect a seam between two placed shards (or two joined on a bench), with much less
  noise than fit (check_noise).
- join / split: shards held by one agent can be attached to each other on its bench (same
  geometry as snap, rejected on collision); a group is snapped, given and carried as one.
- Agents see which shards their neighbours hold (neighbour_holdings).
- fit = physically holding two edges together: one comparison at a time per agent, costs
  ticks. Scope: shard A held by the caller x shard B held by the caller or placed.
- Joint compare with a graph neighbour: request_compare -> neighbour accept_compare; the
  compare starts when the requester is free (the acceptor waits), both are busy for the
  cost, and each receives a score with its own noise. The neighbour's shard is either held
  by the neighbour, or placed on the vase ("second opinion": the neighbour helps hold the
  requester's shard against a placed one; added 2026-12-10 for evidence pooling, because
  otherwise only the holder can ever measure a held x placed pair).
- give(shard, neighbour): only along graph edges; ownership moves with the shard.
- snap: engine solves the exact pose from geometry; rejected on collision.
- Synchronous ticks. Each tick, every idle agent may submit one action. Actions resolve in a
  per-tick seeded random order. An action costing c ticks keeps the agent busy for c ticks.

Noise: each agent sees fit scores with its own deterministic noise
(score + N(0, sigma) keyed on (seed, agent, the two faces)), so re-querying the same pair
returns the same value and agents genuinely hold different beliefs.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from typing import Any

import manifold3d as m3
import networkx as nx
import numpy as np
from scipy.spatial import cKDTree

from . import geometry as G
from .asset import CLAY_RGB, Puzzle
from .fit import Match, match_faces, quick_reject, score_from_match


@dataclass
class EngineConfig:
    seed: int = 0
    noise_sigma: float = 0.0          # per-agent fit-score noise (std, score units)
    use_texture: bool = True          # texture term in fit score (ambiguity knob)
    size_noise: float = 0.15          # per-agent log-normal error on perceived face area/perimeter
    check_noise: float = 0.02         # noise of checking a seam between two placed (or joined)
                                      # pieces: much smaller than fit noise (user, 2026-12-10)
    cost_check: int = 2
    cost_join: int = 3
    cost_split: int = 1
    cost_fit: int = 2
    cost_joint_fit: int = 2
    cost_snap: int = 3
    cost_remove: int = 2
    cost_give: int = 1
    request_ttl: int = 5              # ticks a compare request stays open
    collision_frac: float = 0.01      # overlap volume / smaller volume that counts as collision
    mate_dist: float = 5e-4           # m, face centroids this close + opposed normals = mated
    max_ticks: int = 10_000
    # ---- communication layer [C]; values are placeholders until decided (TASKS.md)
    token_budget: int | None = None     # shared by all agents; None = unlimited
    msg_cap_tokens: int = 150           # max tokens per message
    max_msgs_per_tick: int = 1          # per agent
    broadcast_charges_per_recipient: bool = False  # False: a broadcast costs its tokens once
    tokenizer: str = "approx4"          # see count_tokens(); swap for the model's tokenizer


class ActionError(Exception):
    pass


def count_tokens(text: str, tokenizer: str = "approx4") -> int:
    """Token count of a message. "approx4" = ceil(UTF-8 bytes / 4), a placeholder
    [INFERENCE: roughly right for English with BPE tokenizers]; "words" = whitespace words.
    Replace with the chosen model's tokenizer before real runs."""
    if tokenizer == "approx4":
        return max(1, -(-len(text.encode("utf-8")) // 4)) if text else 0
    if tokenizer == "words":
        return len(text.split())
    raise ValueError(f"unknown tokenizer {tokenizer!r}")


@dataclass
class ShardState:
    owner: int | None                 # agent id, None for anchors
    placed: bool
    pose: np.ndarray | None           # world_from_local when placed
    anchor: bool = False


@dataclass
class AgentState:
    busy_until: int = 0               # agent may act at ticks >= busy_until
    inbox: list[dict] = field(default_factory=list)


@dataclass
class CompareRequest:
    rid: int
    frm: int
    to: int
    frm_shard: int
    frm_face: int
    to_shard: int
    to_face: int
    expires: int
    to_placed: bool = False           # second opinion against a placed shard
    kind: str = "theirs"              # "theirs" (acceptor's held shard) | "placed" | "own"
                                      # ("own": both shards held by the requester)


def _noise(seed: int, agent: int, a: tuple[int, int], b: tuple[int, int]) -> float:
    key = sorted([a, b])
    h = hashlib.sha256(f"{seed}|{agent}|{key}".encode()).digest()
    u1 = (int.from_bytes(h[:8], "little") + 0.5) / 2**64
    u2 = (int.from_bytes(h[8:16], "little") + 0.5) / 2**64
    return float(np.sqrt(-2 * np.log(u1)) * np.cos(2 * np.pi * u2))  # Box-Muller N(0,1)


def _noise_key(seed: int, agent: int, *parts) -> float:
    """Deterministic N(0,1) keyed on (seed, agent, parts); used for perceived face sizes."""
    h = hashlib.sha256(f"{seed}|{agent}|{parts}".encode()).digest()
    u1 = (int.from_bytes(h[:8], "little") + 0.5) / 2**64
    u2 = (int.from_bytes(h[8:16], "little") + 0.5) / 2**64
    return float(np.sqrt(-2 * np.log(u1)) * np.cos(2 * np.pi * u2))


def _sig2(x: float) -> float:
    """Round to 2 significant figures."""
    return float(f"{x:.2g}") if x > 0 else 0.0


def perceived_dimensions(seed, viewer, sid, face, area_cm2, perimeter_cm, noise):
    """Round each visible dimension after applying the viewer's stable perception error."""
    area = area_cm2 * np.exp(noise * _noise_key(seed, viewer, "area", sid, face))
    perimeter = perimeter_cm * np.exp(noise * _noise_key(seed, viewer, "perim", sid, face))
    return _sig2(area), _sig2(perimeter)


def touching_faces(keys, centres, normals, tolerance):
    """Index opposed faces of already placed pieces whose centres are within tolerance."""
    contacts = {}
    if keys:
        tree = cKDTree(centres)
        for i, j in sorted(tree.query_pairs(tolerance)):
            a, b = keys[i], keys[j]
            if a[0] != b[0] and np.dot(normals[i], normals[j]) < -0.99:
                contacts.setdefault(a, []).append(b)
                contacts.setdefault(b, []).append(a)
    return contacts


class World:
    def __init__(self, puzzle: Puzzle, graph: nx.Graph, cfg: EngineConfig | None = None,
                 ownership: dict[int, int] | None = None, fit_cache=None):
        self.pz = puzzle
        self.fit_cache = fit_cache  # optional persistent FitCache shared across runs
        self.cfg = cfg or EngineConfig()
        self.graph = graph
        self.agents = sorted(graph.nodes)
        if self.agents != list(range(len(self.agents))):
            raise ValueError("graph nodes must be 0..n-1")
        self.n_agents = len(self.agents)
        self.tick = 0
        self.astate = {a: AgentState() for a in self.agents}
        self.shards: dict[int, ShardState] = {}
        anchors = set(puzzle.anchors)
        rng = np.random.default_rng(self.cfg.seed)
        free = [s.id for s in puzzle.shards if s.id not in anchors]
        if ownership is None:
            order = rng.permutation(free)
            ownership = {int(sid): int(k % self.n_agents) for k, sid in enumerate(order)}
        missing = [sid for sid in free if sid not in ownership]
        bad = {sid: a for sid, a in ownership.items() if sid not in anchors and
               (type(a) is not int or not 0 <= a < self.n_agents)}
        if missing or bad:
            raise ValueError(f"ownership must map every non-anchor shard to an agent 0..n-1 "
                             f"(missing {missing[:5]}, bad {list(bad.items())[:5]})")
        for s in puzzle.shards:
            if s.id in anchors:
                self.shards[s.id] = ShardState(None, True, s.true_pose.copy(), anchor=True)
            else:
                self.shards[s.id] = ShardState(ownership[s.id], False, None)
        self.initial_ownership = dict(ownership)
        self._match_cache: dict[tuple, Match] = {}
        self._manifold: dict[int, m3.Manifold] = {}
        self._requests: dict[int, CompareRequest] = {}
        self._next_rid = 0
        self._closed_requests = {}
        self._attachments = set()
        self._pending: dict[int, tuple] = {}
        self._pending_msgs: dict[int, list[tuple]] = {}
        self.tokens_used = 0
        self.tokens_by_agent = {a: 0 for a in self.agents}
        self.msgs_by_edge: dict[tuple[int, int], int] = {}
        self.history: list[dict] = []  # every resolved action (for logs / replay)
        # incremental indices (kept in sync by give/snap/remove; checked by tests)
        self._placed: set[int] = {sid for sid, st in self.shards.items() if st.placed}
        self._held: dict[int, set[int]] = {a: set() for a in self.agents}
        for sid, st in self.shards.items():
            if not st.placed and st.owner is not None:
                self._held[st.owner].add(sid)
        self._radius = np.array([np.linalg.norm(s.mesh.vertices, axis=1).max() for s in puzzle.shards])
        self._fidx = None  # face index cache, invalidated on place/remove
        # Optional timer (e.g. swarm.physics): on_action(world, agent, action, result) returns
        # {agent: busy_until_tick} to replace the fixed tick costs, or None to keep them.
        self.timer = None
        # bench groups (joined, not yet placed): gid -> {"root": sid, "rel": {sid: pose in root frame}}
        self.groups: dict[int, dict] = {}
        self.group_of: dict[int, int] = {}
        self._next_gid = 0
        self.place_pose: dict[int, np.ndarray] = {}   # pose each shard was last placed at (logging only)

    # ------------------------------------------------------------ observations (free)

    def held(self, agent: int) -> list[int]:
        return sorted(self._held[agent])

    def placed(self) -> list[int]:
        return sorted(self._placed)

    def is_placed(self, sid: int) -> bool:
        return sid in self._placed

    def holds(self, agent: int, sid: int) -> bool:
        return sid in self._held[agent]

    def owned_placed(self, agent: int) -> list[int]:
        return sorted(sid for sid, s in self.shards.items() if s.owner == agent and s.placed)

    def is_idle(self, agent: int) -> bool:
        return self.tick >= self.astate[agent].busy_until

    def neighbours(self, agent: int) -> list[int]:
        return sorted(self.graph.neighbors(agent))

    def neighbour_holdings(self, agent: int) -> dict[int, list[int]]:
        """Which shards each neighbour holds (visible to agents; decided 2026-12-10)."""
        return {b: self.held(b) for b in self.neighbours(agent)}

    def _request_live(self, q):
        if q.expires <= self.tick or not self.holds(q.frm, q.frm_shard):
            return False
        if q.kind == "placed":
            return self.shards[q.to_shard].placed
        return self.holds(q.frm if q.kind == "own" else q.to, q.to_shard)

    def open_requests(self, agent: int) -> list[dict]:
        """Compare requests addressed to this agent that can still be accepted."""
        return [{"request_id": q.rid, "from": q.frm, "their_shard": q.frm_shard, "their_face": q.frm_face,
                 "your_shard": q.to_shard, "your_face": q.to_face, "kind": q.kind, "expires_tick": q.expires}
                for q in sorted(self._requests.values(), key=lambda q: q.rid) if q.to == agent and self._request_live(q)]

    def group_members(self, sid: int) -> list[int]:
        """Shards joined with sid on someone's bench (sid itself if not joined)."""
        g = self.group_of.get(sid)
        return sorted(self.groups[g]["rel"]) if g is not None else [sid]

    def n_faces(self, sid: int) -> int:
        return len(self.pz.shards[sid].faces)

    def perceived_face_size(self, viewer: int, sid: int, fi: int) -> tuple[float, float]:
        """(area cm^2, perimeter cm) of a face as this agent sees it: true value times a
        per-(agent, face) log-normal error, 2 significant figures. Exact sizes would give the
        solution away: partner faces of a planar break are the same polygon (WORKLOG 2026-12-10)."""
        f = self.pz.shards[sid].faces[fi]
        perimeter = float(np.linalg.norm(f.seg1 - f.seg0, axis=1).sum()) * 100
        return perceived_dimensions(self.cfg.seed, viewer, sid, fi, f.area * 1e4,
                                    perimeter, self.cfg.size_noise)

    def describe_shard(self, sid: int, viewer: int) -> dict:
        """Observable properties only (no pose, no truth), as seen by agent `viewer`."""
        if viewer not in self.astate:
            raise ValueError(f"unknown agent {viewer!r}")
        s = self.pz.shards[sid]
        area = s.mesh.area_faces
        clay = (s.face_colours == np.array(CLAY_RGB, np.uint8)).all(1)
        w = area * ~clay
        glazed_rgb = (s.face_colours * w[:, None]).sum(0) / max(w.sum(), 1e-30)
        st = self.shards[sid]
        return dict(
            id=sid, volume_cm3=round(s.volume * 1e6, 2), n_faces=len(s.faces),
            faces=[dict(face=i, **dict(zip(("area_cm2", "perimeter_cm"), self.perceived_face_size(viewer, sid, i))))
                   for i in range(len(s.faces))],
            glazed_area_cm2=round(float(w.sum()) * 1e4, 2),
            mean_glaze_rgb=[int(round(x)) for x in glazed_rgb],
            owner=st.owner, placed=st.placed, anchor=st.anchor,
        )

    def _face_index(self):
        """KD-tree over world centroids of all faces of placed shards (rebuilt when dirty)."""
        if self._fidx is None:
            keys, cents, nrms = [], [], []
            for sid in self.placed():
                pose = self.shards[sid].pose
                for fi, f in enumerate(self.pz.shards[sid].faces):
                    keys.append((sid, fi))
                    cents.append(G.apply(pose, f.centroid[None])[0])
                    nrms.append(G.apply_dir(pose, f.normal[None])[0])
            self._fidx = touching_faces(keys, cents, nrms, self.cfg.mate_dist)
        return self._fidx

    def mated_faces(self, sid: int) -> dict[int, tuple[int, int]]:
        """Geometric contacts between this shard and other pieces already on the vase."""
        if not self.shards[sid].placed:
            return {}
        index = self._face_index()
        return {fi: index[sid, fi][-1] for fi in range(self.n_faces(sid)) if (sid, fi) in index}

    def open_faces(self) -> list[tuple[int, int]]:
        """(placed shard, face) pairs with nothing snapped against them."""
        out = []
        for sid in self.placed():
            m = self.mated_faces(sid)
            out += [(sid, fi) for fi in range(self.n_faces(sid)) if fi not in m]
        return out

    # ------------------------------------------------------------ geometry services

    def match(self, a: int, fa: int, b: int, fb: int) -> Match:
        """Pose of shard b in a's frame when face fb is put against face fa (cached)."""
        key = (a, fa, b, fb)
        if key not in self._match_cache:
            m = self.fit_cache.get(key) if self.fit_cache is not None else None
            if m is None:
                m = match_faces(self.pz.shards[a].faces[fa], self.pz.shards[b].faces[fb])
                if self.fit_cache is not None:
                    self.fit_cache.put(key, m)
            self._match_cache[key] = m
        return self._match_cache[key]

    def true_score(self, a: int, fa: int, b: int, fb: int) -> float:
        """Noise-free score; canonical face order so fit(A,B) == fit(B,A) exactly."""
        if (b, fb) < (a, fa):
            a, fa, b, fb = b, fb, a, fa
        if quick_reject(self.pz.shards[a].faces[fa], self.pz.shards[b].faces[fb]):
            return 0.0
        return score_from_match(self.match(a, fa, b, fb), self.cfg.use_texture)

    def noisy_score(self, agent: int, a: int, fa: int, b: int, fb: int) -> float:
        s = self.true_score(a, fa, b, fb)
        if self.cfg.noise_sigma > 0:
            s += self.cfg.noise_sigma * _noise(self.cfg.seed, agent, (a, fa), (b, fb))
        return float(np.clip(s, 0.0, 1.0))

    def check_score(self, agent: int, a: int, fa: int, b: int, fb: int) -> float:
        """Reading of a seam between two attached pieces (placed, or joined on a bench): the
        same fit score, with the much smaller check noise (its own noise key, so it is new
        information even for an agent that already fitted the pair)."""
        s = self.true_score(a, fa, b, fb)
        if self.cfg.check_noise > 0:
            s += self.cfg.check_noise * _noise_key(self.cfg.seed, agent, "check", tuple(sorted([(a, fa), (b, fb)])))
        return float(np.clip(s, 0.0, 1.0))

    def _overlap(self, a: int, pa: np.ndarray, b: int, pb: np.ndarray) -> bool:
        if np.linalg.norm(pa[:3, 3] - pb[:3, 3]) > self._radius[a] + self._radius[b]:
            return False
        inter = self._world_manifold(a, pa) ^ self._world_manifold(b, pb)
        return (not inter.is_empty()) and inter.volume() > self.cfg.collision_frac * min(
            self.pz.shards[a].volume, self.pz.shards[b].volume)

    def _rel(self, sid: int) -> np.ndarray:
        g = self.group_of.get(sid)
        return self.groups[g]["rel"][sid] if g is not None else np.eye(4)

    def _manifold_of(self, sid: int) -> m3.Manifold:
        if sid not in self._manifold:
            mesh = self.pz.shards[sid].mesh
            self._manifold[sid] = m3.Manifold(m3.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                                      tri_verts=np.asarray(mesh.faces, np.uint32)))
        return self._manifold[sid]

    def _world_manifold(self, sid: int, pose: np.ndarray) -> m3.Manifold:
        return self._manifold_of(sid).transform(pose[:3, :].tolist())

    def collides(self, sid: int, pose: np.ndarray) -> list[int]:
        """Placed shards that overlap shard sid at pose by more than the tolerance.
        Broad phase: bounding spheres (vectorised); narrow phase: manifold intersection."""
        others = np.array([o for o in self._placed if o != sid], dtype=int)
        if len(others) == 0:
            return []
        centres = np.array([self.shards[o].pose[:3, 3] for o in others])
        near = np.linalg.norm(centres - pose[:3, 3], axis=1) <= self._radius[sid] + self._radius[others]
        me = None
        hits = []
        vol = self.pz.shards[sid].volume
        for oid in sorted(others[near].tolist()):
            if me is None:
                me = self._world_manifold(sid, pose)
            inter = me ^ self._world_manifold(oid, self.shards[oid].pose)
            if inter.is_empty():
                continue
            if inter.volume() > self.cfg.collision_frac * min(vol, self.pz.shards[oid].volume):
                hits.append(oid)
        return hits

    # ------------------------------------------------------------ actions

    def submit(self, agent: int, action: tuple) -> None:
        """Queue one action for this tick (a later submission replaces an earlier one).
        The action is validated at resolution time; the agent id is validated here."""
        if agent not in self.astate:
            raise ValueError(f"unknown agent {agent!r}")
        self._pending[agent] = action

    def submit_message(self, agent: int, to: int | str, text: str) -> None:
        """Queue a message for this tick: `to` is a neighbour id or "all" (every neighbour).
        Validated at resolution; delivered into the recipients' inboxes, readable next tick.
        Messages don't occupy the agent: it can also submit one physical action."""
        if agent not in self.astate:
            raise ValueError(f"unknown agent {agent!r}")
        self._pending_msgs.setdefault(agent, []).append((to, text))

    def _send(self, agent: int, to, text) -> dict:
        if not isinstance(text, str):
            raise ActionError("message text must be a string")
        nb = self.neighbours(agent)
        if to == "all":
            recips = nb
        elif isinstance(to, (int, np.integer)) and not isinstance(to, (bool, np.bool_)) and int(to) in nb:
            recips = [int(to)]
        else:
            raise ActionError(f"agent {to!r} is not a neighbour of {agent}")
        if not recips:
            raise ActionError("no neighbours to send to")
        n_tok = count_tokens(text, self.cfg.tokenizer)
        if n_tok > self.cfg.msg_cap_tokens:
            raise ActionError(f"message is {n_tok} tokens, cap is {self.cfg.msg_cap_tokens}")
        cost = n_tok * (len(recips) if self.cfg.broadcast_charges_per_recipient else 1)
        if self.cfg.token_budget is not None and self.tokens_used + cost > self.cfg.token_budget:
            raise ActionError(f"shared token budget exhausted ({self.tokens_used}/{self.cfg.token_budget})")
        self.tokens_used += cost
        self.tokens_by_agent[agent] += cost
        for r in recips:
            self.astate[r].inbox.append({"type": "message", "from": agent, "text": text, "tick": self.tick})
            e = (agent, r)
            self.msgs_by_edge[e] = self.msgs_by_edge.get(e, 0) + 1
        return {"tokens": n_tok, "cost": cost, "recipients": recips}

    def budget_left(self) -> int | None:
        return None if self.cfg.token_budget is None else self.cfg.token_budget - self.tokens_used

    def step(self) -> dict[int, dict]:
        """Resolve submitted messages, then actions, each in a seeded random order, then
        advance one tick. Returns action results (message results are in `history`)."""
        results: dict[int, dict] = {}
        rng = np.random.default_rng([self.cfg.seed, self.tick])
        m_order = sorted(self._pending_msgs)
        for agent in [m_order[i] for i in rng.permutation(len(m_order))]:
            for k, (to, text) in enumerate(self._pending_msgs[agent]):
                try:
                    if k >= self.cfg.max_msgs_per_tick:
                        raise ActionError(f"at most {self.cfg.max_msgs_per_tick} message(s) per tick")
                    res = self._send(agent, to, text)
                    res["ok"] = True
                except ActionError as e:
                    res = {"ok": False, "error": str(e)}
                self.history.append({"tick": self.tick, "agent": agent, "message": {"to": to, "text": text},
                                     "result": _jsonable(res)})
        self._pending_msgs.clear()
        order = sorted(self._pending)
        order = [order[i] for i in rng.permutation(len(order))]
        for agent in order:
            action = self._pending[agent]
            try:
                if not self.is_idle(agent):
                    raise ActionError(f"agent {agent} busy until tick {self.astate[agent].busy_until}")
                res = self._do(agent, action)
                res["ok"] = True
            except ActionError as e:
                res = {"ok": False, "error": str(e)}
            results[agent] = res
            rec = {"tick": self.tick, "agent": agent, "action": list(action), "result": _jsonable(res)}
            if res["ok"] and self.timer is not None:
                busy = self.timer.on_action(self, agent, tuple(action), res)
                if busy:
                    for a, until in busy.items():
                        self.astate[int(a)].busy_until = int(until)
                    rec["busy"] = {str(a): int(u) for a, u in busy.items()}
                    if action[0] == "accept_compare":   # requester learns its reading after the check
                        req = res["with"]
                        for m in self.astate[req].inbox:
                            if m["type"] == "compare_result" and m["rid"] == action[1]:
                                m["deliver_at"] = self.astate[req].busy_until
            self.history.append(rec)
        self._pending.clear()
        self.tick += 1
        # Expire before building the next snapshot. Stale ownership also closes the request.
        self._closed_requests = {k:v for k,v in self._closed_requests.items() if v[0] >= self.tick}
        for rid in [r for r, q in self._requests.items() if not self._request_live(q)]:
            q = self._requests.pop(rid)
            if self.tick < q.expires:
                reason = (f"shard {q.to_shard} is no longer placed"
                          if q.kind == "placed" and not self.shards[q.to_shard].placed
                          else "comparison inventory changed")
                self._closed_requests[q.to, rid] = (q.expires, reason)
            self.astate[q.frm].inbox.append({"type": "compare_expired", "rid": rid, "tick": self.tick,
                                            "reason": "expired" if q.expires <= self.tick else "stale"})
        return results

    def record_cognition(self, agent: int, phase: str = "round", **usage) -> None:
        """Log one model call of an agent (thinking time and token spend; see swarm/llm.py).
        Accounting only: it never changes the game state, and replay ignores it."""
        if agent not in self.astate:
            raise ValueError(f"unknown agent {agent!r}")
        self.history.append({"tick": self.tick, "agent": agent, "cognition": {"phase": phase, **usage}})

    def extend_busy(self, agent: int, until: int, reason: str = "") -> None:
        """Keep an agent busy longer (e.g. a physically blocked motion). Logged and replayed."""
        if until > self.astate[agent].busy_until:
            self.astate[agent].busy_until = int(until)
            self.history.append({"tick": self.tick, "agent": agent, "busy_extend": int(until), "reason": reason})

    def _busy(self, agent: int, cost: int) -> None:
        self.astate[agent].busy_until = self.tick + cost

    def _require_held(self, agent: int, sid: int) -> None:
        st = self.shards.get(sid)
        if st is None:
            raise ActionError(f"no shard {sid}")
        if sid not in self._held[agent]:
            raise ActionError(f"shard {sid} is not held by agent {agent}")

    def _require_face(self, sid: int, f: int) -> None:
        if not (0 <= f < self.n_faces(sid)):
            raise ActionError(f"shard {sid} has no face {f}")

    def _do(self, agent: int, action: tuple) -> dict:
        if not isinstance(action, (tuple, list)) or not action or not isinstance(action[0], str):
            raise ActionError(f"malformed action {action!r}: expected (name, int, ...)")
        kind, *raw = action
        # every action argument is an integer id; reject bools/floats/strings (an LLM tool call
        # sending 1.0 or "1" must not silently become a valid id, or float ids leak into state)
        args = []
        for x in raw:
            if isinstance(x, (bool, np.bool_)) or not isinstance(x, (int, np.integer)):
                raise ActionError(f"bad arguments for {kind}: {x!r} is not an integer")
            args.append(int(x))
        handler = getattr(self, f"_act_{kind}", None)
        if handler is None:
            raise ActionError(f"unknown action {kind!r}")
        try:
            return handler(agent, *args)
        except TypeError as e:
            raise ActionError(f"bad arguments for {kind}: {e}") from None

    def _act_wait(self, agent: int) -> dict:
        self._busy(agent, 1)
        return {}

    def _act_fit(self, agent: int, a: int, fa: int, b: int, fb: int) -> dict:
        self._require_held(agent, a)
        self._require_face(a, fa)
        if a == b:
            raise ActionError("cannot compare a shard with itself")
        stb = self.shards.get(b)
        if stb is None:
            raise ActionError(f"no shard {b}")
        if not (stb.placed or (stb.owner == agent)):
            raise ActionError(f"shard {b} is neither held by agent {agent} nor placed")
        self._require_face(b, fb)
        self._busy(agent, self.cfg.cost_fit)
        return {"score": round(self.noisy_score(agent, a, fa, b, fb), 4)}

    def _act_request_compare(self, agent: int, my_shard: int, my_face: int, to: int,
                             their_shard: int, their_face: int) -> dict:
        self._require_held(agent, my_shard)
        self._require_face(my_shard, my_face)
        if to not in self.astate or not self.graph.has_edge(agent, to):
            raise ActionError(f"agent {to} is not a neighbour of {agent}")
        if their_shard not in self.shards:
            raise ActionError(f"no shard {their_shard}")
        self._require_face(their_shard, their_face)
        to_placed = self.shards[their_shard].placed
        if their_shard == my_shard:
            raise ActionError("cannot compare a shard with itself")
        kind = "placed" if to_placed else ("own" if self.holds(agent, their_shard) else "theirs")
        if kind == "theirs":
            self._require_held(to, their_shard)
        rid = self._next_rid
        self._next_rid += 1
        q = CompareRequest(rid, agent, to, my_shard, my_face, their_shard, their_face,
                           self.tick + self.cfg.request_ttl, to_placed, kind)
        self._requests[rid] = q
        self.astate[to].inbox.append({"type": "compare_request", "rid": rid, "from": agent,
                                      "their_shard": my_shard, "their_face": my_face,
                                      "your_shard": their_shard, "your_face": their_face,
                                      "placed": to_placed, "kind": kind, "expires": q.expires, "tick": self.tick})
        self._busy(agent, 1)
        return {"rid": rid}

    def _act_accept_compare(self, agent: int, rid: int) -> dict:
        q = self._requests.get(rid)
        if (agent, rid) in self._closed_requests:
            raise ActionError(self._closed_requests[agent, rid][1])
        if q is None or q.to != agent:
            raise ActionError(f"no open compare request {rid} for agent {agent}")
        if not self.graph.has_edge(q.frm, q.to):
            raise ActionError("agents are not neighbours")
        if not self._request_live(q):
            raise ActionError("expired request or ownership changed")
        self._requests.pop(rid)
        # The compare starts when the requester finishes its current action (the acceptor
        # waits for it); both are then busy for the cost. Requiring both to be idle in the same
        # tick made ~76 % of accepts fail in a 10-agent load test (WORKLOG).
        start = max(self.tick, self.astate[q.frm].busy_until)
        end = start + self.cfg.cost_joint_fit
        self.astate[agent].busy_until = end
        self.astate[q.frm].busy_until = end
        s_me = self.noisy_score(agent, q.to_shard, q.to_face, q.frm_shard, q.frm_face)
        s_them = self.noisy_score(q.frm, q.frm_shard, q.frm_face, q.to_shard, q.to_face)
        self.astate[q.frm].inbox.append({"type": "compare_result", "rid": rid, "with": agent,
                                         "my_shard": q.frm_shard, "my_face": q.frm_face,
                                         "their_shard": q.to_shard, "their_face": q.to_face,
                                         "score": round(s_them, 4), "tick": self.tick})
        return {"score": round(s_me, 4), "with": q.frm, "shard": q.to_shard, "face": q.to_face,
                "their_shard": q.frm_shard, "their_face": q.frm_face}

    def _act_decline_compare(self, agent: int, rid: int) -> dict:
        q = self._requests.get(rid)
        if q is None or q.to != agent:
            raise ActionError(f"no open compare request {rid} for agent {agent}")
        self._requests.pop(rid)
        self.astate[q.frm].inbox.append({"type": "compare_declined", "rid": rid, "by": agent, "tick": self.tick})
        return {}

    def _act_check(self, agent: int, a: int, fa: int, b: int, fb: int) -> dict:
        """Inspect a seam between two attached pieces: both placed, or joined on one bench."""
        for x in (a, b):
            if x not in self.shards:
                raise ActionError(f"no shard {x}")
        self._require_face(a, fa)
        self._require_face(b, fb)
        if a == b:
            raise ActionError("cannot check a shard against itself")
        both_placed = self.shards[a].placed and self.shards[b].placed
        same_group = a in self.group_of and self.group_of.get(a) == self.group_of.get(b)
        if not (both_placed or same_group):
            raise ActionError("check needs two placed shards, or two shards joined on one bench")
        if both_placed:
            touching = (b, fb) in self._face_index().get((a, fa), ())
        else:
            self._require_held(agent, a)
            poses = self.groups[self.group_of[a]]["rel"]
            keys = [(a, fa), (b, fb)]
            faces = [self.pz.shards[x].faces[i] for x, i in keys]
            centres = [G.apply(poses[x], f.centroid[None])[0] for x, f in zip((a, b), faces)]
            normals = [G.apply_dir(poses[x], f.normal[None])[0] for x, f in zip((a, b), faces)]
            touching = bool(touching_faces(keys, centres, normals, self.cfg.mate_dist))
        # An imperfect snap can leave a gap. Its deliberately joined faces still
        # have to be inspectable so the player can diagnose a wrong placement.
        if not touching and frozenset(((a,fa),(b,fb))) not in self._attachments:
            raise ActionError("choose two faces on an attached seam")
        self._busy(agent, self.cfg.cost_check)
        return {"score": round(self.check_score(agent, a, fa, b, fb), 4)}

    def _act_join(self, agent: int, a: int, fa: int, b: int, fb: int) -> dict:
        """Attach held shard b (with its bench group) to held shard a (with its group), face fb
        against face fa, on the agent's bench. Rejected (joined False) if the pieces collide."""
        self._require_held(agent, a)
        self._require_held(agent, b)
        self._require_face(a, fa)
        self._require_face(b, fb)
        if a == b or (a in self.group_of and self.group_of.get(a) == self.group_of.get(b)):
            raise ActionError("shards are already in the same group")
        self._busy(agent, self.cfg.cost_join)
        A, B = self.group_members(a), self.group_members(b)
        m = self.match(a, fa, b, fb)                     # pose of b in a's frame
        rel_b_new = self._rel(a) @ m.rel_pose            # b in A's group frame
        new = {x: rel_b_new @ np.linalg.inv(self._rel(b)) @ self._rel(x) for x in B}
        hits = sorted({y for x in B for y in A if self._overlap(x, new[x], y, self._rel(y))})
        if hits:
            return {"joined": False, "collides_with": hits}
        ga = self.group_of.get(a)
        if ga is None:
            ga = self._next_gid
            self._next_gid += 1
            self.groups[ga] = {"root": a, "rel": {a: np.eye(4)}}
            self.group_of[a] = ga
        gb = self.group_of.get(b)
        if gb is not None:
            self.groups.pop(gb)
        for x in B:
            self.groups[ga]["rel"][x] = new[x]
            self.group_of[x] = ga
        self._attachments.add(frozenset(((a,fa),(b,fb))))
        return {"joined": True, "members": sorted(self.groups[ga]["rel"])}

    def _act_split(self, agent: int, sid: int) -> dict:
        """Detach one shard from its bench group."""
        self._require_held(agent, sid)
        g = self.group_of.get(sid)
        if g is None:
            raise ActionError(f"shard {sid} is not joined to anything")
        self._busy(agent, self.cfg.cost_split)
        grp = self.groups[g]
        self._detach(sid)
        self.groups.pop(g)
        for member in grp["rel"]:
            self.group_of.pop(member)
        remaining = set(grp["rel"]) - {sid}
        graph = nx.Graph()
        graph.add_nodes_from(sorted(remaining))
        for pair in self._attachments:
            a, b = (piece for piece, face in pair)
            if a in remaining and b in remaining:
                graph.add_edge(a, b)
        for component in nx.connected_components(graph):
            if len(component) < 2:
                continue
            root = grp["root"] if grp["root"] in component else min(component)
            inv = np.linalg.inv(grp["rel"][root])
            gid = self._next_gid
            self._next_gid += 1
            self.groups[gid] = {"root": root, "rel": {
                x: inv @ grp["rel"][x] for x in sorted(component)}}
            for member in component:
                self.group_of[member] = gid
        return {}

    def _act_give(self, agent: int, sid: int, to: int) -> dict:
        self._require_held(agent, sid)
        if to not in self.astate or not self.graph.has_edge(agent, to):
            raise ActionError(f"agent {to} is not a neighbour of {agent}")
        members = self.group_members(sid)           # a bench group moves as one
        for x in members:
            self.shards[x].owner = to
            self._held[agent].discard(x)
            self._held[to].add(x)
        self.astate[to].inbox.append({"type": "gift", "shard": sid, "members": members, "from": agent,
                                      "tick": self.tick})
        self._busy(agent, self.cfg.cost_give)
        return {"members": members} if len(members) > 1 else {}

    def _act_snap(self, agent: int, sid: int, f: int, target: int, tf: int) -> dict:
        self._require_held(agent, sid)
        self._require_face(sid, f)
        stt = self.shards.get(target)
        if stt is None or not stt.placed:
            raise ActionError(f"target shard {target} is not placed")
        self._require_face(target, tf)
        self._busy(agent, self.cfg.cost_snap)
        m = self.match(target, tf, sid, f)
        pose = stt.pose @ m.rel_pose
        members = self.group_members(sid)
        base = pose @ np.linalg.inv(self._rel(sid))     # pose of the group frame
        poses = {x: base @ self._rel(x) for x in members}
        hits = sorted({h for x in members for h in self.collides(x, poses[x])})
        if hits:
            return {"placed": False, "collides_with": hits}
        for x in members:
            st = self.shards[x]
            st.placed, st.pose = True, poses[x]
            self.place_pose[x] = poses[x]
            self._placed.add(x)
            self._held[agent].discard(x)
        g = self.group_of.get(sid)
        if g is not None:                               # a placed group is just placed shards
            for x in self.groups.pop(g)["rel"]:
                self.group_of.pop(x, None)
        self._fidx = None
        self._attachments.add(frozenset(((sid,f),(target,tf))))
        return {"placed": True, "members": members} if len(members) > 1 else {"placed": True}

    def _detach(self, sid):
        self._attachments = {pair for pair in self._attachments if all(s != sid for s, _ in pair)}

    def _act_remove(self, agent: int, sid: int) -> dict:
        st = self.shards.get(sid)
        if st is None or not st.placed:
            raise ActionError(f"shard {sid} is not placed")
        if st.anchor:
            raise ActionError("anchors cannot be removed")
        # any agent may remove any placed shard (decided 2026-12-10); it goes into the remover's hand
        if st.owner is not None and st.owner != agent:
            self.astate[st.owner].inbox.append({"type": "removed_by", "shard": sid, "by": agent, "tick": self.tick})
        st.owner = agent
        self._detach(sid)
        st.placed, st.pose = False, None
        self._placed.discard(sid)
        self._held[agent].add(sid)
        self._fidx = None
        self._busy(agent, self.cfg.cost_remove)
        return {}

    # ------------------------------------------------------------ inbox / state

    def read_inbox(self, agent: int) -> list[dict]:
        """Messages that have arrived by now (a physical timer can hold a compare result until
        the joint check is over: `deliver_at`)."""
        box = self.astate[agent].inbox
        now = [m for m in box if m.get("deliver_at", 0) <= self.tick]
        self.astate[agent].inbox = [m for m in box if m.get("deliver_at", 0) > self.tick]
        return [m for m in now if m["type"] != "compare_request" or m["rid"] in self._requests]

    def poses(self) -> dict[int, np.ndarray]:
        return {sid: s.pose for sid, s in self.shards.items() if s.placed}

    def state_digest(self) -> str:
        """Hash of the physical state (ownership, placement, poses rounded to 1 um)."""
        h = hashlib.sha256()
        for sid in sorted(self.shards):
            s = self.shards[sid]
            h.update(f"{sid}|{s.owner}|{s.placed}|".encode())
            if s.pose is not None:
                h.update(np.round(s.pose, 6).tobytes())
        for g in sorted(self.groups):
            for x in sorted(self.groups[g]["rel"]):
                h.update(f"g{g}|{x}|".encode())
                h.update(np.round(self.groups[g]["rel"][x], 6).tobytes())
        h.update(f"{self.tick}|{self.tokens_used}".encode())
        return h.hexdigest()

    def behavior_digest(self) -> str:
        """Include non-geometric constraints without changing the historical physical digest."""
        data = [self.state_digest(), sorted(sorted(pair) for pair in self._attachments),
                sorted((i, asdict(q)) for i, q in self._requests.items()),
                sorted(self._closed_requests.items()), self._next_rid, self._next_gid]
        return hashlib.sha256(json.dumps(_jsonable(data), sort_keys=True).encode()).hexdigest()

    def config_dict(self) -> dict:
        return asdict(self.cfg)


def _jsonable(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    return x
