import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.audit_logical_trials import audit


def test_wrong_snap_leaves_shard_available_and_missing_fit_coverage_is_reported(tmp_path):
    wrong = {"kind": "snap", "pair": ["1.0", "0.1"], "start": 0, "end": 3, "duration": 3}
    correct = {"kind": "snap", "pair": ["1.0", "0.0"], "start": 3, "end": 6, "duration": 3}
    rows = [
        {"type": "header", "anchors": [0]},
        {"type": "scheduled", **wrong},
        {"type": "completed", **wrong, "result": False},
        {"type": "scheduled", **correct},
        {"type": "completed", **correct, "result": True},
        {"type": "final", "correct": 1},
    ]
    trial = tmp_path / "trial-01.jsonl"
    trial.write_text("".join(json.dumps(row) + "\n" for row in rows))
    result = audit(tmp_path)
    assert result["snap_attempts"] == 2
    assert result["snap_error_rate"] == 0.5
    assert result["fit_attempts"] == 0
    assert any("No exploratory fits" in warning for warning in result["warnings"])

    rows[-1]["correct"] = 2
    trial.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(ValueError, match="terminal placement count"):
        audit(tmp_path)


def test_verifier_returns_only_exact_boolean_for_requested_snap(tmp_path):
    path = tmp_path / "synthetic-map.json"
    path.write_text("[[1, 0, 2, 0]]")
    test_pairs = [("snap", "2.0"), ("snap", "3.0")]
    rows = [
        {"action": action, "pair": ["1.0", target], "agent": 0, "trial": 0} for action, target in test_pairs
    ]
    script = Path(__file__).resolve().parents[1] / "scripts" / "logical_pilot.py"
    completed = subprocess.run(
        [sys.executable, str(script), "verify", str(path)],
        check=True,
        input="".join(json.dumps(row) + "\n" for row in rows),
        text=True,
        capture_output=True,
    )
    correct, wrong = map(json.loads, completed.stdout.splitlines())
    assert correct is True and wrong is False


