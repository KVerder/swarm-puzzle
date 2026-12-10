"""Rule-based evidence-pooling agent (decided 2026-12-10: gossip agents share evidence).

Why pooling can work at all: fit-score noise is independent per agent, so two agents'
readings of the same pair (held shard x face fx, placed shard y face fy) are independent
estimates of the same true score. The holder of x is the only agent that can measure x alone;
a neighbour can add a reading through a joint "second opinion" compare (engine:
request_compare against a placed shard). Readings travel as plain-text messages along graph
edges, so pooling costs tokens and helper time, and how far evidence spreads depends on the
graph.

Policy (one instance per agent; rule-based baseline for the topology study, not the LLM agent):
- Scan: fit held faces against open faces one comparison at a time (like GreedyAgent).
- Report: own readings >= `report` and every second-opinion reading are broadcast to all
  neighbours; received readings are relayed until they have travelled `hops` edges.
- Pool: pooled estimate of a pair = mean of the distinct agents' readings (an agent's own
  repeated reading of a pair is identical, so it counts once); n = number of readers.
- Snap when the lower confidence bound mean - z * sigma_hat / sqrt(n) >= tau and no other
  known claim on the same open face or the same held face has a higher pooled mean.
- Ask for a second opinion (one neighbour per request) when mean >= ask but the bound is
  below tau, while n < n_max and some neighbour has not been asked about that pair.
- Help: accept every incoming compare request (helping comes before own work).
With no neighbours this reduces to a cautious greedy agent: snap iff reading - z*sigma >= tau.

Message text (readable by an LLM too), items separated by "; ":
    ev <x>.<fx>><y>.<fy> <score> a<source> h<hops travelled>
"""
from __future__ import annotations

import re
import weakref
from dataclasses import dataclass, field

import numpy as np

from .engine import World, count_tokens

_ITEM = re.compile(r"ev (\d+)\.(\d+)>(\d+)\.(\d+) ([0-9.]+) a(\d+) h(\d+)")
_open_cache: "weakref.WeakKeyDictionary[World, tuple[int, set]]" = weakref.WeakKeyDictionary()


def open_faces_now(w: World) -> set:
    """Open faces, computed once per tick (placements only change inside step())."""
    c = _open_cache.get(w)
    if c is None or c[0] != w.tick:
        c = (w.tick, set(w.open_faces()))
        _open_cache[w] = c
    return c[1]


def fmt_item(pair, score, src, hops) -> str:
    x, fx, y, fy = pair
    return f"ev {x}.{fx}>{y}.{fy} {score:.3f} a{src} h{hops}"


def parse_items(text: str):
    for m in _ITEM.finditer(text):
        x, fx, y, fy, s, src, h = m.groups()
        yield (int(x), int(fx), int(y), int(fy)), float(s), int(src), int(h)


