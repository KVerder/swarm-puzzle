"""Full-access V3.1 game. The trusted evaluator owns this state.

At each epoch collect all choices against one immutable opening, arbitrate
exclusive claims before checking fit and publish only completed effects.
Internally the clock uses whole rounds or integer microseconds.
"""

import math
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from random import Random

import networkx as nx

from .actions import resolve
from .keys import derive, priority, request_id
from .motion import Table

PHYSICAL = {"snap", "join", "give", "inspect", "split"}
HISTORY_SIZE = 8
TIMED_INBOX_SIZE = 8


def settings(seed, clock="rounds", horizon=24, channel="full", delivery="full"):
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("Expected a nonnegative 63-bit experiment seed")
    if clock not in ("rounds", "seconds") or type(horizon) is not int or horizon < 1:
        raise ValueError("Expected positive integer horizon in rounds or seconds")
    if channel not in ("full", "messages", "silent") or delivery not in ("full", "blank", "direct"):
        raise ValueError("Unknown channel or payload assignment")
    return {"seed": seed, "clock": clock, "horizon": horizon, "channel": channel, "delivery": delivery}


def bounds(reading):
    """All positive integers in the observed log bin, without revealing the input."""
    b = round(math.log(reading) / 0.15)
    return (max(1, math.ceil(math.exp((b - 0.5) * 0.15))), math.floor(math.exp((b + 0.5) * 0.15)))


@dataclass
class Pending:
    step: int
    actor: int
    slot: str
    command: dict
    end: int
    status: str = "ok"
    members: tuple = ()
    move: object = None


