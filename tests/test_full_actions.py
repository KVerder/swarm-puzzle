from collections import defaultdict

import numpy as np
import pytest

from swarm.full_actions import ACTIONS, SCHEMA, TableActions, pose_matrix


@pytest.fixture
def table():
    owner = {1: 0, 2: 0, 3: 1, 4: 2}
    geo, faces, poses = {}, {}, {}
    for shard in range(5):
        pose = np.eye(4)
        pose[:3, 3] = [shard * 0.02, 0.03, 0]
        geo[f"s{shard}_pose"] = pose
        geo[f"s{shard}_V"] = np.array([[0.0, 0.0, 0.0]])
        for j in range(2):
            faces[f"{shard}.{j}"] = {"normal": [0, 1, 0], "centroid_m": [0, 0, 0]}
        if shard:
            poses[shard] = [0.12 * shard, 0, 0.04, 0, 0, 0, 1]
    return TableActions(
        owner,
        {0},
        geo,
        faces,
        poses,
        {0: [0.5, 0, 0.15], 1: [0, 0.5, 0.15], 2: [-0.5, 0, 0.15]},
        {0: [1], 1: [0, 2], 2: [1]},
    )


def exercise(table, actor, action, truth=True, locks=()):
    held = [
        f
        for f in table.faces
        if table.owner.get(int(f.split(".")[0])) == actor and int(f.split(".")[0]) not in table.placed
    ]
    exposed = [f for f in table.faces if int(f.split(".")[0]) in table.placed]
    requests = []

    def verifier(kind, pair, agent):
        requests.append((kind, pair, agent))
        return truth

    e, result = table.plan(
        actor, action, held, exposed, set(locks), set(), [], verifier, bool(action.get("message"))
    )
    evidence, inbox = defaultdict(dict), defaultdict(list)
    result = table.complete(
        e, result, evidence, inbox, defaultdict(list), set(), lambda viewer, a, b: 0.71 + 0.01 * viewer
    )
    return e, result, inbox, requests


def test_both_transfer_directions_need_consent_and_graph_edge(table):
    assert "wait" not in SCHEMA["properties"]["action"]["enum"] == list(ACTIONS)
    with pytest.raises(ValueError, match="neighbour"):
        exercise(table, 0, {"action": "give", "source": "1", "neighbour": 2})
    q, _, _, _ = exercise(table, 0, {"action": "request_give", "source": "1", "neighbour": 1})
    assert table.owner[1] == 0
    with pytest.raises(ValueError, match="incoming"):
        exercise(table, 2, {"action": "accept_transfer", "request": q["request"]})
    _, _, inbox, _ = exercise(table, 1, {"action": "accept_transfer", "request": q["request"]})
    assert table.owner[1] == 1 and inbox[1][0]["received_shard"] == 1
    q, *_ = exercise(table, 0, {"action": "request_receive", "source": "1", "neighbour": 1})
    exercise(table, 1, {"action": "decline", "request": q["request"]})
    assert table.owner[1] == 1
    q, *_ = exercise(table, 0, {"action": "request_receive", "source": "1", "neighbour": 1})
    e, *_ = exercise(table, 1, {"action": "accept_transfer", "request": q["request"]})
    assert table.owner[1] == 0 and e["motion"]["duration"] > 0.2
    exercise(table, 0, {"action": "give", "source": "2", "neighbour": 1})
    assert table.owner[2] == 1


def test_other_agent_can_compare_and_pass_on_their_reading(table):
    q, *_ = exercise(
        table, 0, {"action": "request_compare", "source": "1.0", "target": "3.1", "neighbour": 1}
    )
    _, result, inbox, queries = exercise(table, 1, {"action": "accept_compare", "request": q["request"]})
    assert result == 0.72 and inbox[0][0]["reading"] == result and not queries
    assert not table.requests
    for face in ("2.0", "0.0"):
        e, result, _, queries = exercise(table, 0, {"action": "fit", "source": "1.1", "target": face})
        assert 0.2 == e["duration"] and result == 0.71 and not queries
    with pytest.raises(ValueError):
        exercise(table, 0, {"action": "wait"})


def test_verified_bench_group_moves_rigidly_and_can_be_split_or_placed(table):
    join = {"action": "join", "source": "1.0", "target": "2.1"}
    _, wrong, *_ = exercise(table, 0, join, truth=False)
    assert not wrong and table.group(1) == [1]
    e, _, _, requests = exercise(table, 0, join)
    assert requests == [("snap", ["1.0", "2.1"], 0)] and table.group(1) == [1, 2]
    assert e["duration"] > 0.2
    exercise(table, 0, {"action": "check", "source": "1.0", "target": "2.1"})
    exercise(table, 0, {"action": "split", "source": "2"})
    assert table.group(1) == [1]
    exercise(table, 0, join)
    rel = np.linalg.inv(pose_matrix(table.poses[1])) @ pose_matrix(table.poses[2])
    e, result, _, requests = exercise(table, 0, {"action": "snap", "source": "1.1", "target": "0.0"})
    assert result and requests == [("snap", ["1.1", "0.0"], 0)]
    assert table.placed == {0, 1, 2} and set(e["followers"]) == {"2"}
    assert np.allclose(np.linalg.inv(pose_matrix(table.poses[1])) @ pose_matrix(table.poses[2]), rel)
