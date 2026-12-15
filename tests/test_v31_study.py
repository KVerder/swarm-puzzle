"""Cross-arm and data-integrity checks independent of game outcome direction."""
import json

import numpy as np
import pytest

from feasibility.game import Card, draw, forward, match, play
from feasibility.networks import graph
from feasibility.study import CELLS, GRID, ROOT, gates, paired, score, summarize, work


@pytest.fixture(scope="module")
def fixture():
    return json.loads((ROOT / "fixtures/dev.jsonl").read_text().splitlines()[0])


def test_filter_preserves_noise_seats_and_physical_identity(fixture):
    d = draw(fixture, GRID)
    restricted = draw(fixture, GRID, min_area=10)
    for field in ("owner", "files", "priority", "required", "tools", "route"):
        assert np.array_equal(getattr(d, field), getattr(restricted, field))
    sides = {(a, b): i for i, (a, b) in enumerate(zip(d.shard, d.shard[d.mate]))}
    indices = [sides[a, b] for a, b in zip(restricted.shard, restricted.shard[restricted.mate])]
    assert len(indices) < len(sides)
    assert np.array_equal(d.fine[indices], restricted.fine)
    for order, filtered in zip(d.order, restricted.order):
        assert np.array_equal(order[np.isin(order, indices)], np.array(indices)[filtered])
    with pytest.raises(ValueError, match="disconnects"):
        draw(fixture, GRID, min_area=1e20)


def test_routing_priority_and_revisits():
    visited = frozenset((1, 2, 3))
    oldest = Card(1, 5, 2, visited)
    direct = Card(0, 1, 3, visited)
    order = np.arange(14)
    assert forward([oldest, direct], {1, 2, 4}, order) == (direct, 1)
    assert forward([oldest], {1, 2, 4}, order) == (oldest, 4)
    assert forward([oldest], {1, 2}, order) == (oldest, 1)


@pytest.mark.parametrize("policy", ["distance", "first", "careful"])
def test_failed_pairs_stay_excluded_and_no_default_when_exhausted(policy):
    values = np.log([[15., 42.], [15., 42.]])
    failed = np.array([[True, False], [True, True]])
    assert match(values, values, failed, policy) == (0, 1)
    assert match(values, values, np.ones_like(failed), policy) is None


def test_precontact_actions_and_masked_schedules(fixture):
    d = draw(fixture, GRID)
    g = graph(14, 6, "random", d.seed)
    runs = {}
    for arm in ("expert", "direct", "blank", "careful"):
        trace = []
        result = play(d, g, arm, trace)
        runs[arm] = trace
        r = score(result, trace, "random6", "revised", len(d.shard))
        assert r["available"] == result["events"][22]["useful"]
    assert work(runs["careful"]) == work(runs["blank"])
    for arm in ("expert", "direct"):
        for active, masked in zip(runs[arm], runs["blank"]):
            assert active["packets"] == masked["packets"]
        assert runs[arm][0] == runs["blank"][0]
    # A delivery at the first boundary is too late to change a first-round snap.
    assert any(b == d.owner[p] for _, p, b in runs["expert"][0]["packets"])


def test_relative_order_only_affects_ties():
    values = np.log([[15., 42.], [4., 4.]])
    target = np.log([[5., 4.]])
    for policy in ("distance", "careful"):
        assert match(values, target, np.zeros((2, 1), bool), policy) == (1, 0)
        assert match(values[::-1], target, np.zeros((2, 1), bool), policy) == (0, 0)


def test_summary_uses_independent_fractures_and_rejects_missing_cells():
    rows = []
    for seed in range(48):
        for arm in ("expert", "blank"):
            for cell in CELLS:
                solved = int((seed < 36 if arm == "expert" else seed < 12))
                rows.append(dict(seed=seed, arm=arm, cell=cell, solved=solved, solved18=0,
                                 solved36=1, restricted=24, placed=41+solved,
                                 claims=123, conflicts=1, delivered=40, available=22,
                                 arrived4=10, arrived12=32, packets=44, gifts=0, parallel=0,
                                 relay_empty=2, upgraded=0))
    result = summarize(rows, ("expert", "blank"))
    expected = paired([0] * 12 + [1] * 24 + [0] * 12)
    assert result["paired"]["expert-blank"] == expected
    assert expected["mean"] == .5 and expected["positive"] == 24
    result["arms"]["careful"] = result["arms"]["blank"].copy()
    assert all(gates(result).values())
    result["arms"]["careful"]["solved"] = 0
    assert not gates(result)["interior_silent"]
    for bad in (rows[:-1], rows + [rows[0]], rows[8:], [r for r in rows if r["arm"] == "blank"]):
        with pytest.raises(ValueError):
            summarize(bad, ("expert", "blank"))


def test_packet_blackout_leaves_work_free(fixture):
    from dataclasses import replace
    from feasibility.audit import audit
    from feasibility.game import N, ROUNDS
    d = draw(fixture, GRID)
    g = graph(N, 4, "random", d.seed)
    blackout = replace(d, send_slots=np.zeros((ROUNDS, N), dtype=bool))
    a, b = [], []
    result = play(blackout, g, "expert", a)
    play(d, g, "careful", b)
    assert result["packets"] == 0 and a == b
    audit(blackout, g, "expert", a, result)
