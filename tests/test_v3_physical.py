"""Adversarial microsecond-clock cases through Game's real reply boundary."""

from types import SimpleNamespace

import networkx as nx
import pytest

from swarm.v3.engine import Game, settings


def game(seed=0, horizon=20, players=2):
    # Six loose pieces, each with a different exposed mate on the three anchors.
    # Pair 0/1 attaches shard 3. Pair 6/7 attaches shard 6 independently.
    edges = (
        (3, 0),
        (4, 1),
        (5, 2),
        (6, 0),
        (7, 1),
        (8, 2),
        (3, 4),
        (4, 5),
        (6, 7),
        (7, 8),
        (0, 1),
        (1, 2),
    )
    centers = tuple(((i // 3) * 0.04, 0.0, 0.08 + (i % 3) * 0.04) for i in range(9))
    faces = tuple(
        tuple((x + y) / 2 for x, y in zip(centers[a], centers[b])) for a, b in edges for _ in range(2)
    )
    owner = (-1,) * 3 + tuple(i * players // 6 for i in range(6))
    puzzle = SimpleNamespace(
        players=players,
        n=9,
        centers=centers,
        face_centers=faces,
        owner=owner,
        files=tuple((a + 1) % players if a >= 0 else -1 for a in owner),
        shard=tuple(p for pair in edges for p in pair),
        mate=tuple(i ^ 1 for i in range(len(faces))),
        normals=((-1.0, 0.0, 0.0), (1.0, 0.0, 0.0)) * len(edges),
        fine=((18, 9),) * len(faces),
        inspect=lambda actor, x, y: 903,
    )
    return Game(puzzle, nx.complete_graph(players), settings(seed, clock="seconds", horizon=horizon))


SNAP = {"kind": "snap", "source": 0, "target": 1}
MISS = dict(SNAP, target=3)
GIVE = {"kind": "give", "piece": 3, "to": 1}
SLEEP = {"work": {"kind": "standby"}}
IDLE = {"work": {"kind": "idle"}}


def test_same_opening_deadline_counts_only_completed_measurement_and_packet():
    look, place = game(horizon=1), game(horizon=1)
    assert look.views() == place.views()
    for sim, kind in [(look, "inspect"), (place, "snap")]:
        hands, poses = sim.table.hands.copy(), sim.table.poses.copy()
        first = sim.advance(
            {
                0: {"work": dict(SNAP, kind=kind), "packet": {"kind": "forward", "card": 6, "to": 1}},
                1: SLEEP,
            }
        )
        assert first["end"] == 50_000
        assert set(sim.views()) == {1} and sim.cards[6] == 1 and 6 in sim.known[1]
        while not sim.stop:
            sim.advance({actor: SLEEP for actor in sim.views()})
        assert sim.placed == 0 and sim.summary()["delivered"] == 1
        assert sim.table.hands == hands and sim.table.poses == poses
    assert look.inspected[0] == {(0, 1): 903} and not place.inspected[0]
    assert look.summary()["interrupted"] == 0
    assert place.summary()["interrupted"] == 1 and place.t == 1_000_000
    assert look.summary()["restricted"] == place.summary()["restricted"] == 1


def test_in_flight_peer_cannot_observe_verdict_or_planned_return():
    correct, wrong = game(), game()
    for sim, work in [(correct, SNAP), (wrong, dict(SNAP, source=2))]:
        sim.advance({0: {"work": work, "packet": {"kind": "text", "text": "testing", "to": 1}}, 1: IDLE})
    assert set(correct.views()) == {1}
    assert correct.views() == wrong.views()
    for sim in (correct, wrong):
        sim.advance({1: SLEEP})
        assert sim.views() == {} and sim.placed == 0 and not any(sim.failed)
        sim.advance({})
    assert correct.t < wrong.t
    assert correct.placed == 1 and wrong.placed == 0
    assert wrong.views()[0]["failed"] == [[1, 2]]
    assert wrong.table.hands[0] == wrong.table.poses[4].center
    assert set(correct.views()) == {0, 1} and set(wrong.views()) == {0}


def test_parallel_independent_placements_cost_maximum_of_individual_times():
    left = {"work": SNAP}
    right = {"work": {"kind": "snap", "source": 6, "target": 7}}
    ends = []
    for replies in ({0: left, 1: SLEEP}, {0: SLEEP, 1: right}):
        sim = game()
        sim.advance(replies)
        assert sim.views() == {}
        sim.advance({})
        assert sim.placed == 1
        ends.append(sim.t)
    both = game()
    both.advance({1: right, 0: left})
    assert both.t == min(ends)
    while both.placed < 2:
        both.advance({a: SLEEP for a in both.views()})
    assert both.t == max(ends) and both.owner[3] == both.owner[6] == -1


def test_wrong_claimant_can_win_and_lock_until_return_without_muting_loser():
    sim = game(seed=0)  # Actor 1 wins this arbitration despite having the wrong face.
    sim.advance(
        {
            0: {"work": SNAP, "packet": {"kind": "text", "text": "ready", "to": 1}},
            1: {"work": dict(SNAP, source=6)},
        }
    )
    assert set(sim.views()) == {0} and sim.count["conflicts"] == 1
    assert any(r.get("status") == "conflict" for r in sim.views()[0]["inbox"])
    assert sim.views()[0]["reserved"] == [1]
    sim.advance({0: {"work": SNAP}})
    assert sim.count["invalid"] == 1 and sim.views()[0]["failed"] == []
    sim.advance({0: {"work": dict(SNAP, kind="inspect")}})
    assert sim.views()[0]["inspected"] == [[0, 1, 903]]
    sim.advance({0: SLEEP})
    sim.advance({})
    assert sim.views()[1]["failed"] == [[1, 6]]
    assert {"kind": "text", "from": 0, "text": "ready"} in sim.views()[1]["inbox"]
    sim.advance({1: dict(SLEEP, packet={"kind": "text", "text": "retry", "to": 0})})
    assert sim.views()[0]["reserved"] == []
    sim.advance({0: {"work": SNAP}})
    assert sim.placed == 1 and sim.count["conflicts"] == 1


def test_equal_time_gifts_do_not_preempt_receivers_longer_work():
    # The seeded layout reflects the two donors across the receiver's station.
    sim = game(seed=4, players=3)
    initial_hand = sim.table.hands[0]
    event = sim.advance(
        {
            2: {"work": {"kind": "give", "piece": 7, "to": 0}},
            1: {"work": {"kind": "give", "piece": 5, "to": 0}},
            0: {"work": MISS},
        }
    )
    assert {row["actor"] for row in event["completed"]} == {1, 2}
    assert sim.owner[5] == sim.owner[7] == 0
    assert sim.table.poses[5].center != sim.table.poses[7].center
    assert sim.table.hands[0] == initial_hand and set(sim.views()) == {1, 2}
    sim.advance({1: SLEEP, 2: SLEEP})
    sim.advance({})
    receipt = sim.views()[0]
    assert receipt["failed"] == [[0, 3]]
    assert sorted(receipt["groups"]) == [[3], [4], [5], [7]]
    assert sorted(r["from"] for r in receipt["inbox"] if r["kind"] == "received") == [1, 2]


@pytest.mark.parametrize("work", [GIVE, SNAP])
def test_arrival_during_standby_acknowledgement_cannot_be_slept_through(work):
    sim = game()
    row = sim.advance({0: {"work": work}, 1: IDLE})
    finish = next(d["finish"] for d in row["decisions"] if d["actor"] == 0)
    while sim.t + sim.tick < finish:
        sim.advance({1: IDLE})
    # Actor 1 subscribes to changes just before actor 0 finishes.
    assert sim.t < finish < sim.t + sim.tick
    sim.advance({1: SLEEP})
    assert sim.t == finish and set(sim.views()) == {0}
    sim.advance({0: SLEEP})
    assert set(sim.views()) == {1}
    v = sim.views()[1]
    assert [3] in v["groups"] if work == GIVE else 3 in v["attached"]


@pytest.mark.parametrize("bad", ["work", "packet"])
def test_invalid_slot_preserves_valid_parallel_action(bad):
    sim = game()
    reply = {"work": SNAP, "packet": {"kind": "text", "text": "done", "to": 1}}
    reply[bad] = {"kind": ["malformed"]}
    sim.advance({0: reply, 1: SLEEP})
    if bad == "work":
        assert sim.placed == 0 and sim.count["packets"] == 1
        assert {"kind": "text", "from": 0, "text": "done"} in sim.views()[1]["inbox"]
    else:
        sim.advance({})
        assert sim.placed == 1 and sim.count["packets"] == 0
    assert {
        "kind": "invalid",
        "slots": [bad],
        "reasons": {bad: f"invalid {bad} command"},
    } in sim.views()[0]["inbox"]
