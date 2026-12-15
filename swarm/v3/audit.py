"""Independent replay of V3 decisions, communication, inventory and scoring.

Inputs are already decoded game evidence and the original assignment. No
controller, selector, transition engine, checkpoint or score writer is used.
"""

import itertools
import math
import unicodedata
from collections import Counter
from dataclasses import dataclass
from random import Random

from .keys import canonical, derive, priority, request_id


class AuditError(ValueError):
    """The trace cannot be certified against the supplied assignment."""


def _require(condition, path):
    if not condition:
        raise AuditError(path)


def _check(actual, expected, path):
    """A JSON boolean must never masquerade as a count, actor or timestamp."""
    _require(type(actual) is type(expected), f"{path}: wrong type")
    if isinstance(expected, dict):
        _require(actual.keys() == expected.keys(), f"{path}: missing or extra field")
        for key, value in expected.items():
            _check(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        _require(len(actual) == len(expected), f"{path}: wrong length")
        for i, value in enumerate(expected):
            _check(actual[i], value, f"{path}[{i}]")
    else:
        _require(actual == expected, f"{path}: value mismatch")


def _index(value, n):
    return type(value) is int and 0 <= value < n


def _pair(x, y):
    return min(x, y), max(x, y)


@dataclass
class _Event:
    step: int
    actor: int
    command: dict
    end: int
    status: str
    members: frozenset = frozenset()
    movement: object = None


def _leg_us(start, end, angle=0):
    """Rest-to-rest movement, preserving per-segment microsecond rounding."""
    distance = math.dist(start, end)
    if max(distance, angle) <= 1e-9:
        return 0
    seconds = max(0.05, 1.875 * distance / 1.2, math.sqrt(5.774 * distance / 10), 1.875 * angle / 12)
    return math.ceil(1e6 * seconds)


def _duration(move, kind, success, members):
    """Share the pose planner, but derive time independently from its waypoints."""
    if kind == "inspect":
        _require(
            not move.path and not move.poses and move.start_hand == move.end_hand,
            "inspection displaced a hand or piece",
        )
        phases = [("observe", 120_000)]
    else:
        fit = kind in ("join", "snap")
        path = move.path
        _require(len(path) == 4 + fit, "bad motion path")
        _require(move.end_hand == path[-1 if success else 0], "bad landing or return")
        _require(
            [p for p, _ in move.poses] == (sorted(members) if success else []),
            "wrong set of transported pieces",
        )
        carry = sum(
            _leg_us(x, y, move.angle_rad if i == 1 else 0)
            for i, (x, y) in enumerate(itertools.pairwise(path))
        )
        phases = [("reach", _leg_us(move.start_hand, path[0])), ("pickup", 300_000), ("carry", carry)]
        if fit:
            phases.append(("test", 200_000))
        if not success:
            phases.append(("return", carry))
        phases.append(("release", 200_000))
    _require(move.phases == tuple(phases), "physical phase mismatch")
    return sum(us for _, us in phases)


class _Board:
    """Use the contact graph restricted to each bench assembly to recover splits."""

    def __init__(self, puzzle):
        self.p = puzzle
        self.pieces = range(puzzle.n)
        self.seats = range(puzzle.players)
        self.anchors = frozenset(puzzle.anchors)
        self.owner = list(puzzle.owner)
        self.cards = list(puzzle.files)
        self.loose = {x: frozenset([x]) for x in self.pieces if x not in self.anchors}
        self.contacts = [set() for _ in self.pieces]
        _require(len(self.owner) == len(self.cards) == puzzle.n, "incomplete inventory")
        _require(
            all(type(x) is int for x in (*self.owner, *self.cards, *self.anchors)),
            "invalid inventory handle",
        )
        _require(all(x in self.pieces for x in self.anchors), "invalid anchor")
        _require(len(puzzle.shard) == len(puzzle.mate), "incomplete contacts")
        for i, x in enumerate(puzzle.shard):
            j = puzzle.mate[i]
            _require(0 <= j < len(puzzle.mate) and puzzle.mate[j] == i, "nonreciprocal contact")
            y = puzzle.shard[j]
            _require(x in self.pieces and y in self.pieces and x != y, "bad contact")
            self.contacts[x].add(y)
        self._conserved()

    def _conserved(self):
        for x in self.pieces:
            _require(
                (self.cards[x] == -1 if x in self.anchors else self.cards[x] in self.seats),
                "card loss or duplication",
            )
            if x in self.loose:
                group = self.loose[x]
                _require(
                    x not in self.anchors and x in group and self.owner[x] in self.seats,
                    "bad loose piece",
                )
                _require(
                    all(self.loose.get(y) == group and self.owner[y] == self.owner[x] for y in group),
                    "split ownership",
                )
            else:
                _require(self.owner[x] == -1, "piece both attached and held")

    def held(self, actor, piece):
        return _index(piece, self.p.n) and self.owner[piece] == actor

    def open(self, face):
        if not _index(face, len(self.p.shard)):
            return False
        x, y = self.p.shard[face], self.p.shard[self.p.mate[face]]
        # Two attached pieces lie in the same assembly (both lookups give None).
        return self.loose.get(x) != self.loose.get(y)

    def split(self, x):
        others = set(self.loose[x]) - {x}
        self.loose[x] = frozenset([x])
        while others:
            stack = [others.pop()]
            component = set(stack)
            while stack:
                add = others & self.contacts[stack.pop()]
                stack.extend(add)
                component.update(add)
                others.difference_update(add)
            self.combine(component)

    def combine(self, pieces):
        unit = frozenset(pieces)
        for piece in unit:
            self.loose[piece] = unit

    def check(self, frame):
        self._conserved()
        groups = sorted(sorted(group) for group in set(self.loose.values()))
        _check(frame["groups"], groups, "groups")
        _check(frame["owners"], self.owner, "owners")
        _check(frame["cards"], self.cards, "cards")
        _check(frame["placed"], self.placed, "placed")

    @property
    def placed(self):
        return self.p.n - len(self.anchors) - len(self.loose)


@dataclass(frozen=True)
class _Request:
    sender: int
    receiver: int
    piece: int | None
    expires: int
    delivered_step: int


def _format(command, required=(), optional=()):
    keys = set(command) - {"kind"}
    return set(required) <= keys <= set(required) | set(optional)


def _text(value, limit):
    return (
        isinstance(value, str)
        and len(value) <= limit
        and all(unicodedata.category(c) not in {"Cc", "Cs"} for c in value)
    )


class _Replay(_Board):
    def __init__(self, puzzle, graph, settings):
        super().__init__(puzzle)
        self.network = graph
        _require(
            set(graph) == set(self.seats)
            and all(type(a) is int for a in graph)
            and not graph.is_directed()
            and not graph.is_multigraph()
            and all(a not in graph[a] for a in graph),
            "invalid network",
        )
        _require(type(settings["horizon"]) is int and settings["horizon"] >= 1, "invalid horizon")
        _require(_index(settings["seed"], 2**63), "invalid seed")
        self.channel = settings["channel"]
        self.delivery = settings["delivery"]
        self.seed = settings["seed"]
        _require(self.channel in {"silent", "messages", "full"}, "invalid channel")
        _require(self.delivery in {"full", "direct", "blank"}, "invalid delivery")
        self.clock = settings["clock"]
        _require(self.clock in {"rounds", "seconds"}, "invalid clock")
        self.moving = self.clock == "seconds"
        self.unit = 1_000_000 if self.moving else 1
        self.tick = 50_000 if self.moving else 1
        self.horizon = settings["horizon"]
        self.deadline = self.unit * self.horizon
        self.total = puzzle.n - len(self.anchors)
        self.now = 0
        self.pending = {}
        self.reserved = set()
        self.sleep = {}
        self.requests = {}
        self.opened = set()
        self.knowledge = [set() for _ in self.seats]
        if puzzle.players == 1:
            self.opened.update(self.loose)
            self.knowledge[0].update(self.loose)
        self.inbox = [[] for _ in self.seats]
        self.history = [[] for _ in self.seats]
        self.selected = [None for _ in self.seats]
        self.visits = [[a] if a >= 0 else [] for a in self.cards]
        self.failed = [set() for _ in self.seats]
        self.confirmed = [set() for _ in self.seats]
        self.measured = [{} for _ in self.seats]
        self.notes = ["" for _ in self.seats]
        self.turns = Counter()
        self.stats = Counter()
        self.terminal = None
        if self.moving:
            from .motion import Table

            self.table = Table.from_puzzle(puzzle, self.seed)

    def _work(self, actor, cmd):
        """Derive the disposition and private reason from replay state."""
        malformed = "invalid work command"
        if not isinstance(cmd, dict):
            return malformed
        kind = cmd.get("kind")
        if kind == "idle":
            return None if _format(cmd) else "idle takes no arguments"
        if kind == "standby":
            delay = cmd.get("rounds", 1)
            if _format(cmd, optional=["rounds"]) and type(delay) is int and 1 <= delay <= 24:
                return None
            return "standby takes only optional rounds from 1 to 24"
        if kind == "browse":
            if _format(cmd, ["page"]) and _index(cmd["page"], self._pages(actor)):
                if cmd["page"] == self.selected[actor]:
                    return "page already selected"
                if cmd["page"] in self._unchanged_pages(actor):
                    return "page matches selected history"
                return None
            return "page unavailable"
        if kind in ("snap", "join", "inspect"):
            if not _format(cmd, ["source", "target"]):
                return malformed
            a, b = cmd["source"], cmd["target"]
            if not all(type(f) is int and f >= 0 for f in (a, b)):
                return "source and target must be face numbers"
            if not self.open(a) or not self.held(actor, self.p.shard[a]):
                return "source must be an open held face"
            x = self.p.shard[a]
            other = public = False
            if self.open(b):
                y = self.p.shard[b]
                other = self.held(actor, y) and self.loose[x] != self.loose[y]
                public = self.owner[y] == -1
            if kind == "inspect" and not (public or other):
                return "inspect requires a public face or another held group"
            if kind == "join" and not other:
                return "join requires a face on another held group"
            if kind == "snap":
                if not public:
                    return "snap requires an open public target"
                if b in self.reserved:
                    return f"public face {b} is reserved"
            pair = _pair(a, b)
            label = f"pair {pair[0]},{pair[1]}"
            if pair in self.failed[actor]:
                return f"{label} failed an exact test"
            if kind == "inspect" and pair in self.confirmed[actor]:
                return f"{label} already confirmed"
            if kind == "inspect" and pair in self.measured[actor]:
                return f"{label} already inspected"
            if self.measured[actor].get(pair, 1000) < 800:
                return f"{label} scored below 800"
            return None

        if kind not in ("split", "give"):
            return malformed
        p = cmd.get("piece")
        if not self.held(actor, p):
            return "piece not held"
        if kind == "split":
            if _format(cmd, ["piece"]) and len(self.loose[p]) > 1:
                return None
            return "split requires one member of a multi-piece group"
        target = cmd.get("to")
        if (
            self.channel == "full"
            and _format(cmd, ["to", "piece"])
            and _index(target, self.p.players)
            and target in self.network[actor]
        ):
            return None
        return "give requires a neighbour in full mode"

    def _packet(self, actor, cmd):
        malformed = "invalid packet command"
        if not isinstance(cmd, dict):
            return malformed
        kind = cmd.get("kind")
        if kind == "none":
            return None if _format(cmd) else "none takes no arguments"
        if self.channel == "silent" or not self.network[actor]:
            return "sending unavailable"
        if kind in ("decline", "withdraw"):
            key = cmd.get("request")
            r = self.requests.get(key) if isinstance(key, str) else None
            if (
                _format(cmd, ["request"])
                and r is not None
                and actor == (r.sender if kind == "withdraw" else r.receiver)
            ):
                return None
            return "request unavailable"
        if kind not in ("text", "forward", "request_piece"):
            return malformed
        target = cmd.get("to")
        if not _index(target, self.p.players) or target not in self.network[actor]:
            return "destination must be a neighbour"
        if kind == "text":
            if _format(cmd, ["to", "text"]) and _text(cmd["text"], 200) and cmd["text"].strip():
                return None
            return "text must be nonblank, at most 200 characters, with no controls"
        if kind == "forward":
            card = cmd.get("card")
            if _format(cmd, ["to", "card"]) and _index(card, self.p.n) and self.cards[card] == actor:
                return None
            return "forward requires a held card"
        if kind == "request_piece" and self.channel == "full" and _format(cmd, ["to"], ["piece"]):
            p = cmd.get("piece")
            if "piece" in cmd and not (_index(p, self.p.n) and self.owner[p] not in (-1, actor)):
                return "requested piece must be loose and not already held"
            if any((r.sender, r.receiver) == (actor, target) for r in self.requests.values()):
                return f"request to {target} already open"
            return None
        return malformed

    def _decision(self, actor, decision, response):
        """Reconstruct fallback slots. With a journal also verify each rejection."""
        reasons = {}
        if response is None:
            # Original malformed slots are not in a reduced trace. Still check
            # that every surviving command is legal, and fallbacks are inert.
            errors = decision["errors"]
            _require(
                errors == ["envelope"]
                or errors == [key for key in ("work", "packet", "note") if key in errors],
                "invalid rejection codes",
            )
            raw = (
                {}
                if errors == ["envelope"]
                else {k: decision[k] for k in ("work", "packet", "note") if k not in errors}
            )
        else:
            raw = response["reply"]
            errors = []
            if not isinstance(raw, dict) or set(raw) - {"work", "packet", "note"}:
                errors = ["envelope"]
                reasons["envelope"] = "expected one reply object with work, optional packet and note"
                raw = {}
        work = raw.get("work")
        packet = raw.get("packet", {"kind": "none"})
        note = raw.get("note", self.notes[actor])
        note_error = None if _text(note, 400) else "note must be at most 400 characters, with no controls"
        for name, reason, value, fallback in (
            ("work", self._work(actor, work), work, {"kind": "idle"}),
            ("packet", self._packet(actor, packet), packet, {"kind": "none"}),
            ("note", note_error, note, self.notes[actor]),
        ):
            if reason and response is not None and errors != ["envelope"]:
                errors.append(name)
                reasons[name] = reason
            _check(decision[name], fallback if reason else value, name)
        _check(decision["errors"], errors, "errors")
        self.notes[actor] = decision["note"]
        self.stats["invalid"] += bool(errors)
        self.stats["decisions"] += 1
        return reasons

    def _reserve(self, step, d, conflict):
        actor, work = d["actor"], d["work"]
        kind = work["kind"]
        self.stats["conflicts"] += conflict
        _check(d["status"], "conflict" if conflict else "admitted", "admission")
        result = "conflict" if conflict else "ok"
        members = frozenset()
        if not conflict and kind in ("snap", "join", "inspect"):
            members = self.loose[self.p.shard[work["source"]]]
            if kind != "inspect" and self.p.mate[work["source"]] != work["target"]:
                result = "failed"
        elif kind == "give":
            members = self.loose[work["piece"]]
        elif kind == "split":
            members = frozenset([work["piece"]])
        movement, duration = None, self.tick
        if self.moving and members:
            movement = self.table.plan(actor, work, sorted(members), success=result == "ok")
            duration = _duration(movement, kind, result == "ok", members)
            _check(movement.duration_us, duration, "motion.duration_us")
        _check(d["motion"], movement.to_dict() if movement else None, "motion")
        if kind == "standby":
            self.sleep[actor] = self.now + self.unit * work["rounds"] if "rounds" in work else None
        finish = self.now + duration
        _check(d["finish"], finish, "finish")
        self.pending[actor, "work"] = _Event(step, actor, work, finish, result, members, movement)
        arrival = 0
        if d["packet"]["kind"] != "none":
            arrival = self.now + self.tick
            self.pending[actor, "packet"] = _Event(step, actor, d["packet"], arrival, "ok")
        _check(d["arrival"], arrival, "arrival")

    def _awake(self):
        return set(self.seats) - self.sleep.keys() - {actor for actor, slot in self.pending}

    def _schedule(self, step, decisions, journal):
        expected = self._awake()
        _check(sorted(d["actor"] for d in decisions), sorted(expected), "decision seats")
        if journal is not None:
            views = journal.views(step)
            responses = journal.responses(step)
            _check(sorted(views), sorted(expected), "view seats")
            _check(sorted(responses), sorted(expected), "response seats")
            _require(all(isinstance(r, dict) for r in responses.values()), "missing response")
        self.reserved = {
            e.command["target"]
            for e in self.pending.values()
            if e.command["kind"] == "snap" and e.status != "conflict" and self.open(e.command["target"])
        }
        locked = set(self.reserved)
        # Earlier in-flight claims have unconditional priority. New contests
        # depend only on start time, assignment and actor, never on fit.
        ordered = sorted(decisions, key=lambda d: priority(self.seed, self.now, d["actor"]))
        for d in ordered:
            actor = d["actor"]
            self.turns[actor] += 1
            if journal is not None:
                self._view(actor, views[actor])
            reasons = self._decision(actor, d, None if journal is None else responses[actor])
            work = d["work"]
            conflict = work["kind"] == "snap" and work["target"] in locked
            if work["kind"] == "snap":
                locked.add(work["target"])
            self._reserve(step, d, conflict)
            self.history[actor].extend(self.inbox[actor])
            self.inbox[actor].clear()
            if d["errors"]:
                self.inbox[actor].append({"kind": "invalid", "slots": d["errors"], "reasons": reasons})

    def _next(self):
        times = [e.end for e in self.pending.values()]
        times.extend(r.expires for r in self.requests.values())
        times.extend(t for t in self.sleep.values() if t is not None)
        if not self.moving:
            return self.now + 1
        return min(times + [self.deadline])

    def _complete_work(self, e, gifts, wake):
        a, work = e.actor, e.command
        kind = work["kind"]
        notice = dict(work, status=e.status)
        if kind != "browse":
            self.inbox[a].append(notice)
        if e.movement is not None:
            self.table.commit(e.movement)
        if e.status == "failed":
            self.failed[a].add(_pair(work["source"], work["target"]))
        if e.status != "ok":
            return
        if kind in ("snap", "join"):
            self.confirmed[a].add(_pair(work["source"], work["target"]))
        if kind == "snap":
            wake.update(self.seats)
            for p in e.members:
                self.owner[p] = -1
                del self.loose[p]
        elif kind == "join":
            self.combine(e.members | self.loose[self.p.shard[work["target"]]])
        elif kind == "split":
            self.split(work["piece"])
        elif kind == "give":
            receiver = work["to"]
            gifts[a, receiver] = e
            wake.add(receiver)
            for p in e.members:
                self.owner[p] = receiver
            self.stats["gifts"] += 1
            self.inbox[receiver].append({"kind": "received", "from": a, "pieces": sorted(e.members)})
        elif kind == "inspect":
            x, y = work["source"], work["target"]
            reading = self.p.inspect(a, x, y)
            _require(
                _index(reading, 1001) and (self.p.mate[x] != y or reading >= 800),
                "instrument score out of bounds",
            )
            self.measured[a][_pair(x, y)] = reading
            notice["reading"] = reading
            self.stats["inspections"] += 1
        elif kind == "browse":
            self.selected[a] = work["page"]

    def _complete_packet(self, e, signals, wake, step):
        self.stats["packets"] += 1
        sender, packet = e.actor, e.command
        kind = packet["kind"]
        self.inbox[sender].append({"kind": "sent", "packet": packet})
        if kind in ("withdraw", "decline"):
            signals.add((packet["request"], kind))
            return
        actor = packet["to"]
        wake.add(actor)
        if kind == "text":
            self.inbox[actor].append({"kind": "text", "from": sender, "text": packet["text"]})
        if kind == "request_piece":
            key = request_id(self.seed, self.now - self.tick, sender, actor)
            lease = 6_000_000 if self.moving else 3
            self.requests[key] = _Request(sender, actor, packet.get("piece"), self.now + lease, step)
            self.inbox[actor].append(
                {"kind": kind, "from": sender, "request": key, "piece": packet.get("piece")}
            )
        if kind == "forward":
            p = packet["card"]
            self.cards[p] = actor
            self.inbox[actor].append({"kind": "record", "from": sender, "card": p})
            if actor not in self.visits[p]:
                self.visits[p].append(actor)
            can_read = self.delivery == "full" or (
                self.delivery == "direct" and self.network.has_edge(self.p.files[p], actor)
            )
            if self.p.owner[p] == actor and can_read and p not in self.opened:
                self.opened.add(p)
                self.stats["delivered"] += 1
                self.knowledge[actor].add(p)

    def _settle(self, gifts, signals, wake):
        closed = []
        for key, req in sorted(self.requests.items()):
            received = gifts.get((req.receiver, req.sender))
            if received and (req.piece is None or req.piece in received.members):
                # A gift must have been initiated in a strictly later decision
                # batch for its sender to have seen the delivered request.
                reason = "fulfilled" if received.step > req.delivered_step else "coincident"
            elif (key, "withdraw") in signals:
                reason = "withdrawn"
            elif (key, "decline") in signals:
                reason = "declined"
            elif req.piece is not None and req.piece not in self.loose:
                reason = "obsolete"
            elif self.now >= req.expires:
                reason = "expired"
            elif self.terminal:
                reason = "terminal"
            else:
                continue
            closed.append({"request": key, "status": reason})
            for actor in (req.sender, req.receiver):
                self.inbox[actor].append({"kind": "closed", "request": key, "status": reason})
                wake.add(actor)
            del self.requests[key]
        return closed

    def _units(self, t):
        return t / self.unit if self.moving else t

    def _pages(self, actor):
        overflow = max(0, len(self.inbox[actor]) - 8) if self.moving else 0
        return (len(self.history[actor]) + overflow + 7) // 8

    def _unchanged_pages(self, actor):
        selected = self.selected[actor]
        if selected is None:
            return []
        history = self.history[actor]
        if self.moving and len(self.inbox[actor]) > 8:
            history = history + self.inbox[actor][:-8]
        current = history[8 * selected : 8 * selected + 8]
        return [
            i // 8
            for i in range(0, len(history), 8)
            if i // 8 != selected and history[i : i + 8] == current
        ]

    def _view(self, a, actual):
        """Verify every private field and ordered row, including coarse ranges."""

        def permute(purpose, rows):
            Random(derive(self.seed, "display", a, self.turns[a] - 1, purpose)).shuffle(rows)
            return rows

        def reading(n, precise):
            if precise:
                return [n, n]
            center = 0.15 * round(math.log(n) / 0.15)
            return [max(1, math.ceil(math.exp(center - 0.075))), math.floor(math.exp(center + 0.075))]

        held, public, readings = [], [], []
        for f, p in enumerate(self.p.shard):
            if self.owner[p] not in (a, -1) and p in self.knowledge[a]:
                readings.append([f, p, *self.p.fine[f]])
            if self.owner[p] not in (a, -1) or not self.open(f):
                continue
            board = self.owner[p] == -1
            precise = board or p in self.knowledge[a]
            area, perim = self.p.fine[f]
            row = [f, p, *reading(area, precise), *reading(perim, precise)]
            (public if board else held).append(row)
        neighbours = [] if self.channel == "silent" else sorted(self.network[a])
        groups = sorted(sorted(g) for g in set(self.loose.values()) if self.owner[min(g)] == a)
        cards = [
            {
                "card": p,
                "piece": p,
                "owner": self.p.owner[p],
                "opened": p in self.opened,
                "visited": self.visits[p],
            }
            for p in self.pieces
            if self.cards[p] == a
        ]
        requests = [
            {
                "request": key,
                "from": r.sender,
                "to": r.receiver,
                "piece": r.piece,
                "expires": self._units(r.expires),
            }
            for key, r in self.requests.items()
            if a in (r.sender, r.receiver)
        ]
        page = self.selected[a]
        inbox, history = self.inbox[a], self.history[a]
        overflow = {}
        if self.moving and len(inbox) > 8:
            end = len(history) + len(inbox) - 8
            overflow = {
                "count": len(inbox) - 8,
                "first_page": len(history) // 8,
                "first_offset": len(history) % 8,
                "last_page": (end - 1) // 8,
            }
            history = history + inbox[:-8]
            for event in inbox[:-8]:
                if event["kind"] == "invalid":
                    overflow["invalid"] = event
                if event["kind"] in ("standby", "idle", "snap", "join", "split", "give", "inspect"):
                    overflow["work_result"] = event
            inbox = inbox[-8:]
        expected = {
            "actor": a,
            "step": self.turns[a],
            "clock": self.clock,
            "now": self._units(self.now),
            "deadline": self.horizon,
            "remaining": self._units(self.deadline - self.now),
            "total": self.total,
            "placed": self.placed,
            "attached": sorted(set(self.pieces) - self.loose.keys()),
            "neighbours": permute("neighbours", neighbours),
            "channel": self.channel,
            "can_send": bool(neighbours),
            "held": permute("held", held),
            "public": permute("board", public),
            "cards": permute("cards", cards),
            "groups": permute("groups", groups),
            "note": self.notes[a],
            "reserved": sorted(self.reserved),
            "readings": readings,
            "requests": requests,
            "failed": [list(pair) for pair in sorted(self.failed[a])],
            "inspected": [[*k, v] for k, v in sorted(self.measured[a].items())],
            "inbox": inbox,
            "pages": self._pages(a),
            "selected_page": page,
            "history": [] if page is None else history[8 * page : 8 * page + 8],
        }
        if overflow:
            expected["inbox_archive"] = overflow
        if self.confirmed[a]:
            expected["confirmed"] = [list(pair) for pair in sorted(self.confirmed[a])]
        if same := self._unchanged_pages(a):
            expected["unchanged_pages"] = same
        # Compare canonical JSON first. Building thousands of diagnostic
        # strings per valid prompt is substantially slower than one encoding.
        if canonical(actual) != canonical(expected):
            _check(actual, expected, f"view[{a}]")
            raise AuditError(f"view[{a}]: noncanonical value")

    def advance(self, step, frame, journal):
        _require(not self.terminal, "trace continues past termination")
        _check(frame["step"], step, "step")
        _check(frame["start"], self.now, "start")
        self._schedule(step, frame["decisions"], journal)
        self.now = self._next()
        _check(frame["end"], self.now, "end")

        due = [(a, slot) for (a, slot), e in self.pending.items() if e.end == self.now]
        due.sort(key=lambda pair: (pair[1] != "work", pair[0]))
        completed = [
            {
                "actor": a,
                "step": self.pending[a, slot].step,
                "slot": slot,
                "status": self.pending[a, slot].status,
            }
            for a, slot in due
        ]
        _check(frame["completed"], completed, "completed")
        wake, signals, gifts = set(), set(), {}
        for k in due:
            event = self.pending.pop(k)
            if k[1] == "work":
                self._complete_work(event, gifts, wake)
            else:
                self._complete_packet(event, signals, wake, step)
        for p in self.opened:
            if self.owner[p] == self.cards[p] >= 0:
                self.knowledge[self.owner[p]].add(p)
        if not self.loose:
            self.terminal = "solved"
        elif self.now == self.deadline:
            self.terminal = "horizon"
        _check(frame["closed"], self._settle(gifts, signals, wake), "closed")
        self.sleep = {
            a: t for a, t in self.sleep.items() if a not in wake and (t is None or t > self.now)
        }
        if (
            not self.terminal
            and not self._awake()
            and not self.pending
            and not self.requests
            and all(t is None for t in self.sleep.values())
        ):
            self.terminal = "quiescent"
        _check(frame["stop"], self.terminal, "stop")
        self.check(frame)

    def score(self, summary):
        _require(self.terminal, "trace terminated early")
        solved = self.terminal == "solved"
        expected = {
            "solved": solved,
            "stop": self.terminal,
            "total": self.total,
            "placed": self.placed,
            "restricted": self._units(self.now if solved else self.deadline),
            "elapsed": self._units(self.now),
            "interrupted": len(self.pending),
        }
        for key in ("decisions", "packets", "gifts", "delivered", "invalid", "conflicts", "inspections"):
            expected[key] = self.stats[key]
        for key, value in expected.items():
            _check(summary[key], value, f"summary.{key}")


def audit(puzzle, graph, settings, frames, summary, journal=None):
    """Raise ValueError on an inconsistent game.

    Recompute events from an independent state representation. The deterministic
    draw functions, instrument and pose planner are shared primitives.
    Phase times are independently derived from the planned paths. A journal
    additionally enables checks of the exact player observations and conversion
    from submitted choices to effective commands. Storage integrity and seals
    are verified separately by Journal.verify().
    """
    path = "assignment"
    try:
        replay = _Replay(puzzle, graph, settings)
        for step, frame in enumerate(frames, 1):
            path = f"step {step}"
            replay.advance(step, frame, journal)
        path = "summary"
        replay.score(summary)
    except (
        KeyError,
        TypeError,
        ValueError,
        IndexError,
        AttributeError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        raise AuditError(f"{path}: {exc}") from exc
