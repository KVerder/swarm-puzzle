"""Refined rule-based agent (rules agreed 2026-12-10; review in docs/RULES_PLAN.md).

Every rule can be switched off (`RuleAgent(rules={...})`), so a topology effect can be traced to
the rule that produces it. Priorities are soft: vase, bench and trade candidates share one
queue ranked by perceived size match; helping is capped.

1. help      Accept a neighbour's compare request, unless helping already took more than
             `help_cap` of recent time while I have a promising candidate of my own.
2. vase      Compare my pieces (and bench groups) with open faces on the vase; snap when the pooled
   + verify  evidence clears mean - z*sigma/sqrt(n) >= tau (unchanged rule). After a snap, check
             the new seams (low-noise check): if the snap seam fails, remove my piece; if another
             seam fails, remove that neighbour piece (any agent may) and warn neighbours.
3. bench     Compare my own pieces with each other; join at the same evidence threshold; check
             the joined seam and split if it fails. Groups are snapped in one movement.
4. trade     Compare my piece with a neighbour's visible piece (joint compare); if the pooled
             evidence clears the threshold, ask for that piece by message. Owners give requested
             pieces unless the piece is in a claim of their own that is ready to snap.
5. offer     Offer my weakest piece (many low readings) to neighbours; neighbours bid with their
             best perceived-size likelihood against their own pieces; I give it to the best bidder.
6. stuck     Nothing to do: wait until a new piece is placed; after `stuck_after` ticks without
             one, ask for help (offer all my pieces); then back to 1.
Messages (plain text, packed up to the cap, one per tick): `ev x.f>y.g s aA hH` readings,
`req S for X.F`, `offer S`, `bid S L`, `stuck S S ...`, `bad S`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from .engine import World, count_tokens
from .pooling import fmt_item, open_faces_now, parse_items

ALL_RULES = ("help", "vase", "verify", "bench", "trade", "offer", "stuck")
_REQ = re.compile(r"req (\d+) for (\d+)\.(\d+)")
_OFFER = re.compile(r"offer (\d+)")
_BID = re.compile(r"bid (\d+) ([0-9.]+)")
_STUCK = re.compile(r"stuck((?: \d+)+)")
_BAD = re.compile(r"bad (\d+)")


def canon(a, fa, b, fb):
    return (a, fa, b, fb) if (a, fa) <= (b, fb) else (b, fb, a, fa)


@dataclass
class RuleAgent:
    sigma_hat: float = 0.2
    z: float = 2.0
    tau: float = 0.6               # evidence threshold (snap and join)
    ask: float = 0.5               # ask for a second opinion above this pooled mean
    n_max: int = 5
    report: float = 0.5            # broadcast own readings >= this
    hops: int = 1
    tau_check: float = 0.5         # a seam check below this fails
    help_cap: float = 0.3          # max share of the last `help_window` ticks spent helping ...
    help_window: int = 600         # ... while I have a promising candidate of my own
    help_cost: int = 60            # ticks a help is assumed to take (physical joint compare ~6 s)
    trade_penalty: float = 0.3     # added to the size distance of trade candidates
    weak_n: int = 6                # a piece is weak after this many readings ...
    weak_max: float = 0.4          # ... all below this
    offer_window: int = 20         # ticks to collect bids
    bid_min: float = 0.55          # bid only with perceived-size likelihood >= this
    stuck_after: int = 30          # ticks of waiting before asking for help
    max_candidates: int = 400
    seed: int = 0
    rules: dict = field(default_factory=lambda: {r: True for r in ALL_RULES})

    def __post_init__(self):
        self.rng = np.random.default_rng(self.seed)
        self.on = {r: bool(self.rules.get(r, False)) for r in ALL_RULES}
        self.ev: dict = {}             # canonical pair -> {reader: score}
        self.bad: set = set()          # canonical pairs that failed (collision or check)
        self.tried: set = set()
        self.queue: list = []
        self._qkey = None
        self._sizes: dict = {}
        self.asked: dict = {}
        self.pending_req: dict = {}
        self.requests_in: list = []
        self.give_req: list = []       # (shard, neighbour)
        self.my_offers: dict = {}      # shard -> {"deadline": tick, "bids": {nb: L}}
        self.offers_in: list = []      # (shard, neighbour)
        self.requested: set = set()    # (their shard) already asked for
        self.verify: list = []         # (a, fa, b, fb, role)
        self.outbox: list = []         # (prio, tick, to, text)
        self.seen: set = set()
        self.helps: list = []          # ticks I accepted a compare
        self.wait_since = None
        self.n_placed_seen = -1
        self.last_stuck = -10 ** 9
        self._last = None
        self._tick = 0

    # ------------------------------------------------------------ evidence
    def store(self, pair, score, reader):
        self.ev.setdefault(canon(*pair), {})[reader] = score

    def pooled(self, pair):
        d = self.ev.get(canon(*pair))
        return (float(np.mean(list(d.values()))), len(d)) if d else (0.0, 0)

    def lcb(self, pair):
        m, n = self.pooled(pair)
        return m - self.z * self.sigma_hat / np.sqrt(n) if n else -1.0

    def _out(self, prio, to, text):
        self.outbox.append((prio, self._tick, to, text))

    # ------------------------------------------------------------ perception helpers
    def _size(self, w, me, sid, fi):
        k = (sid, fi)
        if k not in self._sizes:
            a, p = w.perceived_face_size(me, sid, fi)
            self._sizes[k] = (np.log(max(a, 1e-9)), np.log(max(p, 1e-9)))
        return self._sizes[k]

    def likelihood(self, w, me, sid, others):
        """Best perceived-size match between any face of sid and any face of the shards in
        `others`: exp(-(|d log area| + |d log perimeter|)), in (0, 1]."""
        best = 0.0
        for fi in range(w.n_faces(sid)):
            u = self._size(w, me, sid, fi)
            for o in others:
                if o == sid:
                    continue
                for fo in range(w.n_faces(o)):
                    v = self._size(w, me, o, fo)
                    best = max(best, float(np.exp(-(abs(u[0] - v[0]) + abs(u[1] - v[1])))))
        return best

    # ------------------------------------------------------------ per-tick hook
    def before_tick(self, w: World, me: int):
        self._tick = w.tick
        for m in w.read_inbox(me):
            t = m["type"]
            if t == "message":
                frm, text = m["from"], m["text"]
                for pair, s, src, h in parse_items(text):
                    if src == me or (pair, src) in self.seen:
                        continue
                    self.seen.add((pair, src))
                    self.store(pair, s, src)
                    if h < self.hops:
                        self._out(3, "all", fmt_item(pair, s, src, h + 1))
                for g in _REQ.finditer(text):
                    self.give_req.append((int(g.group(1)), frm))
                for g in _OFFER.finditer(text):
                    self.offers_in.append((int(g.group(1)), frm))
                for g in _STUCK.finditer(text):
                    self.offers_in += [(int(x), frm) for x in g.group(1).split()]
                for g in _BID.finditer(text):
                    sid, L = int(g.group(1)), float(g.group(2))
                    if sid in self.my_offers:
                        self.my_offers[sid]["bids"][frm] = L
            elif t == "compare_request":
                self.requests_in.append(m)
            elif t == "compare_result":
                self.pending_req.pop(m["rid"], None)
                self.store((m["my_shard"], m["my_face"], m["their_shard"], m["their_face"]), m["score"], me)
            elif t in ("compare_expired", "compare_declined"):
                self.pending_req.pop(m["rid"], None)
        # bids on neighbours' offers (rule 5 / 6)
        if self.on["offer"] or self.on["stuck"]:
            mine = w.held(me)
            for sid, frm in self.offers_in:
                if not w.holds(frm, sid) or not mine:
                    continue
                L = self.likelihood(w, me, sid, mine)
                if L >= self.bid_min:
                    self._out(1, frm, f"bid {sid} {L:.2f}")
            self.offers_in = []
        self._flush(w, me)

    def _flush(self, w, me):
        self.outbox = [o for o in self.outbox if w.tick - o[1] <= 50]
        if not self.outbox or not w.neighbours(me):
            return
        self.outbox.sort(key=lambda o: (o[0], -o[1]))
        to = self.outbox[0][2]
        parts, rest = [], []
        for o in self.outbox:
            if o[2] == to and count_tokens("; ".join(parts + [o[3]]), w.cfg.tokenizer) <= w.cfg.msg_cap_tokens:
                parts.append(o[3])
            else:
                rest.append(o)
        self.outbox = rest
        nb = w.neighbours(me)
        if to != "all" and to not in nb:
            return
        text = "; ".join(parts)
        left = w.budget_left()
        if left is None or count_tokens(text, w.cfg.tokenizer) <= left:
            w.submit_message(me, to, text)

    # ------------------------------------------------------------ results
    def observe(self, me: int, r: dict):
        last, self._last = self._last, None
        if last is None:
            return
        kind, info = last
        if not r.get("ok"):
            if kind == "fit":                            # e.g. I was busy: measure it later
                self.tried.discard(canon(*info))
                self._qkey = None
            return
        if kind in ("fit", "help") and "score" in r:
            pair = info if kind == "fit" else (r["their_shard"], r["their_face"], r["shard"], r["face"])
            self.store(pair, r["score"], me)
            if r["score"] >= self.report or kind == "help":
                self._out(2 if kind == "fit" else 0, "all", fmt_item(pair, r["score"], me, 1))
        elif kind == "ask" and "rid" in r:
            self.pending_req[r["rid"]] = info
        elif kind == "snap":
            if r.get("placed"):
                if self.on["verify"]:
                    self.verify.append(("after_snap", info, r.get("members", [info[0]])))
            else:
                self.bad.add(canon(*info))
        elif kind == "join":
            if r.get("joined"):
                if self.on["verify"]:
                    self.verify.append(("check", info + ("join",), None))
            else:
                self.bad.add(canon(*info))
        elif kind == "check":
            pair, role = info[:4], info[4]
            if r["score"] < self.tau_check:
                self.bad.add(canon(*pair))
                self.verify.append(("fail", pair + (role,), None))

    # ------------------------------------------------------------ decisions
    def _promising(self, claims):
        return any(self.pooled(c)[0] >= self.ask for c in claims)

    def _help_ok(self, claims):
        if not self.on["help"]:
            return False
        recent = [t for t in self.helps if self._tick - t < self.help_window]
        share = len(recent) * self.help_cost / self.help_window
        return share < self.help_cap or not self._promising(claims)

    def _claims(self, w, me, held, open_):
        """Candidate pairs I could act on, with their kind: vase (held x open face),
        bench (held x held, different groups), trade (held x neighbour's held)."""
        out = []
        nbh = w.neighbour_holdings(me)
        nb_of = {s: b for b, ss in nbh.items() for s in ss}
        for key in self.ev:
            if key in self.bad:
                continue
            a, fa, b, fb = key
            for x, fx, y, fy in ((a, fa, b, fb), (b, fb, a, fa)):
                if x not in held:
                    continue
                if (y, fy) in open_ and self.on["vase"]:
                    out.append(("vase", (x, fx, y, fy)))
                elif y in held and self.on["bench"] and w.group_members(x) != w.group_members(y):
                    out.append(("bench", (x, fx, y, fy)))
                elif y in nb_of and self.on["trade"]:
                    out.append(("trade", (x, fx, y, fy)))
        return out

    def _beaten(self, pair):
        """Another known pair that shares one of these two faces has a higher pooled mean
        (each face has one partner)."""
        x, fx, y, fy = pair
        mine = canon(*pair)
        m = self.pooled(pair)[0]
        for key in self.ev:
            if key == mine or key in self.bad:
                continue
            if {(key[0], key[1]), (key[2], key[3])} & {(x, fx), (y, fy)} and self.pooled(key)[0] > m:
                return True
        return False

    def act(self, w: World, me: int):
        self._tick = w.tick
        held = set(w.held(me))
        open_ = open_faces_now(w)
        claims = self._claims(w, me, held, open_)
        # 1. help
        while self.requests_in:
            q = self.requests_in.pop(0)
            if q["expires"] > w.tick and self._help_ok([c for _, c in claims]):
                self.helps.append(w.tick)
                self._last = ("help", None)
                return ("accept_compare", q["rid"])
        # 2b. verification after my own snap / join (low-noise checks)
        act = self._verification(w, me)
        if act:
            return act
        # 4b. give pieces that neighbours asked for (unless in my own ready claim)
        while self.give_req:
            sid, to = self.give_req.pop(0)
            ready = any(self.lcb(c) >= self.tau and sid in (c[0], c[2]) for _, c in claims)
            if w.holds(me, sid) and to in w.neighbours(me) and not ready:
                self.my_offers.pop(sid, None)
                return ("give", sid, to)
        # 5b. offers whose bidding window closed: give to the best bidder
        for sid, off in list(self.my_offers.items()):
            if w.tick >= off["deadline"]:
                self.my_offers.pop(sid)
                bids = {b: L for b, L in off["bids"].items() if b in w.neighbours(me)}
                if bids and w.holds(me, sid):
                    best = max(sorted(bids), key=lambda b: bids[b])
                    return ("give", sid, best)
        # 2/3/4. ready claims: snap (vase), join (bench), ask for the piece (trade)
        ready = sorted((c for c in claims if self.lcb(c[1]) >= self.tau and not self._beaten(c[1])),
                       key=lambda c: -self.pooled(c[1])[0])
        for kind, (x, fx, y, fy) in ready:
            if kind == "vase":
                self._last = ("snap", (x, fx, y, fy))
                return ("snap", x, fx, y, fy)
            if kind == "bench":
                self._last = ("join", (x, fx, y, fy))
                return ("join", x, fx, y, fy)
            if kind == "trade" and y not in self.requested:
                owner = next((b for b, ss in w.neighbour_holdings(me).items() if y in ss), None)
                if owner is not None:
                    self.requested.add(y)
                    self._out(0, owner, f"req {y} for {x}.{fx}")
        # 2/3. uncertain claims: ask a neighbour for a second opinion
        nb = w.neighbours(me)
        outstanding = set(self.pending_req.values())
        for kind, c in sorted(claims, key=lambda kc: -self.pooled(kc[1])[0]):
            m, n = self.pooled(c)
            if kind == "trade" or m < self.ask or self.lcb(c) >= self.tau or n >= self.n_max or c in outstanding:
                continue
            asked = self.asked.setdefault(canon(*c), set())
            free = [b for b in nb if b not in asked and b not in self.ev.get(canon(*c), {})]
            if free:
                b = int(self.rng.choice(free))
                asked.add(b)
                self._last = ("ask", c)
                return ("request_compare", c[0], c[1], b, c[2], c[3])
        # 2/3/4. next candidate (one queue, soft priority by perceived size match)
        act = self._next_candidate(w, me, held, open_)
        if act:
            self.wait_since = None
            return act
        # 5. offer my weakest piece
        if self.on["offer"] and nb:
            weak = self._weakest(held)
            if weak is not None:
                self.my_offers[weak] = {"deadline": w.tick + self.offer_window, "bids": {}}
                self._out(1, "all", f"offer {weak}")
        # 6. stuck: wait for a new placement; ask for help after a while
        n_placed = len(w.placed())
        if n_placed != self.n_placed_seen:
            self.n_placed_seen = n_placed
            self.wait_since = w.tick
        if self.wait_since is None:
            self.wait_since = w.tick
        if (self.on["stuck"] and nb and held and w.tick - self.wait_since >= self.stuck_after
                and w.tick - self.last_stuck >= 300):
            self.last_stuck = w.tick
            for sid in held:
                self.my_offers.setdefault(sid, {"deadline": w.tick + self.offer_window, "bids": {}})
            self._out(1, "all", "stuck " + " ".join(str(s) for s in sorted(held)))
        return ("wait",) if (held or self.my_offers) else None

    def _verification(self, w, me):
        while self.verify:
            kind, info, extra = self.verify.pop(0)
            if kind == "after_snap":                     # queue seam checks for the new pieces
                x, fx, y, fy = info
                self.verify.insert(0, ("check", (x, fx, y, fy, "snap"), None))
                for s in extra:
                    for f, (n, g) in w.mated_faces(s).items():
                        if (s, f) != (x, fx) and n not in extra:
                            self.verify.append(("check", (s, f, n, g, "seam"), None))
                continue
            if kind == "check":
                a, fa, b, fb, role = info
                attached = (w.is_placed(a) and w.is_placed(b)) or (
                    a in w.group_of and w.group_of.get(a) == w.group_of.get(b))
                if attached:
                    self._last = ("check", info)
                    return ("check", a, fa, b, fb)
                continue
            if kind == "fail":
                a, fa, b, fb, role = info
                if role == "join" and a in w.group_of and w.holds(me, b):
                    return ("split", b)
                if role == "snap" and w.is_placed(a) and not w.shards[a].anchor:
                    self._out(0, "all", f"bad {a}")
                    return ("remove", a)
                if role == "seam" and w.is_placed(b) and not w.shards[b].anchor:
                    self._out(0, "all", f"bad {b}")
                    return ("remove", b)
        return None

    def _weakest(self, held):
        """My piece with at least weak_n readings, all below weak_max (lowest best reading)."""
        worst = None
        for sid in held:
            if sid in self.my_offers:
                continue
            reads = [v for key, d in self.ev.items() if sid in (key[0], key[2]) for v in d.values()]
            if len(reads) >= self.weak_n and max(reads) < self.weak_max:
                if worst is None or max(reads) < worst[0]:
                    worst = (max(reads), sid)
        return None if worst is None else worst[1]

    def _next_candidate(self, w, me, held, open_):
        nbh = w.neighbour_holdings(me) if self.on["trade"] else {}
        key = (hash(frozenset(open_)), hash(frozenset(held)), hash(tuple(sorted((b, tuple(s)) for b, s in nbh.items()))),
               hash(frozenset((x, tuple(w.group_members(x))) for x in held)))
        if not self.queue or key != self._qkey:
            self._qkey = key
            mine = [(s, f) for s in sorted(held) for f in range(w.n_faces(s))]
            targets = []
            if self.on["vase"]:
                targets += [("vase", t, None) for t in sorted(open_)]
            if self.on["bench"]:
                targets += [("bench", (s, f), None) for s in sorted(held) for f in range(w.n_faces(s))]
            for b, ss in sorted(nbh.items()):
                targets += [("trade", (s, f), b) for s in ss for f in range(w.n_faces(s))]
            cands = []
            for x, fx in mine:
                u = self._size(w, me, x, fx)
                for kind, (y, fy), owner in targets:
                    if kind == "bench" and (y == x or w.group_members(y) == w.group_members(x)):
                        continue
                    c = (kind, x, fx, y, fy, owner)
                    if canon(x, fx, y, fy) in self.tried or canon(x, fx, y, fy) in self.bad:
                        continue
                    v = self._size(w, me, y, fy)
                    d = abs(u[0] - v[0]) + abs(u[1] - v[1])
                    if kind == "trade":                  # only well-matching sizes, and a penalty
                        if np.exp(-d) < self.bid_min:
                            continue
                        d += self.trade_penalty
                    cands.append((d, c))
            self.rng.shuffle(cands)
            cands.sort(key=lambda dc: dc[0])
            self.queue = [c for _, c in cands[: self.max_candidates]][::-1]
        while self.queue:
            kind, x, fx, y, fy, owner = self.queue.pop()
            self.tried.add(canon(x, fx, y, fy))
            if x not in held:
                continue
            if kind == "vase" and (y, fy) in open_:
                self._last = ("fit", (x, fx, y, fy))
                return ("fit", x, fx, y, fy)
            if kind == "bench" and y in held:
                self._last = ("fit", (x, fx, y, fy))
                return ("fit", x, fx, y, fy)
            if kind == "trade" and w.holds(owner, y) and owner in w.neighbours(me):
                if self.pending_req:                     # one open trade request at a time
                    self.tried.discard(canon(x, fx, y, fy))
                    continue
                self._last = ("ask", (x, fx, y, fy))
                return ("request_compare", x, fx, owner, y, fy)
        return None