class Game:
    def __init__(self, puzzle, graph, config):
        self.cfg = settings(**config)
        self.seed = self.cfg["seed"]
        self.p = puzzle
        self.seats = range(puzzle.players)
        if (
            set(graph) != set(self.seats)
            or graph.is_directed()
            or graph.is_multigraph()
            or nx.number_of_selfloops(graph)
        ):
            raise ValueError("Graph must be simple, undirected and span the declared actors")
        self.edges = [sorted(graph[a]) if self.cfg["channel"] != "silent" else [] for a in self.seats]
        timed = self.cfg["clock"] == "seconds"
        self.unit = 1_000_000 if timed else 1
        self.tick = 50_000 if timed else 1
        self.lease = (6 if timed else 3) * self.unit
        self.limit = self.cfg["horizon"] * self.unit
        self.table = Table.from_puzzle(puzzle, self.seed) if timed else None
        self.t = self.step = 0
        self.stop = None
        self.owner = list(puzzle.owner)
        self.loose = {i: (i,) for i, a in enumerate(self.owner) if a >= 0}
        self.contacts = nx.Graph()
        self.contacts.add_nodes_from(range(puzzle.n))
        self.contacts.add_edges_from(
            (puzzle.shard[i], puzzle.shard[m]) for i, m in enumerate(puzzle.mate)
        )
        self.cards = list(puzzle.files)
        self.visited = [[a] if a >= 0 else [] for a in self.cards]
        self.opened = set(self.loose) if puzzle.players == 1 else set()
        self.known = [set(self.opened) for _ in self.seats]
        self.fine, self.coarse = [], []
        for i, (area, perimeter) in enumerate(puzzle.fine):
            base = [i, puzzle.shard[i]]
            self.fine.append(base + [area, area, perimeter, perimeter])
            self.coarse.append(base + [*bounds(area), *bounds(perimeter)])
        self.notes = ["" for _ in self.seats]
        self.turns = [0 for _ in self.seats]
        self.failed = [set() for _ in self.seats]
        self.confirmed = [set() for _ in self.seats]
        self.inspected = [{} for _ in self.seats]
        self.news = [[] for _ in self.seats]
        self.archive = [[] for _ in self.seats]
        self.selected = [None for _ in self.seats]
        self.sleep = {}
        self.requests = {}
        self.pending = []
        self.count = Counter()
        self._views = None

    @property
    def total(self):
        return self.p.n - 3

    @property
    def placed(self):
        return self.total - len(self.loose)

    def units(self, t):
        return t if self.unit == 1 else t / self.unit

    def _mailbox(self, actor):
        """Offer any timed overflow as archive pages before consuming this opening."""
        history, inbox = self.archive[actor], self.news[actor]
        if self.table is None or len(inbox) <= TIMED_INBOX_SIZE:
            return history, list(inbox), None
        older = inbox[:-TIMED_INBOX_SIZE]
        first_page, first_offset = divmod(len(history), HISTORY_SIZE)
        history = history + older
        index = {
            "count": len(older),
            "first_page": first_page,
            "first_offset": first_offset,
            "last_page": (len(history) - 1) // HISTORY_SIZE,
        }
        # The last decision's outcome should never be buried by peer traffic.
        for item in older:
            if item["kind"] == "invalid":
                index["invalid"] = item
            elif "status" in item and item["kind"] != "closed":
                index["work_result"] = item
        return history, inbox[-TIMED_INBOX_SIZE:], index

    def _project(self):
        views = {}
        busy = {event.actor for event in self.pending if event.slot == "work"}
        reserved = sorted(
            e.command["target"]
            for e in self.pending
            if e.slot == "work" and e.command["kind"] == "snap" and e.status != "conflict"
        )
        public, attached = [], sorted(set(range(self.p.n)) - self.loose.keys())
        local = defaultdict(list)
        for i, piece in enumerate(self.p.shard):
            other = self.p.shard[self.p.mate[i]]
            a = self.owner[piece]
            if a < 0:
                if self.owner[other] >= 0:
                    public.append(self.fine[i])
            elif other not in self.loose[piece]:
                local[a].append(self.fine[i] if piece in self.known[a] else self.coarse[i])
        reserved = sorted(set(reserved).intersection(row[0] for row in public))
        for a in self.seats:
            if a in busy or a in self.sleep:
                continue
            history, inbox, overflow = self._mailbox(a)
            page = self.selected[a]
            cards = [
                {
                    "card": p,
                    "piece": p,
                    "owner": self.p.owner[p],
                    "visited": list(self.visited[p]),
                    "opened": p in self.opened,
                }
                for p, actor in enumerate(self.cards)
                if actor == a
            ]
            groups = [
                list(group) for p, group in self.loose.items() if p == group[0] and self.owner[p] == a
            ]
            links = list(self.edges[a])
            board = list(public)
            # Only a prior reader can access its readings without the card.
            # Never leak a remote private join by filtering these rows by group.
            readings = [
                [i, p, *self.p.fine[i]]
                for i, p in enumerate(self.p.shard)
                if p in self.known[a] and self.owner[p] not in (a, -1)
            ]
            for name, data in (
                ("neighbours", links),
                ("cards", cards),
                ("groups", groups),
                ("held", local[a]),
                ("board", board),
            ):
                Random(derive(self.seed, "display", a, self.turns[a], name)).shuffle(data)
            views[a] = {
                "actor": a,
                "step": self.turns[a] + 1,
                "clock": self.cfg["clock"],
                "now": self.units(self.t),
                "deadline": self.cfg["horizon"],
                "remaining": self.units(self.limit - self.t),
                "total": self.total,
                "placed": self.placed,
                "attached": attached,
                "neighbours": links,
                "channel": self.cfg["channel"],
                "can_send": bool(links),
                "held": local[a],
                "public": board,
                "cards": cards,
                "groups": groups,
                "note": self.notes[a],
                "readings": readings,
                "reserved": reserved,
                "requests": [
                    dict(q, expires=self.units(q["expires"]))
                    for q in self.requests.values()
                    if a in (q["from"], q["to"])
                ],
                "failed": [list(pair) for pair in sorted(self.failed[a])],
                "inspected": [[*k, v] for k, v in sorted(self.inspected[a].items())],
                "inbox": inbox,
                "pages": math.ceil(len(history) / HISTORY_SIZE),
                "selected_page": page,
                "history": []
                if page is None
                else history[page * HISTORY_SIZE : (page + 1) * HISTORY_SIZE],
            }
            if overflow:
                views[a]["inbox_archive"] = overflow
            if self.confirmed[a]:
                views[a]["confirmed"] = [list(pair) for pair in sorted(self.confirmed[a])]
            if page is not None:
                same = [
                    n
                    for n in range(views[a]["pages"])
                    if n != page
                    and history[n * HISTORY_SIZE : (n + 1) * HISTORY_SIZE] == views[a]["history"]
                ]
                if same:
                    views[a]["unchanged_pages"] = same
        return views

    def views(self):
        if self.stop:
            raise RuntimeError("Game is over")
        if self._views is None:
            self._views = self._project()
        # A controller cannot mutate the evaluator's view or a peer's copy.
        return {a: deepcopy(v) for a, v in self._views.items()}

    def _notice(self, a, event, *, wake=False):
        self.news[a].append(event)
        if wake:
            self.sleep.pop(a, None)

    def _admit(self, replies):
        if self._views is None:
            self._views = self._project()
        if set(replies) != set(self._views) or any(type(a) is not int for a in replies):
            raise ValueError("Exactly one reply per awake, available player required")
        slots = {a: resolve(view, replies[a]) for a, view in self._views.items()}
        locks = {
            e.command["target"]
            for e in self.pending
            if e.slot == "work" and e.command["kind"] == "snap" and e.status != "conflict"
        }
        # Arbitrate all public claims before reading any mate.
        losers = set()
        for a in sorted(slots, key=lambda x: priority(self.seed, self.t, x)):
            work = slots[a][0]
            if work["kind"] == "snap":
                y = work["target"]
                if y in locks:
                    losers.add(a)
                locks.add(y)
        decisions = []
        for a, (work, packet, note, reasons) in slots.items():
            errors = list(reasons)
            self.turns[a] += 1
            self.count["decisions"] += 1
            self.count["invalid"] += bool(errors)
            self.notes[a] = note
            self.archive[a].extend(self.news[a])
            self.news[a].clear()
            if errors:
                self._notice(a, {"kind": "invalid", "slots": errors, "reasons": reasons})
            kind = work["kind"]
            event = Pending(self.step, a, "work", work, self.t + self.tick)
            if a in losers:
                self.count["conflicts"] += 1
                event.status = "conflict"
            elif kind in PHYSICAL:
                if kind in ("snap", "join", "inspect"):
                    piece = self.p.shard[work["source"]]
                    if kind != "inspect" and self.p.mate[work["source"]] != work["target"]:
                        event.status = "failed"
                else:
                    piece = work["piece"]
                event.members = (piece,) if kind == "split" else self.loose[piece]
                if self.table is not None:
                    event.move = self.table.plan(a, work, event.members, success=event.status == "ok")
                    event.end = self.t + event.move.duration_us
            if kind == "standby":
                # Subscribe from the opening. In timed games, a delivery can
                # arrive even while the standby acknowledgment is in flight.
                self.sleep[a] = self.t + work["rounds"] * self.unit if "rounds" in work else None
            self.pending.append(event)
            arrival = 0
            if packet["kind"] != "none":
                arrival = self.t + self.tick
                self.pending.append(Pending(self.step, a, "packet", packet, arrival))
            decisions.append(
                {
                    "actor": a,
                    "work": work,
                    "packet": packet,
                    "errors": errors,
                    "note": note,
                    "status": "conflict" if a in losers else "admitted",
                    "finish": event.end,
                    "arrival": arrival,
                    "motion": None if event.move is None else event.move.to_dict(),
                }
            )
        self._views = None
        return decisions

    def _regroup(self, pieces):
        group = tuple(sorted(pieces))
        for p in group:
            self.loose[p] = group

    def _work(self, e, gifts):
        a, cmd = e.actor, e.command
        kind = cmd["kind"]
        record = dict(cmd, status=e.status)
        if e.move is not None:
            self.table.commit(e.move)
        if e.status == "failed":
            self.failed[a].add(tuple(sorted((cmd["source"], cmd["target"]))))
        elif e.status == "ok":
            if kind in ("join", "snap"):
                self.confirmed[a].add(tuple(sorted((cmd["source"], cmd["target"]))))
            if kind == "snap":
                for p in e.members:
                    self.owner[p] = -1
                    del self.loose[p]
            elif kind == "inspect":
                x, y = cmd["source"], cmd["target"]
                reading = self.p.inspect(a, x, y)
                self.inspected[a][tuple(sorted((x, y)))] = reading
                record["reading"] = reading
                self.count["inspections"] += 1
            elif kind == "join":
                self._regroup((*e.members, *self.loose[self.p.shard[cmd["target"]]]))
            elif kind == "split":
                p = cmd["piece"]
                others = set(self.loose[p]) - {p}
                self._regroup([p])
                for component in nx.connected_components(self.contacts.subgraph(others)):
                    self._regroup(component)
            elif kind == "give":
                receiver = cmd["to"]
                for p in e.members:
                    self.owner[p] = receiver
                gifts[a, receiver] = e
                self.count["gifts"] += 1
                self._notice(
                    receiver, {"kind": "received", "from": a, "pieces": list(e.members)}, wake=True
                )
            elif kind == "browse":
                self.selected[a] = cmd["page"]
        if kind != "browse":
            self._notice(a, record)

    def _packet(self, e, controls):
        a, cmd = e.actor, e.command
        kind, to = cmd["kind"], cmd.get("to")
        self.count["packets"] += 1
        if kind == "text":
            self._notice(to, {"kind": "text", "from": a, "text": cmd["text"]}, wake=True)
        elif kind == "forward":
            p = cmd["card"]
            if self.cards[p] != a:
                raise RuntimeError("Record custody changed in flight")
            self.cards[p] = to
            if to not in self.visited[p]:
                self.visited[p].append(to)
            allowed = self.cfg["delivery"] == "full" or (
                self.cfg["delivery"] == "direct" and self.p.files[p] in self.edges[to]
            )
            if self.p.owner[p] == to and allowed and p not in self.opened:
                self.known[to].add(p)
                self.opened.add(p)
                self.count["delivered"] += 1
            self._notice(to, {"kind": "record", "from": a, "card": p}, wake=True)
        elif kind == "request_piece":
            handle = request_id(self.seed, self.t - self.tick, a, to)
            self.requests[handle] = {
                "request": handle,
                "from": a,
                "to": to,
                "piece": cmd.get("piece"),
                "expires": self.t + self.lease,
            }
            self._notice(
                to,
                {"kind": "request_piece", "from": a, "request": handle, "piece": cmd.get("piece")},
                wake=True,
            )
        else:
            controls[cmd["request"]].add(kind)
        self._notice(a, {"kind": "sent", "packet": cmd})

    def _settle(self, gifts, controls):
        closed = []
        for handle, q in sorted(self.requests.items()):
            gift = gifts.get((q["to"], q["from"]))
            piece = q["piece"]
            if gift and (piece is None or piece in gift.members):
                # A trip already underway at delivery cannot be a response.
                start = gift.end - (gift.move.duration_us if gift.move else self.tick)
                delivered = q["expires"] - self.lease
                status = "coincident" if start < delivered else "fulfilled"
            elif "withdraw" in controls[handle]:
                status = "withdrawn"
            elif "decline" in controls[handle]:
                status = "declined"
            elif piece is not None and self.owner[piece] < 0:
                status = "obsolete"
            elif self.t >= q["expires"]:
                status = "expired"
            elif self.stop:
                status = "terminal"
            else:
                continue
            del self.requests[handle]
            entry = {"request": handle, "status": status}
            closed.append(entry)
            for a in (q["from"], q["to"]):
                self._notice(a, dict(kind="closed", **entry), wake=True)
        return closed

    def advance(self, replies):
        if self.stop:
            raise RuntimeError("Game is over")
        start = self.t
        self.step += 1
        decisions = self._admit(replies)
        future = [
            self.limit,
            *(e.end for e in self.pending),
            *(due for due in self.sleep.values() if due is not None),
            *(q["expires"] for q in self.requests.values()),
        ]
        if self.unit == 1:
            future.append(start + 1)
        self.t = min(future)
        if self.t <= start:
            raise RuntimeError("Clock did not advance")
        done = sorted(
            (e for e in self.pending if e.end == self.t), key=lambda e: (e.slot != "work", e.actor)
        )
        self.pending = [e for e in self.pending if e.end > self.t]
        before = self.placed
        gifts, controls = {}, defaultdict(set)
        for event in done:
            if event.slot == "packet":
                self._packet(event, controls)
            else:
                self._work(event, gifts)
        for p in self.opened:
            if self.cards[p] == self.owner[p] and self.owner[p] >= 0:
                self.known[self.owner[p]].add(p)
        if self.placed > before:
            self.sleep.clear()
        for a, due in list(self.sleep.items()):
            if due is not None and due <= self.t:
                del self.sleep[a]
        if not self.loose:
            self.stop = "solved"
        elif self.t == self.limit:
            self.stop = "horizon"
        closed = self._settle(gifts, controls)
        if (
            not self.stop
            and len(self.sleep) == len(self.seats)
            and not self.pending
            and not self.requests
            and all(v is None for v in self.sleep.values())
        ):
            self.stop = "quiescent"
        return {
            "step": self.step,
            "start": start,
            "end": self.t,
            "decisions": decisions,
            "completed": [
                {"step": e.step, "actor": e.actor, "slot": e.slot, "status": e.status} for e in done
            ],
            "placed": self.placed,
            "cards": list(self.cards),
            "owners": list(self.owner),
            "groups": [list(g) for g in sorted(set(self.loose.values()))],
            "closed": closed,
            "stop": self.stop,
        }

    def summary(self):
        if not self.stop:
            raise RuntimeError("Cannot score an unfinished game")
        totals = {
            k: self.count[k]
            for k in ("decisions", "packets", "gifts", "delivered", "invalid", "conflicts", "inspections")
        }
        return dict(
            solved=self.stop == "solved",
            stop=self.stop,
            total=self.total,
            placed=self.placed,
            restricted=self.units(self.t if self.stop == "solved" else self.limit),
            elapsed=self.units(self.t),
            interrupted=len(self.pending),
            **totals,
        )
