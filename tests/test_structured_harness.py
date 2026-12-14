import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import logical_pilot as pilot
from swarm.asset import save_puzzle
from swarm.events import completed_actions


def test_closed_commands_and_typed_receipts_through_trial(pz16, tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    save_puzzle(pz16, assets)
    public_path = tmp_path / "public.json"
    pilot.prepare(assets, tmp_path / "answer.json", public_path)
    with np.load(assets / "puzzle.npz") as z:
        geo = {k:z[k] for k in z.files if k.endswith(("_pose","_V","_seg0","_seg1"))}

    def choose(host, obs, timeout):
        actor = obs["agent"]
        turn = obs["action_history"]["turns"] + 1
        if actor == 0:
            if turn == 1:
                return {"action":"request_compare", "neighbour":1, "source":obs["held"][0][0]}
            # Out-of-contract text must never trigger an outbound message or a snap.
            return {"action":"snap", "source":obs["held"][0][0], "target":obs["on_vase"][0][0],
                    "message":"undeliverable payload"}
        if turn == 1:
            return {"action":"message","to":0,"message":"Ready to compare."}
        if obs["requests"]:
            return {"action":"accept_compare","request":obs["requests"][0]["request"],
                    "target":obs["on_vase"][0][0]}
        return {"action":"inspect_edges","source":obs["held"][0][0],"target":obs["on_vase"][0][0]}

    monkeypatch.setattr(pilot, "ask", choose)
    verifier = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO())
    group = {"graph_edges":[[0,1]], "group_size":2, "full_actions":True, "motion_revision":3,
             "assembly_revision":2, "request_revision":2, "action_history_revision":1,
             "inventory_visibility":"communicated", "inspection_action":"inspect_edges", "action_contract_revision":1}
    output = io.StringIO()
    with ThreadPoolExecutor(2) as pool:
        pilot.trial(json.loads(public_path.read_bytes()), geo, verifier, "", 0, 2, 3, pool, output,
                    time.monotonic()+60, manifest=group)
    events = [json.loads(line) for line in output.getvalue().splitlines()]
    completed = completed_actions(events[0], events)
    assert all(e["receipt"]["type"] == "action_receipt" for e in completed)
    assert [e["text"] for e in completed if e["kind"] == "message"] == ["Ready to compare."]
    assert sum(e.get("code") == "invalid_command" for e in events) == 2
    assert verifier.stdin.getvalue() == ""
    comparison, = [e for e in completed if e["kind"] == "accept_compare"]
    assert comparison["receipt"]["similarity_0_to_1"] == comparison["result"]
    assert comparison["receipt"]["pieces_added_to_vase"] == 0
    helper = [e["observation"] for e in events if e["type"] == "decision" and e["agent"] == 1]
    assert any(e.get("status") == "inspected" for e in helper[-1]["recent_events"])
    assert any(e.get("status") == "inspected" for r in helper[-1]["action_history"]["records"] for e in r["events"])


@pytest.mark.parametrize("revision,follow_existing", ((7, False), (7, True), (8, True)))
def test_empty_bench_notification_is_elected_and_wakes_on_peer_message(pz16, tmp_path, monkeypatch, revision, follow_existing):
    assets = tmp_path / "assets"
    assets.mkdir()
    save_puzzle(pz16, assets)
    path = tmp_path / "public.json"
    pilot.prepare(assets, tmp_path / "answer.json", path)
    public = json.loads(path.read_text())
    public["anchors"] = list(range(1, public["shards"]))
    with np.load(assets / "puzzle.npz") as z:
        geometry = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}

    wait_action = "wait_for_update" if revision == 8 else "follow_request"

    def choose(host, obs, timeout):
        if obs["agent"] == 1:
            assert not obs["held"]
            if follow_existing and obs["outgoing_requests"]:
                return dict(action=wait_action, request=obs["outgoing_requests"][0]["request"])
            delivery = "decide_immediately" if follow_existing else "notify_on_change"
            return dict(action="request_collaboration", neighbour=0, seconds=60, after_delivery=delivery)
        if obs["action_history"]["turns"] == 1:
            return dict(action="message", to=1, message="Ready.")
        return dict(action="inspect_edges", source=obs["held"][0][0], target=obs["on_vase"][0][0])

    monkeypatch.setattr(pilot, "ask", choose)
    strategy = 'Next search settings {"worksheet_order":"inventory order","search_location":"vase first","test_at_or_above":0.8}'
    manifest = dict(graph_edges=[[0, 1]], full_actions=True, motion_revision=3, assembly_revision=2,
                    request_revision=2, action_history_revision=1, inventory_visibility="communicated",
                    inspection_action="inspect_edges", action_contract_revision=1, verified_memory=revision)
    output = io.StringIO()
    verifier = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO())
    with ThreadPoolExecutor(2) as pool:
        pilot.trial(public, geometry, verifier, "", 0, 2, 3, pool, output, time.monotonic() + 60,
                    manifest=manifest, strategies=[strategy, strategy])
    events = list(map(json.loads, output.getvalue().splitlines()))
    watch = next(r for r in events if r["type"] == "completed" and r.get("notify_on_change"))
    first_wake = next(r for r in events if r["type"] == "notification")
    assert first_wake["decision_id"] == watch["decision_id"] and first_wake["reason"] == "incoming item"
    between = events[events.index(watch) + 1:events.index(first_wake)]
    assert any(r["type"] == "completed" and r["kind"] == "fit" for r in between)
    assert any(r["type"] == "completed" and r["kind"] == "message" for r in between)
    assert not any(r["type"] == "decision" and r["agent"] == 1 for r in between)
    assert any(r["type"] == "decision" and r["agent"] == 1 for r in events[events.index(first_wake):])
    if follow_existing:
        assert watch["kind"] == wait_action and watch["receipt"]["status"] == "notification_registered"
        sends = [r for r in events if r["type"] == "completed" and r["kind"] == "request_collaboration"]
        assert len(sends) == 1 and sends[0]["request"] == watch["request"]
    if revision == 8:
        next_turn = next(r for r in events[events.index(first_wake):] if r["type"] == "decision" and r["agent"] == 1)
        assert next_turn["observation"]["wake_reason"] == first_wake["reason"]
