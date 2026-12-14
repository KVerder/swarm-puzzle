"""Regression scenarios from the five-game team review, without an inference server."""

import json
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import logical_pilot as pilot
from scripts.check_paired_trials import audit_full_events
from swarm.action_contract import valid_command
from swarm.assembly_protocol import reply_schema, rules_for
from swarm.asset import save_puzzle
from swarm.disclosures import inventory_reports
from swarm.team import protocol
from swarm.verified_memory import own_receipts

PLAN = 'Next search settings {"search_location":"vase first","worksheet_order":"nearest public dimensions","test_at_or_above":0.8}'


@pytest.fixture
def play(pz16, tmp_path, monkeypatch):
    path = tmp_path / "assets"
    path.mkdir()
    save_puzzle(pz16, path)
    pilot.prepare(path, tmp_path / "answer.json", tmp_path / "public.json")
    public = json.loads((tmp_path / "public.json").read_text())
    with np.load(path / "puzzle.npz") as z:
        geo = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}

    def run(policy, turns=3, seed=0, modern=True, **kwargs):
        manifest = dict(
            graph_edges=[[0, 1]],
            full_actions=True,
            motion_revision=3,
            assembly_revision=2,
            request_revision=2,
            action_history_revision=1,
            inventory_visibility="communicated",
            inspection_action="inspect_edges",
            action_contract_revision=1,
            verified_memory=8,
        )
        if modern:
            manifest.update(protocol())
        manifest.update(kwargs)
        log = StringIO()
        answer = SimpleNamespace(stdin=StringIO(), stdout=StringIO("false\n" * 100))
        monkeypatch.setattr(pilot, "ask", lambda _, o, t: policy(o, o["action_history"]["turns"]))
        with ThreadPoolExecutor(2) as pool:
            pilot.trial(
                public,
                geo,
                answer,
                "",
                seed,
                2,
                turns,
                pool,
                log,
                float("inf"),
                strategies=[PLAN, PLAN],
                manifest=manifest,
            )
        rows = list(map(json.loads, log.getvalue().splitlines()))
        audit_full_events(rows[0], rows)
        for a in (0, 1):
            own_receipts(rows, a)
        return rows

    return run


def inspect(o):
    return dict(action="inspect_edges", source=o["held"][0][0], target=o["on_vase"][0][0])


def request(o):
    return {**inspect(o), "action": "request_compare", "neighbour": 1 - o["agent"]}


def message(o):
    return dict(action="message", to=1 - o["agent"], message="Hello")


def accept(o):
    return dict(action="accept_compare", request=o["requests"][0]["request"])


@pytest.mark.parametrize("modern", [True, False])
def test_no_delivery_after_rejection(play, modern):
    def policy(o, n):
        if not n:
            return request(o)
        return accept(o) if not o["agent"] else message(o)

    for seed in range(4):
        rows = play(policy, 2, seed, modern)
        rejected = {r["decision_id"] for r in rows if r["type"] == "rejected"}
        assert all(e["decision_id"] not in rejected for e in rows if e["type"] == "scheduled")


def test_busy_consent_waits_for_sender_and_returns_reading(play):
    def policy(o, n):
        if not n:
            return request(o) if o["agent"] == 0 else message(o)
        if o["requests"]:
            return accept(o)
        return inspect(o) if o["agent"] == 0 and n == 1 else message(o)

    rows = play(policy)
    statuses = {e["status"]: e["time"] for e in rows if e["type"] == "request_status"}
    assert statuses["queued"] < statuses["started"] < statuses["completed"]
    (result,) = [e for e in rows if e["type"] == "completed" and e["kind"] == "accept_compare"]
    sender = [e["observation"] for e in rows if e["type"] == "decision" and not e["agent"]][-1]
    assert sender["peer_readings"][0]["similarity_0_to_1"] == result["result"]


@pytest.mark.parametrize("peer", [message, inspect])
def test_retry_cost_and_schema(play, peer):
    def policy(o, n):
        if o["agent"]:
            return peer(o)
        bad = dict(action="split", source=o["held"][0][0].split(".")[0])
        assert not valid_command(bad, reply_schema(o))
        assert not valid_command({**inspect(o), "target": o["held"][0][0]}, reply_schema(o))
        assert "up to 0.35" in rules_for(o)
        return bad

    rows = play(policy, 2, fit_noise=0.35)
    assert [e["time"] for e in rows if e["type"] == "decision" and not e["agent"]] == [0, 0.05]


def test_disclosures_are_typed():
    notice = dict(type="peer_message", text="similarity 0.95, in 3.2 seconds", disclose="7.1")
    assert inventory_reports([{**notice, "from": 1}], [1], typed=True) == {
        "1": {"faces": ["7.1"], "shards": ["7"]}
    }