def test_live_trial_recovers_from_false_snap_and_waits_for_motion(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import io
    import time

    import numpy as np

    from scripts import logical_pilot

    descriptor = {
        "area_cm2": 1,
        "perimeter_cm": 1,
        "radius_quartiles_cm": [1, 1, 1],
        "spread_cm": [1, 1],
        "normal": [0, 1, 0],
        "centroid_m": [0, 0, 0],
    }
    public = {"anchors": [0], "shards": 2, "faces": {f: descriptor for f in ("0.0", "0.1", "1.0")}}
    geometry = {"s0_pose": np.eye(4), "s1_pose": np.eye(4), "s1_V": np.array([[0.0, 0.0, 0.0]])}
    requested = iter([("snap", "0.1"), ("fit", "0.0"), ("snap", "0.0")])

    def choose(host, observation, timeout):
        action, target = next(requested)
        assert "options" not in observation
        assert [row[0] for row in observation["held"]] == ["1.0"]
        assert [row[0] for row in observation["on_vase"]] == ["0.0", "0.1"]
        assert all(len(row) == 3 for row in observation["held"] + observation["on_vase"])
        return {"action": action, "source": "1.0", "target": target, "message": ""}

    monkeypatch.setattr(logical_pilot, "ask", choose)
    private = tmp_path / "synthetic-map.json"
    private.write_text("[[0, 0, 1, 0]]")
    log = io.StringIO()
    with subprocess.Popen(
        [sys.executable, logical_pilot.__file__, "verify", str(private)],
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as verifier:
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                score = logical_pilot.trial(
                    public, geometry, verifier, "", 0, 1, 4, pool, log, time.monotonic() + 10
                )
        finally:
            verifier.stdin.close()

    events = [row for row in map(json.loads, log.getvalue().splitlines()) if row["type"] == "completed"]
    missed, fit, placed = events
    assert score["stop"] == "solved"
    assert missed["result"] is False and placed["result"] is True
    assert 0.9 <= fit["result"] <= 1
    assert fit["start"] == missed["end"] and placed["start"] == fit["end"]
    assert fit["duration"] == 0.20
    for snap in (missed, placed):
        assert snap["duration"] > fit["duration"]
        assert snap["duration"] == pytest.approx(
            sum(segment["duration"] for segment in snap["motion"]["segments"])
        )
    assert missed["motion"]["segments"][-1]["points"] == missed["motion"]["segments"][1]["points"]


def test_noisy_reading_can_change_threshold_without_access_to_exact_verifier():
    from scripts.logical_pilot import fit_reading

    def face(area):
        return {"area_cm2": area, "perimeter_cm": 1, "radius_quartiles_cm": [1, 1, 1], "spread_cm": [1, 1]}

    descriptors = {"1.0": face(1), "2.0": face(0.8)}
    readings = [fit_reading(descriptors, seed, 0, "1.0", "2.0") for seed in range(30)]
    assert all(clean > 0.8 and abs(clean - noisy) <= 0.10005 for clean, noisy in readings)
    assert min(noisy for _, noisy in readings) < 0.8 < max(noisy for _, noisy in readings)
    assert fit_reading(descriptors, 0, 0, "2.0", "1.0") == readings[0]


def test_only_agent_named_pairs_can_reach_verifier_and_fits_are_optional(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import io
    import time
    import numpy as np
    from scripts import logical_pilot as pilot

    descriptor = {
        "area_cm2": 1,
        "perimeter_cm": 1,
        "radius_quartiles_cm": [1, 1, 1],
        "spread_cm": [1, 1],
        "normal": [0, 1, 0],
        "centroid_m": [0, 0, 0],
    }
    public = {"anchors": [0], "shards": 2, "faces": {f: descriptor for f in ("0.0", "1.0", "1.1")}}
    poses = {"s0_pose": np.eye(4), "s1_pose": np.eye(4), "s1_V": np.zeros((1, 3))}
    # A legacy choice index, a reversed placement, and a wait must never start a placement.
    replies = iter(
        [
            {"choice": 0},
            {"action": "snap", "source": "0.0", "target": "1.0"},
            {"action": "wait", "source": "", "target": ""},
        ]
    )
    monkeypatch.setattr(pilot, "ask", lambda *args: next(replies))
    monkeypatch.setattr(pilot, "difference", lambda *args: pytest.fail("unrequested comparison"))
    stream = io.StringIO()
    with ThreadPoolExecutor(1) as pool:
        pilot.trial(public, poses, None, "", 0, 1, 3, pool, stream, time.monotonic() + 20)
    events = [json.loads(l) for l in stream.getvalue().splitlines()]
    assert sum(r["type"] == "rejected" for r in events) == 2
    assert [r["kind"] for r in events if r["type"] == "scheduled"] == ["wait"]


def test_geometric_contact_closes_both_faces_without_touching_another_shard():
    from swarm.engine import touching_faces

    contacts = touching_faces(
        [(1, 0), (2, 1), (3, 0)],
        [[0, 0, 0], [0, 0, 0.0001], [1, 0, 0]],
        [[0, 0, 1], [0, 0, -1], [0, 0, -1]],
        0.0005,
    )
    assert contacts == {(1, 0): [(2, 1)], (2, 1): [(1, 0)]}


def test_independent_policy_changes_action_on_noisy_measurement(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import io
    import time
    import numpy as np
    from scripts import logical_pilot as pilot

    face = {
        "area_cm2": 1,
        "perimeter_cm": 1,
        "radius_quartiles_cm": [1, 1, 1],
        "spread_cm": [1, 1],
        "normal": [0, 1, 0],
        "centroid_m": [0, 0, 0],
    }
    public = {"anchors": [0], "shards": 2, "faces": {"0.0": face, "1.0": {**face, "area_cm2": 0.8}}}
    geometry = {"s0_pose": np.eye(4), "s1_pose": np.eye(4), "s1_V": np.zeros((1, 3))}
    from types import SimpleNamespace

    verifier = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO("false\n" * 10))

    def agent(host, observation, timeout):
        source, target = observation["held"][0][0], observation["on_vase"][0][0]
        readings = observation["own_fit_readings"]
        action = "fit" if not readings else ("snap" if readings[0][2] >= 0.8 else "wait")
        return {"action": action, "source": source, "target": target, "message": ""}

    monkeypatch.setattr(pilot, "ask", agent)
    outcomes = set()
    with ThreadPoolExecutor(1) as pool:
        for seed in range(10):
            stream = io.StringIO()
            pilot.trial(public, geometry, verifier, "", seed, 1, 2, pool, stream, time.monotonic() + 10)
            events = [json.loads(l) for l in stream.getvalue().splitlines()]
            (measurement,) = [r for r in events if r["type"] == "measurement"]
            actions = [r["kind"] for r in events if r["type"] == "scheduled"]
            assert actions[0] == "fit"
            assert measurement["clean"] > 0.8
            assert actions[1] == ("snap" if measurement["noisy"] >= 0.8 else "wait")
            outcomes.add(actions[1])
    assert outcomes == {"snap", "wait"}


def test_uncapped_wall_stop_drains_inflight_fit_and_allows_more_than_twelve(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import io
    from types import SimpleNamespace
    import numpy as np
    from scripts import logical_pilot as pilot

    desc = {
        "area_cm2": 1,
        "perimeter_cm": 1,
        "radius_quartiles_cm": [1, 1, 1],
        "spread_cm": [1, 1],
        "normal": [0, 1, 0],
        "centroid_m": [0, 0, 0],
    }
    public = {"anchors": [0], "shards": 2, "faces": {"0.0": desc, "1.0": desc}}
    geometry = {"s0_pose": np.eye(4), "s1_pose": np.eye(4), "s1_V": np.zeros((1, 3))}
    requests = []

    def act(host, obs, timeout):
        assert "turns_including_this_one" not in obs
        requests.append(obs)
        return {"action": "fit", "source": "1.0", "target": "0.0"}

    monkeypatch.setattr(pilot, "ask", act)
    monkeypatch.setattr(pilot, "time", SimpleNamespace(monotonic=lambda: float(len(requests))))
    log = io.StringIO()
    with ThreadPoolExecutor(1) as pool:
        score = pilot.trial(
            public, geometry, None, "", 0, 1, None, pool, log, 15, manifest={"full_actions": True}
        )
    events = list(map(json.loads, log.getvalue().splitlines()))
    assert score["stop"] == "wall_deadline" and score["decisions"] == 15
    assert len([r for r in events if r["type"] == "completed" and r["kind"] == "fit"]) == 15
    assert [r["decisions"] for r in events if r["type"] == "admission_closed"] == [15]


@pytest.mark.parametrize(("seconds", "frames", "speed"), [
    (0, 1, 1), (0.003, 1, 1), (7.395751, 444, 1),
    (30, 1800, 1), (30.01, 1800, 30.01 / 30), (600, 1800, 20),
])
def test_replay_uses_real_time_up_to_the_duration_cap(seconds, frames, speed):
    import numpy as np
    from scripts.render_logical_trial import playback_clock

    times, actual_speed = playback_clock(seconds, 60)
    assert len(times) == frames
    assert actual_speed == speed
    np.testing.assert_allclose(times[:-1], np.arange(frames - 1) * speed / 60)
    assert times[-1] == seconds


def test_remote_fit_replay_marks_faces_and_delays_reading_without_moving_shards():
    import numpy as np
    from scripts.render_logical_trial import snapshots

    header = {
        "poses": {"0": [0, 0, 0, 0, 0, 0, 1], "1": [1, 0, 0, 0, 0, 0, 1]},
        "hands": {"0": [1, 0, 1]},
        "trial": 1,
    }
    event = {
        "type": "completed",
        "start": 0,
        "end": 0.2,
        "agent": 0,
        "kind": "fit",
        "pair": ["1.0", "0.0"],
        "result": 0.955,
    }
    final = {"elapsed_sim_seconds": 0.2, "total": 1, "wall_seconds": 1.0}
    frames = snapshots(header, [event], final, 3, 1.0, 1.0)
    assert frames[0]["comparing"] == [(0, ["1.0", "0.0"])]
    assert not any("0.955" in line for line in frames[0]["lines"])
    assert frames[-1]["comparing"] == []
    assert any("0.955" in line for line in frames[-1]["lines"])
    np.testing.assert_equal(frames[0]["poses"], frames[-1]["poses"])


def test_natural_reflection_preserves_the_response_and_archived_profile(monkeypatch):
    import io
    import json
    from scripts import paired_trials

    body = "I will describe the available edge to a neighbour and use independent evidence. " * 9

    def response(*args, **kwargs):
        return io.BytesIO(json.dumps({"message": {"content": body}}).encode())

    monkeypatch.setattr(paired_trials, "urlopen", response)
    current = paired_trials.reflect(
        "http://localhost", 0, "", {}, [], "after", True, True, natural_summary=True
    )
    archived = paired_trials.reflect(
        "http://localhost", 0, "", {}, [], "after", True, True, natural_summary=False
    )
    assert current["request"]["options"]["num_predict"] == -1 and current["strategy"] == body
    assert archived["request"]["options"]["num_predict"] == 65 and archived["strategy"] == body[:600]


def test_complementary_outline_needs_opposed_normals_and_handles_local_frames():
    import numpy as np
    from scipy.spatial.transform import Rotation
    from swarm.fit import boundary_score, outline_handedness

    corner = np.array([[0., 0., 0.], [.06, 0., 0.], [.013, .035, 0.]])
    corner -= corner.mean(axis=0)
    sample = np.concatenate([p + (q-p)*np.linspace(0,1,16,endpoint=False)[:,None]
                             for p,q in zip(corner, np.roll(corner,-1,axis=0))])
    geometry, faces = {}, {}
    for i, sign in enumerate((1, -1, 1)):
        rot = Rotation.from_rotvec([.7*i, -.5*i, .2*i])
        centre = np.array([i, 2*i, -i]) * .03
        edges = rot.apply(corner) + centre
        geometry[f"s{i}_f0_seg0"] = edges
        geometry[f"s{i}_f0_seg1"] = np.roll(edges, -1, axis=0)
        faces[f"{i}.0"] = dict(normal=rot.apply([0., 0., sign]), trace_cm=100*rot.apply(sample),
                                centroid_m=centre, area_cm2=10.5)
    genuine = boundary_score(faces, geometry, "0.0", "1.0")
    copy = boundary_score(faces, geometry, "0.0", "2.0")
    assert genuine - .1 > .8 and copy + .1 < .8
    assert outline_handedness(faces["0.0"]) == -outline_handedness(faces["1.0"])
    assert outline_handedness(faces["0.0"]) == outline_handedness(faces["2.0"])


def test_message_token_cap_and_event_identity():
    from swarm.assembly_protocol import message_tokens, MESSAGE_LIMIT
    from swarm.events import admit, completed_actions
    assert message_tokens(" ".join(["glass"]*65)) == MESSAGE_LIMIT
    assert message_tokens(" ".join(["glass"]*66)) == MESSAGE_LIMIT+1
    h = {"manifest": {"assembly_revision": 2}}
    e = admit(dict(kind="message", agent=0, start=0., end=.05, recipients=[1]), 0, "a")
    rows = [dict(type="decision", decision_id="a", agent=0), dict(type="scheduled", **e),
            dict(type="completed", **e)]
    assert completed_actions(h, rows) == [rows[-1]]
    rows[-1]["recipients"] = [2]
    with pytest.raises(ValueError, match="differs"):
        completed_actions(h, rows)


def test_digital_relay_requires_a_choice_per_hop_and_oversize_text_preserves_fit(monkeypatch):
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor
    import io
    import time
    import numpy as np
    from scripts import logical_pilot as pilot
    from swarm.events import completed_actions

    geo, faces = {}, {}
    corners = np.array([[0, 0, 0], [.01, 0, 0], [0, .02, 0]])
    for i in range(4):
        geo[f"s{i}_pose"] = np.eye(4)
        geo[f"s{i}_V"] = corners
        geo[f"s{i}_f0_seg0"] = corners
        geo[f"s{i}_f0_seg1"] = np.roll(corners, -1, axis=0)
        faces[f"{i}.0"] = dict(trace_cm=(corners * 100).tolist(), centroid_m=[0,0,0],
                               normal=[0,0,1], area_cm2=1., perimeter_cm=5.)
    turns = Counter()
    def decide(host, obs, timeout):
        agent = obs["agent"]
        turns[agent] += 1
        assert obs["group_size"] == 3
        if turns[agent] == 1:
            assert obs["simulated_seconds"] == 0.
            return {"action": "message", "to": str(1 if agent != 1 else 0),
                    "message": "Pass this along" if agent == 0 else "Ready"}
        if turns[agent] == 2 and agent == 1:
            msg = next(m for m in obs["recent_events"] if m.get("text") == "Pass this along")
            return {"action":"message","message":"Pass this along","to":"2","relay_of":msg["message_id"]}
        if turns[agent] == 2 and agent == 0:
            return {"action":"fit", "source":obs["held"][0][0], "target":"0.0",
                    "message":" ".join(["glass"]*66), "note":"x"*900}
        return {"action":"message","message":"Ready"}
    monkeypatch.setattr(pilot, "ask", decide)
    stream = io.StringIO()
    with ThreadPoolExecutor(3) as pool:
        pilot.trial(dict(anchors=[0], shards=4, faces=faces), geo, None, "", 0, 3, 3, pool, stream,
                    time.monotonic()+20,
                    manifest=dict(full_actions=True,motion_revision=3,assembly_revision=2,request_revision=2,
                                  graph_edges=[[0,1],[1,2]]))
    rows = list(map(json.loads, stream.getvalue().splitlines()))
    completed = completed_actions(rows[0], rows)
    tagged = [r for r in completed if r.get("text") == "Pass this along"]
    assert [(r["agent"], r["recipients"]) for r in tagged] == [(0,[1]),(1,[2])]
    assert tagged[1]["relay_of"] == tagged[0]["event_id"]
    assert any(r["type"] == "message_rejected" and r["tokens"] == 66 for r in rows)
    assert any(r["kind"] == "fit" and r["agent"] == 0 for r in completed)
    assert any(r["observation"].get("note") == "x"*900 for r in rows if r["type"] == "decision")


def test_private_skill_preserves_authored_text_and_each_agents_history(tmp_path, monkeypatch):
    import io
    from scripts import paired_trials
    from swarm.skill_notes import record_skill, skill_path
    authored = "Inspect both faces. Use 0.82 as a cue. " * 30
    def complete(req, timeout):
        body = json.loads(req.data)
        assert body["options"]["num_predict"] == -1
        assert "one compact" not in body["messages"][0]["content"]
        return io.StringIO(json.dumps({"message":{"content":authored}}))
    monkeypatch.setattr(paired_trials, "urlopen", complete)
    plan = paired_trials.reflect("http://test.invalid", 0, "", {}, [], "before", True, True, True)
    assert plan["strategy"] == authored
    group = tmp_path / "strategy"
    first = record_skill(group, 0, 1, authored, "Return a reading to the requester.")
    second = record_skill(group, 0, 2, "Try this again.", "Show the complementary side.")
    record_skill(group, 1, 1, "Ask agent 0", "Use relays")
    assert second.startswith(first) and skill_path(group, 0).read_text() == second
    assert authored not in skill_path(group, 1).read_text()
