"""A delivered reading needs a visible held face and an actual decision."""

import networkx as nx
import pytest

from swarm.v3 import analysis, run
from swarm.v3.engine import settings
from swarm.v3.puzzle import _deal


def contact_tree(n):
    # A synthetic contact tree. In the two-seat deal, actor 0 holds
    # pieces 2 and 3. Joining them conceals the only face on piece 2.
    edges = [(i, i + 1) for i in range(n - 2)] + [(5, n - 1)]
    contacts = {(i, j): (40, 50, 1, (10 * (i + j), 0, 0), (1, 0, 0)) for i, j in edges}
    sites = [(20000 * i, 0, 0) for i in range(n)]
    centers = [(20 * i, 0, 0) for i in range(n)]
    return _deal(0, sites, n, centers, [1] * n, contacts)


IDLE = {"kind": "idle"}
OPEN = {"work": IDLE, "packet": {"kind": "forward", "card": 2, "to": 0}}
RELAY = {"kind": "forward", "card": 2, "to": 1}
GIVE = {"kind": "give", "piece": 2, "to": 1}


@pytest.fixture
def exercise(tmp_path, monkeypatch):
    def play(moves, horizon, *, n=9, **rules):
        puzzle = contact_tree(n)
        graph = nx.complete_graph(puzzle.players)
        manifest = {
            "controller": "idle",
            "workers": 1,
            "rules": settings(17, horizon=horizon, **rules),
        }

        def script(policy, view, seed):
            return moves.get((view["step"], view["actor"]), {"work": IDLE})

        monkeypatch.setattr(run, "scripted", script)
        path = tmp_path / "game.sqlite"
        outcome = run.play(path, manifest, puzzle, graph)
        assert outcome["invalid"] == 0
        replay = run.play(path, manifest, puzzle, graph, verify=True, expected=outcome["seal"])
        assert replay == outcome
        return outcome

    return play


@pytest.mark.parametrize("horizon,expected", [(1, 0), (2, 1), (5, 1)])
def test_only_a_future_decision_counts_once(exercise, horizon, expected):
    result = exercise({(1, 1): OPEN}, horizon)
    assert result["timely"] == result["delivered"] == 1
    assert result["actionable"] == expected


def test_distinct_shards_count_once_even_with_many_visible_faces(exercise):
    another = {"work": IDLE, "packet": dict(OPEN["packet"], card=3)}
    result = exercise({(1, 1): OPEN, (2, 1): another}, 4)
    assert result["timely"] == result["actionable"] == 2


def test_no_credit_for_sealed_readings(exercise):
    result = exercise({(1, 1): OPEN}, 4, delivery="blank")
    assert result["packets"] == 1 and result["actionable"] == 0


def test_preopened_solo_records_are_excluded(exercise):
    assert exercise({}, 3, n=10)["actionable"] == 0


@pytest.mark.parametrize("horizon,expected", [(2, 0), (3, 1), (4, 1)])
def test_a_later_holder_can_qualify_a_remote_opening(exercise, horizon, expected):
    # At step two, the addressee has only the remote reading and the
    # new holder has only the shard. The two come together on step three.
    moves = {
        (1, 0): {"work": GIVE},
        (1, 1): OPEN,
        (2, 0): {"work": IDLE, "packet": RELAY},
        (3, 1): {"work": dict(GIVE, to=0), "packet": OPEN["packet"]},
    }
    result = exercise(moves, horizon)
    assert result["timely"] == 1
    assert result["actionable"] == expected


@pytest.mark.parametrize("horizon,expected", [(2, 0), (3, 1)])
def test_joined_piece_needs_an_exposed_face(exercise, horizon, expected):
    puzzle = contact_tree(9)
    source = puzzle.shard.index(2)
    moves = {
        (1, 0): {"work": {"kind": "join", "source": source, "target": puzzle.mate[source]}},
        (1, 1): OPEN,
        (2, 0): {"work": {"kind": "split", "piece": 2}},
    }
    result = exercise(moves, horizon)
    assert result["timely"] == 1
    assert result["actionable"] == expected


def test_delivered_during_movement_is_not_a_decision(exercise):
    moves = {(1, 0): {"work": dict(GIVE, piece=1)}, (1, 1): OPEN}
    result = exercise(moves, 1, clock="seconds")
    assert result["timely"] == result["interrupted"] == 1
    assert result["actionable"] == 0


def test_paired_secondary_counts_require_complete_measurements(exercise):
    sample = exercise({(1, 1): OPEN}, 2)
    rows = [dict(sample, block="a", cell=c) for c in analysis.CELLS]
    rows[-1].update(actionable=0, input_tokens=12, output_tokens=8)
    summary = analysis.report(rows, ["a"])
    traffic = ("actionable", "timely", "parallel", "forwarders", "senders")
    for key in (*traffic, "input_tokens", "output_tokens"):
        assert summary["cells"]["random6"]["observed_means"][key] == rows[-1][key]
        contrast = summary["descriptive_secondary"][key]["interaction"]
        assert contrast["estimate"] == rows[-1][key] - rows[0][key]
    del rows[0]["actionable"]
    secondary = analysis.report(rows, ["a"])["descriptive_secondary"]
    assert "actionable" not in secondary and "timely" in secondary
    rows[0]["actionable"] = -1
    with pytest.raises(ValueError, match="nonnegative"):
        analysis.report(rows, ["a"])