def test_crossed_requests_and_expiry(play):
    def policy(o, n):
        return request(o) if not n else accept(o)

    rows = play(policy, 2, request_lifetime_s=0.06)
    assert sum(e.get("status") == "queued" for e in rows) == 1
    assert sum(e.get("status") == "completed" for e in rows) == 1
    assert sum(e.get("status") == "expired" for e in rows) == 1


def test_quote_is_conditional_and_matches_charged_return(play):
    def policy(o, n):
        if o["agent"]:
            return message(o)
        cmd = dict(inspect(o), action="snap")
        if not n:
            return dict(cmd, action="quote", operation="snap")
        return cmd

    rows = play(policy, 2)
    quote, snap = [e for e in rows if e["type"] == "completed" and not e["agent"]]
    assert set(quote["receipt"]["seconds"]) == {"if_correct", "if_wrong"}
    assert quote["receipt"]["seconds"]["if_wrong"] == pytest.approx(snap["duration"])
    assert not snap["result"]


def test_browse_and_independent_legality(play):
    def policy(o, n):
        if o["agent"]:
            return message(o)
        if not n:
            return dict(
                action="browse",
                search_location="bench first",
                worksheet_order="inventory order",
                source="all",
                offset=0,
            )
        assert o["worksheet"]["unmeasured_rows"][0]["target_location"] == "bench"
        assert valid_command(inspect(o), reply_schema(o))
        assert valid_command(dict(inspect(o), action="snap"), reply_schema(o))
        assert not valid_command(
            dict(inspect(o), action="snap"), reply_schema(dict(o, collaboration={"with": 1}))
        )
        return inspect(o)

    play(policy, 2)


def test_silent_and_unassisted(play):
    def policy(o, n):
        assert "worksheet" not in o
        assert "request_compare" not in o["actions"]
        assert "message" not in o["actions"]
        return inspect(o)

    play(policy, 2, communication="silent", search_assistance="off")


@pytest.mark.parametrize("choice", ["decline", "withdraw"])
def test_voluntary_closure(play, choice):
    def policy(o, n):
        if not n and not o["agent"]:
            return request(o)
        if n == 1:
            qs = o["requests" if choice == "decline" else "outgoing_requests"]
            if qs:
                return dict(action=choice, request=qs[0]["request"])
        return message(o)

    rows = play(policy, 3)
    assert sum(e.get("status") in ("declined", "withdrawn") for e in rows) == 1
    assert all(not e["observation"]["requests"] for e in rows if e["type"] == "decision" and e["time"] >= 0.1)


def test_received_evidence_outlives_recent_events(play):
    def policy(o, n):
        if not n and not o["agent"]:
            return request(o)
        return accept(o) if o["requests"] else message(o)

    rows = play(policy, 26)
    final = [e["observation"] for e in rows if e["type"] == "decision" and e["agent"] == 0][-1]
    assert not any(e.get("type") == "comparison_result" for e in final["recent_events"])
    assert final["peer_readings"][0]["from"] == 1


def test_request_funnel_counts_one_request_and_no_assumed_intent(play):
    from swarm.study import outcomes

    def policy(o, n):
        if o["agent"] == 0 and n == 0:
            return request(o)
        return accept(o) if o["requests"] else message(o)

    rows = play(policy, 4)
    (chain,) = outcomes(rows)["requests"].values()
    assert chain["visible_turns"] == chain["attempts"] == 1
    assert chain["queue_s"] >= 0.05 and chain["completed"] <= chain["result_visible"]
    assert "pair_selected_later" not in chain


@pytest.mark.parametrize("verb", ["request_give", "request_collaboration"])
def test_joint_start_and_bilateral_status(play, verb):
    def policy(o, n):
        if o["agent"] == 0 and not n:
            extra = (
                dict(seconds=1)
                if verb == "request_collaboration"
                else dict(source=o["held"][0][0].split(".")[0])
            )
            return dict(action=verb, neighbour=1, **extra)
        if o["requests"]:
            q = o["requests"][0]
            return dict(action=q["accept_action"], request=q["request"])
        return message(o)

    rows = play(policy, 4)
    (joint,) = [r for r in rows if r["type"] == "completed" and r["kind"].startswith("accept_")]
    assert joint["participants"] == [0, 1]
    for a in (0, 1):
        view = [r["observation"] for r in rows if r["type"] == "decision" and r["agent"] == a][-1]
        assert any(e.get("status") == "completed" for e in view["recent_events"])


def test_inventory_change_while_acceptance_queued(play):
    def policy(o, n):
        if not o["agent"] and not n:
            return request(o)
        if n == 1 and not o["agent"]:
            shard = o["outgoing_requests"][0]["pair"][0].split(".")[0]
            return dict(action="give", source=shard, neighbour=1)
        if o["requests"]:
            return accept(o)
        return message(o)

    rows = play(policy, 3)
    assert sum(r.get("status") == "stale" for r in rows) == 1
    assert not any(r.get("kind") == "accept_compare" for r in rows)
