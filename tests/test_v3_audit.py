"""Differential replay and falsification of both public and private evidence."""

from copy import deepcopy
from types import SimpleNamespace

import networkx as nx
import pytest

from swarm.v3.audit import AuditError, audit
from swarm.v3.engine import Game, settings
from swarm.v3.keys import priority, request_id


def line():
    """Anchors 0, 4, 8. Loose groups initially 1..3 at seat 0, 5..7 at seat 1."""
    return SimpleNamespace(
        n=9,
        players=2,
        anchors=(0, 4, 8),
        owner=(-1, 0, 0, 0, -1, 1, 1, 1, -1),
        files=(-1, 1, 1, 1, -1, 0, 0, 0, -1),
        shard=tuple(i for p in range(8) for i in (p, p + 1)),
        mate=tuple(i ^ 1 for i in range(16)),
        fine=tuple((300 + 10 * i, 80) for i in range(16)),
        inspect=lambda a, x, y: 851 + a if x ^ 1 == y else 600,
        centers=tuple((0.0, 0.0, 0.05 + i * 0.025) for i in range(9)),
        face_centers=tuple((0.0, 0.0, 0.0625 + (i // 2) * 0.025) for i in range(16)),
        normals=((0.0, 0.0, 1.0), (0.0, 0.0, -1.0)) * 8,
    )


class Trace:
    def __init__(self, script, puzzle=None, graph=None, seed=7, **cfg):
        self.p = puzzle or line()
        self.g = graph if graph is not None else nx.path_graph(self.p.players)
        self.cfg = settings(seed, **cfg)
        game = Game(self.p, self.g, self.cfg)
        self.views, self.replies, self.frames = {}, {}, []
        while not game.stop:
            step = game.step + 1
            views = self.views[step] = game.views()
            replies = {a: script(a, v) for a, v in views.items()}
            self.replies[step] = {a: {"reply": reply} for a, reply in replies.items()}
            self.frames.append(game.advance(replies))
        self.summary = game.summary()

    def check(self, *, private=True):
        journal = SimpleNamespace(views=self.views.get, responses=self.replies.get) if private else None
        audit(self.p, self.g, self.cfg, self.frames, self.summary, journal)


def pair(kind, x, y):
    return {"kind": kind, "source": x, "target": y}


def test_solve_on_deadline_after_joins_and_split():
    script = [
        (pair("join", 3, 2), pair("join", 11, 10)),
        (pair("join", 5, 4), pair("join", 13, 12)),
        ({"kind": "split", "piece": 2}, pair("snap", 9, 8)),
        (pair("snap", 1, 0), {"kind": "standby"}),
        (pair("snap", 3, 2), {"kind": "standby"}),
        (pair("snap", 5, 4), {"kind": "standby"}),
    ]
    t = Trace(lambda a, v: {"work": script[v["step"] - 1][a]}, horizon=6)
    assert t.frames[2]["groups"] == [[1], [2], [3]]
    assert t.summary["solved"] and t.summary["restricted"] == 6
    t.check()
    t.check(private=False)
    with pytest.raises(AuditError, match="groups"):
        t.frames[2]["groups"] = [[1, 3], [2]]
        t.check(private=False)


@pytest.mark.parametrize("delivery,opened", [("full", True), ("direct", True), ("blank", False)])
def test_simultaneous_gifts_requests_and_cards(delivery, opened):
    def script(a, v):
        if v["step"] == 1:
            return {
                "work": pair("join", 3 + 8 * a, 2 + 8 * a),
                "packet": {"kind": "request_piece", "to": 1 - a, "piece": 5 - 4 * a},
            }
        if v["step"] == 2:
            return {
                "work": {"kind": "give", "to": 1 - a, "piece": 2 + 4 * a},
                "packet": {"kind": "forward", "to": 1 - a, "card": 5 - 4 * a},
            }
        if v["step"] == 3:
            return {
                "work": {"kind": "idle"},
                "packet": {"kind": "forward", "to": 1 - a, "card": 1 + 4 * a},
            }
        return {"work": {"kind": "standby"}}

    t = Trace(script, delivery=delivery, horizon=8)
    assert t.summary["stop"] == "quiescent" and t.summary["restricted"] == 8
    assert [c["status"] for c in t.frames[1]["closed"]] == ["fulfilled", "fulfilled"]
    assert t.summary["gifts"] == 2 and t.summary["delivered"] == 2 * opened
    # Original addressees forward a second time. Only an opened card
    # reveals the reading to the later simultaneous shard and card holder.
    face = next(row for row in t.views[4][1]["held"] if row[0] == 1)
    assert (face[2] == face[3]) is opened
    t.check()
    t.frames[1]["closed"][0]["status"] = "expired"
    with pytest.raises(AuditError, match="closed"):
        t.check()


def test_reject_mutations_to_admission_telemetry_and_private_history():
    def script(a, v):
        if v["step"] == 1:
            return {"work": pair("snap", 1 + 8 * a, 0), "note": "one"}
        if v["step"] == 2:
            return {
                "work": pair("inspect", 3 + 8 * a, 15),
                "packet": {"kind": "text", "to": 1 - a, "text": "go"},
            }
        return {"work": {"kind": "browse", "page": 0}}

    t = Trace(script, horizon=4)
    winner = min(range(2), key=lambda a: priority(7, 0, a))
    assert t.summary["conflicts"] == 1
    assert t.views[2][1 - winner]["failed"] == []
    assert t.views[4][1]["history"]
    assert t.frames[3]["decisions"][0]["errors"] == ["work"]
    t.check()
    for case in (
        "loser",
        "cards",
        "clock",
        "evidence",
        "view",
        "note",
        "response",
        "spoof",
        "history",
        "summary",
        "drop",
        "duplicate",
    ):
        bad = deepcopy(t)
        if case == "loser":
            bad.frames[0]["decisions"][1 - winner]["status"] = "admitted"
        elif case == "cards":
            bad.frames[0]["cards"][1] = 0
        elif case == "clock":
            bad.frames[0]["end"] = True
        elif case == "evidence":
            bad.views[3][1]["inspected"][0][2] += 1
        elif case == "view":
            bad.views[1][0]["mate"] = [1, 0]
        elif case == "note":
            bad.views[2][0]["note"] = ""
        elif case == "response":
            bad.replies[2][0]["reply"]["work"] = {"kind": "idle"}
        elif case == "spoof":
            bad.views[3][0]["inbox"] = []
        elif case == "history":
            bad.views[4][1]["history"] = []
        elif case == "summary":
            bad.summary["solved"] = 0
        elif case == "drop":
            bad.frames.pop()
        elif case == "duplicate":
            bad.frames.append(bad.frames[-1])
        with pytest.raises(AuditError):
            bad.check()


def test_no_credit_for_motion_in_flight_but_independent_packets_arrive():
    def script(a, v):
        if v["step"] > 1:
            return {"work": {"kind": "standby"}}
        return {
            "work": pair("snap" if not a else "inspect", 1 + 8 * a, 8 * a),
            "packet": {"kind": "forward", "to": 1 - a, "card": 5 - 4 * a},
        }

    t = Trace(script, clock="seconds", horizon=1)
    assert t.summary["inspections"] == 1 and t.summary["interrupted"] == 1
    assert t.summary["delivered"] == 2 and t.summary["placed"] == 0
    assert t.frames[0]["end"] == 50_000 and t.frames[1]["end"] == 120_000
    t.check()
    d = t.frames[0]["decisions"][0]
    d["motion"]["phases"][0]["us"] += 1
    with pytest.raises(AuditError, match="motion"):
        t.check(private=False)
    d["motion"]["phases"][0]["us"] -= 1
    d["finish"] -= 1
    with pytest.raises(AuditError, match="finish"):
        t.check(private=False)


@pytest.mark.parametrize("clock", ["rounds", "seconds"])
def test_expiry_wakes_sleepers_and_malformed_slot_is_local(clock):
    def script(a, v):
        if a == 0 and v["step"] == 1:
            return {"work": {"kind": []}, "packet": {"kind": "request_piece", "to": 1}, "note": "bad\n"}
        return {"work": {"kind": "standby"}}

    t = Trace(script, clock=clock, horizon=10)
    t.check()
    settlement = [f for f in t.frames if f["closed"]]
    assert settlement[0]["closed"] == [{"request": request_id(7, 0, 0, 1), "status": "expired"}]
    assert settlement[0]["end"] == (4 if clock == "rounds" else 6_050_000)
    assert t.summary["invalid"] == 1 and t.summary["stop"] == "quiescent"
    assert set(t.views[len(t.frames)]) == {0, 1}
    t.frames[0]["decisions"][0]["errors"] = []
    with pytest.raises(AuditError, match="errors"):
        t.check()


def test_generated_differential_replay():
    """Set V3_AUDIT_TRACES=10000 for the long deterministic differential run."""
    import os
    from random import Random

    def choose(a, v):
        source = rng.choice(v["held"])[0] if v["held"] else False
        target = rng.choice(v["public"] + v["held"])[0]
        piece = rng.choice(rng.choice(v["groups"])) if v["groups"] else None
        card = rng.choice(v["cards"])["card"] if v["cards"] else False
        handle = rng.choice(v["requests"])["request"] if v["requests"] else "absent"
        work = rng.choice(
            [
                {"kind": "standby"},
                {"kind": "standby", "rounds": rng.randrange(1, 5)},
                {"kind": "idle"},
                {"kind": "browse", "page": 0},
                {"kind": "split", "piece": piece},
                pair("inspect", source, target),
                pair("join", source, target),
                pair("snap", source, target),
                pair("snap", source, rng.choice(v["public"])[0]),
                {"kind": "give", "to": 1 - a, "piece": piece},
                {"kind": "give", "to": 1 - a, "piece": piece},
                {"kind": {}},
                False,
            ]
        )
        packet = rng.choice(
            [
                {"kind": "none"},
                {"kind": "text", "to": 1 - a, "text": "ok"},
                {"kind": "forward", "card": card, "to": 1 - a},
                {"kind": "forward", "card": card, "to": 1 - a},
                {"kind": "request_piece", "to": 1 - a},
                {"kind": "request_piece", "to": 1 - a, "piece": rng.randrange(9)},
                {"kind": "withdraw", "request": handle},
                {"kind": "decline", "request": handle},
                {"kind": "decline", "request": []},
                [],
            ]
        )
        raw = {"work": work, "packet": packet, "note": rng.choice(["ready", "", None])}
        return rng.choice([raw] * 12 + [None, {}, dict(raw, bad=True)])

    for seed in range(int(os.getenv("V3_AUDIT_TRACES", "32"))):
        rng = Random(seed)
        p = line()
        owners = list(p.owner)
        loose = [i for i in range(p.n) if i not in p.anchors]
        rng.shuffle(loose)
        for i, x in enumerate(loose):
            owners[x] = i % 2
        p.owner = tuple(owners)
        p.files = tuple(1 - a if a >= 0 else -1 for a in owners)
        timed = seed % 20 == 0
        t = Trace(
            choose,
            p,
            seed=seed,
            clock="seconds" if timed else "rounds",
            horizon=1 if timed else rng.randint(2, 8),
            channel=rng.choice(["silent", "messages"] + ["full"] * 8),
            delivery=rng.choice(["full", "blank", "direct"]),
        )
        try:
            t.check()
        except AuditError as exc:
            raise AssertionError(f"differential mismatch at seed {seed}") from exc


def test_wrong_reservation_is_hidden_after_indirect_closure():
    # Seat 1 tries a wrong fit onto a second anchor contact of shard 1.
    # Seat 0 attaches that shard elsewhere before the wrong fit returns.
    p = line()
    p.shard += (4, 1)
    p.mate += (17, 16)
    p.fine += ((320, 40),) * 2
    p.face_centers += ((0.0, 0.0, 0.1125),) * 2
    p.normals += ((0.0, 0.0, 1.0), (0.0, 0.0, -1.0))

    def script(a, v):
        if v["step"] == 1:
            return {"work": pair("snap", 9, 16) if a else pair("snap", 1, 0)}
        return {"work": {"kind": "standby"}}

    t = Trace(script, p, clock="seconds", horizon=12)
    before = t.frames[0]["decisions"]
    assert before[0]["finish"] < before[1]["finish"]
    assert t.views[2][0]["placed"] == 1 and t.views[2][0]["reserved"] == []
    t.check()


def test_reserved_face_rejects_snap_and_allows_independent_measurement():
    def script(a, v):
        if not a:
            return {"work": pair("snap", 1, 0)}
        if v["step"] == 1:
            return {"work": {"kind": "idle"}}
        return {
            "work": pair("snap" if v["step"] == 2 else "inspect", 9, 0)
            if v["step"] < 4
            else {"kind": "standby"}
        }

    t = Trace(script, clock="seconds", horizon=1)
    assert t.views[2][1]["reserved"] == [0]
    assert t.summary["invalid"] == t.summary["inspections"] == 1
    t.check()
    t.views[2][1]["reserved"] = []
    with pytest.raises(AuditError, match="reserved"):
        t.check()


def test_independent_duration_check_catches_shared_planner_error(monkeypatch):
    # Corrupt the pose planner for *both* engine and replay. A checker merely
    # comparing their serialized trajectories would accept this bad instrument.
    from dataclasses import replace

    from swarm.v3.motion import Table

    plan = Table.plan

    def broken(*args, **kwargs):
        return replace(plan(*args, **kwargs), phases=(("observe", 120_001),))

    monkeypatch.setattr(Table, "plan", broken)
    t = Trace(
        lambda a, v: {
            "work": pair("inspect", 1 + 8 * a, 8 * a) if v["step"] == 1 else {"kind": "standby"}
        },
        clock="seconds",
        horizon=1,
    )
    with pytest.raises(AuditError, match="phase mismatch"):
        t.check()


@pytest.mark.parametrize("delivery", ["full", "direct"])
def test_opening_after_give_does_not_expose_remote_private_join(delivery):
    p = line()
    p.players = 3
    g = nx.Graph([(1, 2), (2, 0)])  # No direct path from initial custodian 1 to owner 0.

    def script(a, v):
        n = v["step"]
        work = {"kind": "idle"}
        packet = {"kind": "none"}
        if a == 0 and n <= 2:
            work = {"kind": "give", "to": 2, "piece": n}
        if a == 1 and n == 1:
            packet = {"kind": "forward", "to": 2, "card": 1}
        if a == 2 and n == 2:
            packet = {"kind": "forward", "to": 0, "card": 1}
        if a == 2 and n == 3:
            work = pair("join", 3, 2)
        return {"work": work, "packet": packet}

    t = Trace(script, p, g, delivery=delivery, horizon=4)
    assert t.frames[2]["groups"][0] == [1, 2]
    expected = [[f, 1, *p.fine[f]] for f in (1, 2)] if delivery == "full" else []
    assert t.views[3][0]["readings"] == t.views[4][0]["readings"] == expected
    t.check()
    t.views[4][0]["readings"] = [] if expected else [[1, 1, *p.fine[1]]]
    with pytest.raises(AuditError, match="readings"):
        t.check()
