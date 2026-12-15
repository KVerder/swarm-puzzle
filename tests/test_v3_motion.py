"""The timing model uses positions, independent actuator clocks and no policy delay."""

import json
import math
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from swarm.v3.motion import Pose, Table


@pytest.fixture
def puzzle():
    # Pairs (0,1), (2,3), (4,5). Shard 0 is anchored. Shards 1 and 2 can
    # join on bench zero. Each assembled origin is 50 mm from the next.
    return SimpleNamespace(
        centers=tuple((0.0, 0.0, z * 0.05) for z in range(1, 6)),
        shard=(0, 1, 1, 2, 0, 3),
        face_centers=((0.0, 0.0, 0.075),) * 2 + ((0.0, 0.0, 0.125),) * 4,
        normals=((0.0, 0.0, 1.0), (0.0, 0.0, -1.0)) * 3,
        owner=(-1, 0, 0, 1, 2),
        players=3,
    )


SNAP = {"kind": "snap", "source": 1, "target": 0}
JOIN = {"kind": "join", "source": 3, "target": 2}


def test_seeded_seating_changes_by_block_only(puzzle):
    a = Table.from_puzzle(puzzle, 123)
    b = Table.from_puzzle(puzzle, 123)
    c = Table.from_puzzle(puzzle, 124)
    assert a.poses == b.poses and a.hands == b.hands
    assert a.poses[0] == c.poses[0]
    assert a.poses[1:] != c.poses[1:]
    assert a.plan(0, SNAP, [1]) == b.plan(0, SNAP, [1])
    record = a.plan(0, SNAP, [1]).to_dict()
    assert json.loads(json.dumps(record, allow_nan=False)) == record


def test_inspection_read_only_and_interruption_has_no_effect(puzzle):
    table = Table.from_puzzle(puzzle, 45)
    hands, poses = table.hands.copy(), table.poses.copy()
    look = table.plan(0, dict(SNAP, kind="inspect"), [1])
    place = table.plan(0, SNAP, [1])
    assert look.duration_us == 120_000 < place.duration_us
    assert not look.path and not look.poses
    assert table.hands == hands and table.poses == poses
    table.commit(look)
    assert table.hands == hands and table.poses == poses
    with pytest.raises(ValueError, match="stale"):
        table.commit(place)
    assert table.plan(0, SNAP, [1]).duration_us == place.duration_us


def leg(a, b, angle=0):
    """Compute physical time independently from the configured speed limits."""
    length = math.dist(a, b)
    if max(length, angle) <= 1e-9:
        return 0
    return math.ceil(
        1e6 * max(0.05, length * 1.875 / 1.2, math.sqrt(5.774 * length / 10), angle * 1.875 / 12)
    )


def test_time_recomputed_from_waypoints_and_zero_decision_charge(puzzle):
    table = Table.from_puzzle(puzzle, 999)
    plan = table.plan(0, SNAP, [1])
    source, lift, over, approach, destination = plan.path
    carry = (
        leg(source, lift)
        + leg(lift, over, plan.angle_rad)
        + leg(over, approach)
        + leg(approach, destination)
    )
    reach = leg(table.hands[0], source)
    assert dict(plan.phases) == {
        "reach": reach,
        "pickup": 300_000,
        "carry": carry,
        "test": 200_000,
        "release": 200_000,
    }
    assert type(plan.duration_us) is int
    assert plan.duration_us == reach + carry + 700_000
    table.commit(plan)
    assert table.hands[0] == pytest.approx(puzzle.centers[1])
    assert table.poses[1].center == pytest.approx(puzzle.centers[1])
    follow = table.plan(0, dict(SNAP, source=3, target=2), [2])
    assert follow.start_hand == plan.end_hand


@pytest.mark.parametrize("target", [0, 4])
@pytest.mark.parametrize("normal", [(0.0, 0.0, -1.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)])
def test_wrong_fit_returns_to_source(puzzle, target, normal):
    # Include both parallel degeneracies of the normal alignment.
    puzzle.normals = (*puzzle.normals[:3], normal, *puzzle.normals[4:])
    table = Table.from_puzzle(puzzle, 1234)
    before = table.poses.copy()
    miss = table.plan(0, dict(SNAP, source=3, target=target), [2], success=False)
    assert dict(miss.phases)["return"] == dict(miss.phases)["carry"] > 0
    assert miss.duration_us > 0 and math.isfinite(miss.angle_rad)
    assert not miss.poses
    table.commit(miss)
    assert table.poses == before and table.hands[0] == before[2].center


def test_join_give_and_snap_move_rigid_group_from_nonroot(puzzle):
    table = Table.from_puzzle(puzzle, 2026)
    second = table.poses[1]
    table.commit(table.plan(0, JOIN, [2]))
    offset = np.subtract(puzzle.centers[2], puzzle.centers[1])
    expected = second.center + Rotation.from_quat(second.quat).apply(offset)
    assert table.poses[2].center == pytest.approx(expected)
    before = table.hands[1]
    table.commit(table.plan(0, {"kind": "give", "piece": 2, "to": 1}, [1, 2]))
    assert table.hands[1] == before
    assert np.subtract(table.poses[2].center, table.poses[1].center) == pytest.approx(
        np.subtract(expected, second.center)
    )
    table.commit(table.plan(1, SNAP, [2, 1]))
    for piece in (1, 2):
        assert table.poses[piece].center == pytest.approx(puzzle.centers[piece])
        assert Rotation.from_quat(table.poses[piece].quat).magnitude() < 1e-12


def test_concurrent_gifts_have_distinct_pads_and_no_recipient_lock(puzzle):
    a, b = (Table.from_puzzle(puzzle, 81) for _ in range(2))
    moves = [
        a.plan(0, SNAP, [1]),
        a.plan(1, {"kind": "give", "piece": 3, "to": 0}, [3]),
        a.plan(2, {"kind": "give", "piece": 4, "to": 0}, [4]),
    ]
    assert len({m.end_hand for m in moves}) == len(moves)
    for move in moves:
        a.commit(move)
    for move in reversed(moves):
        b.commit(move)
    assert a.poses == b.poses and a.hands == b.hands
    assert a.hands[0] == moves[0].end_hand


def test_split_displaces_only_named_piece(puzzle):
    table = Table.from_puzzle(puzzle, 42)
    table.commit(table.plan(0, JOIN, [2]))
    before = table.poses.copy()
    split = {"kind": "split", "piece": 1}
    with pytest.raises(ValueError, match="wrong moving group"):
        table.plan(0, split, [1, 2])
    table.commit(table.plan(0, split, [1]))
    assert table.poses[1] != before[1]
    assert table.poses[2:] == before[2:]


def test_distance_becomes_additional_simulated_cost(puzzle):
    table = Table.from_puzzle(puzzle, 12)
    table.poses[1] = Pose((0.1, 0.0, 0.1), (0.0, 0.0, 0.0, 1.0))
    near = table.plan(0, SNAP, [1])
    table.poses[1] = Pose((0.9, 0.0, 0.1), (0.0, 0.0, 0.0, 1.0))
    far = table.plan(0, SNAP, [1])
    # Only the path after pickup enters the carry cost.
    assert dict(far.phases)["carry"] > dict(near.phases)["carry"]