@dataclass
class PoolAgent:
    sigma_hat: float = 0.1          # assumed per-reading noise (rule-based agents know sigma)
    z: float = 1.0                  # confidence multiplier
    tau: float = 0.6                # snap if lower bound >= tau
    ask: float = 0.5                # ask for second opinions if pooled mean >= ask
    n_max: int = 4                  # stop asking once this many agents have read the pair
    report: float = 0.5             # broadcast own readings >= report
    hops: int = 1                   # relay received readings until they travelled this far
    max_candidates: int = 400
    order: str = "size"             # "size": try pairs whose perceived face sizes match first; "random"
    batch: int = 0                  # >0: test up to this many best candidates of one shard before
                                    # moving to the next (fewer pick-ups when movement costs time)
    outbox_ttl: int = 50            # drop unsent items older than this (ticks)
    seed: int = 0
    talk: bool = True               # False: no messages and no second opinions (silent control)
    # ---- state
    ev: dict = field(default_factory=dict)        # pair -> {source agent: score}
    ev_tick: dict = field(default_factory=dict)   # pair -> last tick evidence arrived
    queue: list = field(default_factory=list)
    tried: set = field(default_factory=set)
    asked: dict = field(default_factory=dict)     # pair -> neighbours asked
    pending_req: dict = field(default_factory=dict)  # rid -> pair
    requests_in: list = field(default_factory=list)  # compare requests to me
    outbox: list = field(default_factory=list)    # (priority, tick, item text, key)
    seen: set = field(default_factory=set)        # (pair, source) already stored/relayed
    bad: set = field(default_factory=set)         # pairs whose snap collided
    last_fit: tuple | None = None

    def __post_init__(self):
        self.rng = np.random.default_rng(self.seed)
        self.by_x: dict[int, set] = {}            # held shard -> pairs
        self.by_target: dict[tuple, set] = {}     # (y, fy) -> pairs
        self.by_face: dict[tuple, set] = {}       # (x, fx) -> pairs
        self._tick = 0
        self._sizes: dict = {}
        self._queue_key = None
        self._last_req = self._last_snap = None

    # ------------------------------------------------------------ evidence
    def _store(self, pair, score, src, tick):
        if pair not in self.ev:
            x, fx, y, fy = pair
            self.by_x.setdefault(x, set()).add(pair)
            self.by_target.setdefault((y, fy), set()).add(pair)
            self.by_face.setdefault((x, fx), set()).add(pair)
        self.ev.setdefault(pair, {})[src] = score
        self.ev_tick[pair] = tick

    def pooled(self, pair):
        d = self.ev.get(pair)
        if not d:
            return 0.0, 0
        return float(np.mean(list(d.values()))), len(d)

    def lcb(self, pair):
        m, n = self.pooled(pair)
        return m - self.z * self.sigma_hat / np.sqrt(max(n, 1)) if n else -1.0

    def _queue_out(self, prio, tick, pair, score, src, hops):
        if self.talk:
            self.outbox.append((prio, tick, fmt_item(pair, score, src, hops)))

    # ------------------------------------------------------------ per-tick hook
    def before_tick(self, w: World, me: int):
        """Read the inbox every tick (even while busy) and send at most one message."""
        for m in w.read_inbox(me):
            t = m["type"]
            if t == "message":
                for pair, s, src, h in parse_items(m["text"]):
                    if src == me or (pair, src) in self.seen:
                        continue
                    self.seen.add((pair, src))
                    self._store(pair, s, src, w.tick)
                    if h < self.hops:
                        self._queue_out(2, w.tick, pair, s, src, h + 1)
            elif t == "compare_request":
                self.requests_in.append(m)
            elif t in ("compare_expired", "compare_declined", "compare_result"):
                self.pending_req.pop(m["rid"], None)
        if self.talk and self.outbox:
            self._flush(w, me)

    def _flush(self, w: World, me: int):
        self.outbox = [o for o in self.outbox if w.tick - o[1] <= self.outbox_ttl]
        self.outbox.sort(key=lambda o: (o[0], -o[1]))
        cap = w.cfg.msg_cap_tokens
        parts, used = [], 0
        while self.outbox:
            item = self.outbox[0][2]
            text = "; ".join(parts + [item])
            if count_tokens(text, w.cfg.tokenizer) > cap:
                break
            parts.append(item)
            self.outbox.pop(0)
        budget = w.budget_left()
        if parts and w.neighbours(me):
            text = "; ".join(parts)
            if budget is None or count_tokens(text, w.cfg.tokenizer) <= budget:
                w.submit_message(me, "all", text)

    # ------------------------------------------------------------ results
    def observe(self, me: int, r: dict):
        if not r.get("ok"):
            # e.g. a neighbour accepted my compare request this tick, so I was busy: the fit
            # never happened; put the pair back
            if self.last_fit is not None:
                self.tried.discard(self.last_fit)
                self.queue.append(self.last_fit)
            self.last_fit = None
            return
        if "score" in r and "with" in r:            # I helped: my reading of their pair
            pair = (r["their_shard"], r["their_face"], r["shard"], r["face"])
            self.seen.add((pair, me))
            self._store(pair, r["score"], me, self._tick)
            self._queue_out(0, self._tick, pair, r["score"], me, 1)
        elif "score" in r and self.last_fit is not None:
            pair = self.last_fit
            self.seen.add((pair, me))
            self._store(pair, r["score"], me, self._tick)
            if r["score"] >= self.report:
                self._queue_out(1, self._tick, pair, r["score"], me, 1)
        elif "rid" in r and self._last_req is not None:
            self.pending_req[r["rid"]] = self._last_req
        elif r.get("placed") is False and self._last_snap is not None:
            self.bad.add(self._last_snap)
        self.last_fit = None

    # ------------------------------------------------------------ decisions
    def _claims(self, w, held, open_):
        """Live candidate pairs: held shard x, open target face, not known bad."""
        out = []
        for x in held:
            for pair in self.by_x.get(x, ()):
                if (pair[2], pair[3]) in open_ and pair not in self.bad:
                    out.append(pair)
        return out

    def _beaten(self, w, pair, open_):
        """Another live claim (by anyone) on the same target face or the same held face with a
        higher pooled mean."""
        x, fx, y, fy = pair
        m, _ = self.pooled(pair)
        rivals = self.by_target.get((y, fy), set()) | self.by_face.get((x, fx), set())
        for other in rivals:
            if other == pair or other in self.bad:
                continue
            ox, ofx, oy, ofy = other
            if w.is_placed(ox) or (oy, ofy) not in open_:
                continue
            if self.pooled(other)[0] > m:
                return True
        return False

    def _size_dist(self, w: World, me: int, c) -> float:
        out = 0.0
        sz = []
        for k in ((c[0], c[1]), (c[2], c[3])):
            if k not in self._sizes:
                self._sizes[k] = w.perceived_face_size(me, *k)
            sz.append(self._sizes[k])
        for u, v in zip(*sz):
            out += abs(np.log(max(u, 1e-9) / max(v, 1e-9)))
        return out

    def act(self, w: World, me: int):
        self._tick = w.tick
        self._last_req = self._last_snap = None
        # 1. help: accept the oldest live request
        while self.requests_in:
            q = self.requests_in.pop(0)
            if q["expires"] > w.tick:
                return ("accept_compare", q["rid"])
        held = set(w.held(me))
        if not held:
            return None
        open_ = open_faces_now(w)
        claims = self._claims(w, held, open_)
        # 2. snap the best claim whose bound clears tau and that nobody beats
        ready = sorted((c for c in claims if self.lcb(c) >= self.tau), key=lambda c: -self.pooled(c)[0])
        for c in ready:
            if not self._beaten(w, c, open_):
                self._last_snap = c
                return ("snap", *c)
        # 3. ask a neighbour for a second opinion on the most promising uncertain claim
        if self.talk:
            nb = w.neighbours(me)
            outstanding = set(self.pending_req.values())
            for c in sorted(claims, key=lambda c: -self.pooled(c)[0]):
                m, n = self.pooled(c)
                if m < self.ask or self.lcb(c) >= self.tau or n >= self.n_max or c in outstanding:
                    continue
                asked = self.asked.setdefault(c, set())
                free = [b for b in nb if b not in asked and b not in self.ev.get(c, {})]
                if free:
                    b = int(self.rng.choice(free))
                    asked.add(b)
                    self._last_req = c
                    return ("request_compare", c[0], c[1], b, c[2], c[3])
        # 4. scan (queue rebuilt when it runs out or the open faces / held shards change)
        key = (len(open_), hash(frozenset(open_)), hash(frozenset(held)))
        if not self.queue or key != self._queue_key:
            self._queue_key = key
            cands = [(sid, fi, t, tf) for sid in held for fi in range(w.n_faces(sid))
                     for (t, tf) in open_ if (sid, fi, t, tf) not in self.tried]
            self.rng.shuffle(cands)
            if self.order == "size":
                d = [self._size_dist(w, me, c) for c in cands]
                cands = [cands[i] for i in np.argsort(d, kind="stable")]
                if self.batch > 0:      # best shard first, its `batch` best candidates together
                    first, rest, per = [], [], {}
                    for c in cands:
                        per.setdefault(c[0], []).append(c)
                    for sid in per:     # dict keeps the order of each shard's best candidate
                        first += per[sid][: self.batch]
                        rest += per[sid][self.batch:]
                    rank = {c: i for i, c in enumerate(cands)}
                    cands = first + sorted(rest, key=rank.__getitem__)
            self.queue = cands[: self.max_candidates][::-1]     # pop() takes the best first
        while self.queue:
            c = self.queue.pop()
            self.tried.add(c)
            sid, fi, t, tf = c
            if sid in held and (t, tf) in open_:
                self.last_fit = c
                return ("fit", *c)
        return None
