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

    def run(policy, turns=3, seed=0, modern=True, players=2, real=False, **kwargs):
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
        if real:

            class Key:
                def readline(self):
                    pair = json.loads(answer.stdin.getvalue().splitlines()[-1])["pair"]
                    x, y = [tuple(map(int, f.split("."))) for f in pair]
                    return json.dumps(pz16.true_partner()[x] == y)

            answer.stdout = Key()
        monkeypatch.setattr(pilot, "ask", lambda _, o, t: policy(o, o["action_history"]["turns"]))
        with ThreadPoolExecutor(players) as pool:
            pilot.trial(
                public,
                geo,
                answer,
                "",
                seed,
                players,
                turns,
                pool,
                log,
                float("inf"),
                strategies=[PLAN] * players,
                manifest=manifest,
            )
        rows = list(map(json.loads, log.getvalue().splitlines()))
        audit_full_events(rows[0], rows)
        for a in range(players):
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
        updates = [e for r in rows if r["type"] == "decision" and r["agent"] == a
                   for e in r["observation"]["recent_events"]]
        assert sum(e.get("status") == "completed" for e in updates) == 1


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


def browse(offset=0, source="all"):
    return dict(
        action="browse",
        source=source,
        offset=offset,
        worksheet_order="inventory order",
        search_location="both locations",
    )


def test_page_filter_float_and_missing_source(play):
    def policy(o, t):
        if t == 0:
            return browse(float(o["worksheet"]["unmeasured_count"]), o["held"][0][0])
        assert o["worksheet"]["unmeasured_rows"] and o["page"]["offset"] == 0
        return browse(0.0)

    rows = play(policy, 3)
    assert not any(e["type"] == "rejected" for e in rows)
    from swarm.search_workspace import worksheet

    view = next(e["observation"] for e in rows if e["type"] == "decision")
    view["page"] = dict(source="999.2", offset=123)
    assert worksheet(view)["unmeasured_rows"] and view["page"]["source"] == "all"


def test_competing_helpers_keep_access(play):
    def policy(o, t):
        if o["agent"] == 0 and t < 3:
            return dict(request(o), neighbour=t + 1)
        if t >= 3 and o["requests"]:
            return accept(o)
        return browse()

    orders = set()
    for seed in (0, 1, 2, 5, 8, 22):
        rows = play(policy, turns=42, players=4, graph_edges=[[0, 1], [0, 2], [0, 3]], tie_seed=seed)
        assert not any(e["type"] == "suspended" for e in rows)
        assert all(e["code"] == "resource_conflict" for e in rows if e["type"] == "rejected")
        winners = tuple(e["recipient"] for e in rows if e.get("status") == "completed")
        assert sorted(winners) == [1, 2, 3]
        orders.add(winners)
        if len(orders) == 6:
            break
    assert len(orders) == 6


def test_withdraw_accept_race_commits_once(play):
    def policy(o, t):
        if t == 0 and o["agent"] == 0:
            return request(o)
        if t == 1:
            if o["agent"] == 1:
                return accept(o)
            return dict(action="withdraw", request=o["outgoing_requests"][0]["request"])
        return browse()

    statuses = set()
    for seed in range(5):
        rows = play(policy, 3, tie_seed=seed)
        (outcome,) = [e["status"] for e in rows if e.get("status") in ("withdrawn", "completed")]
        statuses.add(outcome)
        assert not any(e["type"] == "suspended" for e in rows)
    assert statuses == {"withdrawn", "completed"}


def test_comparison_does_not_offer_anchor_transfer(play):
    def policy(o, t):
        if not t and not o["agent"]:
            return request(o)
        if o["requests"]:
            source, target = o["requests"][0]["pair"]
            assert o["inventory_reports"]["0"]["faces"] == [source]
            assert not valid_command(
                dict(action="request_receive", neighbour=0, source=target.split(".")[0]), reply_schema(o)
            )
        return browse()

    play(policy, 2)


def test_disclosure_invalidation():
    inbox = [
        {"type": "peer_message", "from": 1, "disclose": "3.0"},
        {"type": "comparison_result", "from": 1, "pair": ["4.0", "5.0"]},
        {"type": "request_notice", "kind": "request_receive", "requester": 1, "shard": 6},
    ]
    assert inventory_reports(inbox, [1], typed=True, local=[3])["1"]["shards"] == []
    for a, b in ((1, 0), (0, 1)):
        inbox.append({"type": "ownership_notice", "from": a, "to": b, "shard": 3})
        assert inventory_reports(inbox, [1], typed=True)["1"]["shards"] == (["3"] if b else [])


def test_blinded_silence_hides_inspection(play):
    def policy(o, t):
        assert not o["neighbours"] and not o["inventory_reports"]
        return inspect(o) if o["agent"] == 0 else browse()

    rows = play(policy, 2, communication="silent", blind_silent=True, hide_reservations=True)
    views = [e["observation"]["on_vase"] for e in rows if e["type"] == "decision" and e["agent"] == 1]
    assert views[0] == views[1]


def test_private_fact_relay_positive_and_negative_controls(play, pz16):
    """Only the sender is given a known match. A two-hop relay enables the owner to snap."""
    initial = play(lambda o, t: browse(), 1, players=3)[0]
    x, y = next(
        (x, y)
        for x, y in pz16.true_partner().items()
        if str(x[0]) in initial["ownership"] and y[0] in initial["anchors"]
    )
    owner = initial["ownership"][str(x[0])]
    sender, via = sorted({0, 1, 2} - {owner})
    fact = ">".join(f"{s}.{f}" for s, f in (x, y))

    def policy(o, t):
        if o["agent"] == sender and not t and "message" in o["actions"]:
            return dict(action="message", to=via, message=fact)
        messages = [e for e in o["recent_events"] if e.get("type") == "peer_message"]
        if messages and o["agent"] == via and owner in o["neighbours"] and t == 1:
            return dict(
                action="message", to=owner, message=messages[0]["text"], relay_of=messages[0]["message_id"]
            )
        if messages and o["agent"] == owner:
            a, b = messages[0]["text"].split(">")
            return dict(action="snap", source=a, target=b)
        return browse()

    chain = [[sender, via], [via, owner]]
    for edges, channel, score in [(chain, "messages", 1), (chain[:1], "messages", 0), (chain, "silent", 0)]:
        rows = play(policy, 3, players=3, real=True, graph_edges=edges, communication=channel)
        assert rows[-1]["correct"] == score
        snaps = [e for e in rows if e["type"] == "scheduled" and e["kind"] == "snap"]
        if score:
            assert snaps[0]["agent"] == owner and snaps[0]["start"] == pytest.approx(0.1)
        else:
            assert not snaps


def test_parallel_inspections_interrupted_at_shared_horizon(play):
    def separate_targets(o, _):
        faces = [f[0] for f in o["on_vase"]]
        shard = sorted({face.split(".")[0] for face in faces})[o["agent"]]
        return {**inspect(o), "target": next(face for face in faces if face.startswith(shard + "."))}
    rows = play(separate_targets, workbench_horizon_s=0.01)
    assert rows[-1]["stop"] == "horizon"
    assert rows[-1]["elapsed_sim_seconds"] == 0.01
    assert rows[-1]["work_seconds"] == 0.02
    assert len([e for e in rows if e["type"] == "interrupted"]) == 2
    assert not any(e["type"] == "completed" for e in rows)


def test_action_exactly_on_shared_deadline_counts(play):
    rows = play(lambda o, _: message(o), turns=1, workbench_horizon_s=0.05)
    assert rows[-1]["elapsed_sim_seconds"] == 0.05
    assert sum(e["type"] == "completed" and e["kind"] == "message" for e in rows) == 2
    assert all(e["type"] != "interrupted" for e in rows)


def test_correct_snap_scores_only_when_motion_finishes(play, pz16, tmp_path):
    from scripts.audit_logical_trials import audit_trial
    initial = play(lambda o, t: browse(), turns=1)[0]
    source, target = next((a,b) for a,b in pz16.true_partner().items()
                          if str(a[0]) in initial["ownership"] and b[0] in initial["anchors"])
    actor = initial["ownership"][str(source[0])]

    def policy(o, _):
        if o["agent"] == actor:
            return dict(action="snap", source="%d.%d" % source, target="%d.%d" % target)
        return browse()

    reference = play(policy, turns=1, real=True)
    finish = next(e["end"] for e in reference if e["type"] == "completed" and e["kind"] == "snap")
    for horizon, expected in ((finish / 2, 0), (finish, 1)):
        records = play(policy, turns=1, real=True, workbench_horizon_s=horizon)
        assert records[-1]["correct"] == expected
        assert all(e["end"] <= horizon for e in records if e["type"] == "completed")
        path = tmp_path / "horizon.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in records))
        counts, pending = audit_trial(path)
        assert pending == 0 and counts["snap_completed"] == expected


def test_open_comparison_masks_only_exact_duplicate_until_closed(play):
    def policy(o, t):
        bare = dict(request(o))
        targeted = dict(bare)
        del bare["target"]
        if not o["agent"]:
            schema = reply_schema(o)
            if t == 0:
                return bare
            if t == 1:
                assert not valid_command(bare, schema) and valid_command(targeted, schema)
                return targeted
            if t == 2:
                assert len(o["outgoing_requests"]) == 2
                assert not valid_command(bare, schema) and not valid_command(targeted, schema)
                assert valid_command(inspect(o), schema)
                return dict(action="withdraw", request=o["outgoing_requests"][0]["request"])
            assert valid_command(bare, schema) and not valid_command(targeted, schema)
            return bare
        return browse()

    rows = play(policy, turns=4)
    requests = [e for e in rows if e["type"] == "completed" and e["kind"] == "request_compare"]
    assert len(requests) == len({e["request"] for e in requests}) == 3
    assert not any(e.get("reminder") for e in rows)


def test_inbox_batch_and_relay_of_previously_seen_message(play):
    def policy(o, t):
        if t == 2 and o["agent"] == 1:
            old = o["earlier_messages"][0]
            assert old["text"] == "Hello"
            assert all(e.get("message_id") != old["message_id"] for e in o["recent_events"])
            return dict(message(o), relay_of=old["message_id"])
        return message(o)

    rows = play(policy, turns=3)
    assert any(e["type"]=="completed" and "relay_of" in e for e in rows)
    for a in (0,1):
        deliveries = [item for e in rows if e["type"]=="decision" and e["agent"]==a
                      for item in e["observation"]["recent_events"]]
        assert [d["inbox_seq"] for d in deliveries] == list(range(1, len(deliveries)+1))
        assert all(item["delivered_at_s"] <= e["time"] for e in rows if e["type"]=="decision"
                   for item in e["observation"]["recent_events"])


def test_wait_with_shards_wakes_on_expiry(play):
    def policy(o, t):
        if not o["agent"] and t == 0:
            return request(o)
        if not o["agent"] and t == 1:
            assert o["held"]
            return dict(action="wait_for_update", request=o["outgoing_requests"][0]["request"])
        return browse()

    rows = play(policy, turns=3, request_lifetime_s=0.5)
    assert any(e["type"] == "notification" and e["agent"] == 0 for e in rows)
    assert any(e["type"] == "request_status" and e["status"] == "expired" for e in rows)


def test_history_templates_retain_every_receipt():
    from swarm.messaging import compact_history, expand_history
    record = lambda i: {"command":{"action":"message"},"events":[{"decision_id":f"0.1.{i}","event_id":i,
                                                                   "text":"Same message"}]}
    history = {"turns":3, "records":[record(i) for i in range(3)],"order":[[0,1],[1,1],[2,1]],
               "start_exceptions_s":[[1,0.05]]}
    compact = compact_history(history)
    assert len(compact["templates"]) == 1
    assert expand_history(compact) == history


def test_inbox_retains_a_burst_until_read():
    from swarm.messaging import Inbox

    now = 1.0
    inbox = Inbox(lambda: now)
    for i in range(24):
        inbox.append({"type":"peer_message", "message_id":i, "text":"A"})
    first = inbox.batch()
    assert len(first) == 24
    assert inbox.batch() == first
    inbox.cursor = first[-1]["inbox_seq"]
    now = 1.5
    inbox.append({"type":"request_status", "request":8, "status":"expired"})
    assert inbox.batch() == [{"type":"request_status", "request":8, "status":"expired",
                              "inbox_seq":25, "delivered_at_s":1.5}]
    assert [m["message_id"] for m in inbox.earlier_messages()] == list(range(24))


def test_collaboration_duplicate_preserves_other_durations(play):
    def policy(o, t):
        if o["agent"]:
            return browse()
        cmd = dict(action="request_collaboration", neighbour=1, seconds=5)
        if t:
            schema = reply_schema(o)
            assert not valid_command(cmd, schema)
            for duration in (4.999, 5.001, 600, "until_ended"):
                assert valid_command(dict(cmd, seconds=duration), schema)
            return browse()
        return cmd

    play(policy, turns=2)


def test_pending_thread_is_scoped_to_one_neighbor(play):
    def policy(o, t):
        if o["agent"]:
            return browse()
        command = dict(action="request_compare", neighbour=1, source=o["held"][0][0])
        if t:
            schema = reply_schema(o)
            assert not valid_command(command, schema)
            command["neighbour"] = 2
            assert valid_command(command, schema)
        return command

    rows = play(policy, turns=2, players=3, graph_edges=[[0,1],[0,2]])
    sent = [e for e in rows if e["type"] == "completed" and e["kind"] == "request_compare"]
    assert [e["recipient"] for e in sent] == [1,2]
    assert sent[0]["request"] != sent[1]["request"]


def test_shared_budget_and_navigation_are_frozen_per_batch(play):
    from scripts.network_study import navigate

    def policy(o, turn):
        assert o["team_proposals_remaining"] == 6 - 2 * turn
        page, sheet = o["page"], o["worksheet"]
        schema = reply_schema(o)
        assert not valid_command(dict(action="browse", **page), schema)
        assert not valid_command(dict({"action": "browse", **page}, offset=sheet["unmeasured_count"]), schema)
        if turn == 0:
            assert valid_command(dict({"action": "browse", **page}, offset=1), schema)
        other = navigate(o)
        assert valid_command(other, schema)
        for face, count in sheet["source_counts"].items():
            assert not valid_command(dict(other, source=face, offset=count), schema)
        return other

    result = play(policy, interface_revision=3, proposal_limit=6)
    assert result[-1]["decisions"] == 6


def test_solo_planning_and_decisions_have_no_peer_tools(play):
    from scripts.paired_trials import reflection_request
    from swarm.team import player_goal

    def policy(o, turn):
        assert "request_compare" not in rules_for(o)
        assert "request_collaboration" not in rules_for(o)
        assert "no connected players" in rules_for(o)
        assert "message" not in o["actions"]
        return inspect(o)

    rows = play(policy, players=1, turns=1, graph_edges=[], interface_revision=3, single_attempt=True)
    goal = player_goal(rows[0], 0)
    req, _ = reflection_request(0, "", goal, [], "before", True, True, True)
    assert "request_compare" not in json.dumps(req)
    assert "work with other players" not in json.dumps(req)


def test_integer_duration_grammar_excludes_open_agreement():
    from swarm.messaging import durations_except

    schema = durations_except([{"seconds": 5.0}, {"seconds": "until_ended"}], whole_seconds=True)
    for n in (0, 0.1, 5, 5.0, 601, "until_ended"):
        assert not valid_command(n, schema)
    for n in (1, 4, 6, 600):
        assert valid_command(n, schema)


def standby():
    return {"action": "standby"}


def shard(o, index=0):
    return list(dict.fromkeys(f.split(".")[0] for f, *_ in o["held"]))[index]


def handoff(play, policy, turns=4, **options):
    from swarm.team import current_protocol
    config = current_protocol()
    config.update(options)
    records = play(policy, turns=turns, **config)
    assert not [r for r in records if r["type"] in ("rejected", "model_error")]
    return records


@pytest.mark.parametrize("channel", ["silent", "messages", "full"])
def test_standby_without_requests_and_empty_bench_menus(play, channel):
    from swarm.study import exposure

    def policy(o, t):
        assert t == 0
        assert valid_command(standby(), reply_schema(o))
        assert "standby" in rules_for(o)
        empty = dict(o, held=[], bench_groups=[], search_assistance="off")
        schema = reply_schema(empty)
        assert valid_command(standby(), schema)
        assert valid_command(message(o), schema) == (channel != "silent")
        assert valid_command(dict(action="request_piece", neighbour=1-o["agent"]), schema) == (channel == "full")
        assert not valid_command(dict(action="request_piece", neighbour=2), schema)
        assert not valid_command(dict(action="request_receive", source="3", neighbour=1-o["agent"]), schema)
        return standby()

    rows = handoff(play, policy, communication=channel)
    assert rows[-1]["stop"] == "all_idle"
    assert rows[-1]["decisions"] == 2
    assert rows[-1]["elapsed_sim_seconds"] == 0.05
    assert exposure(rows)["exposure_ok"]


def test_empty_bench_can_ask_for_work_and_resume_on_delivery(play):
    chosen = []

    def policy(o, t):
        if o["agent"] == 0:
            if not chosen and o["held"]:
                return dict(action="give", source=shard(o), neighbour=1)
            if not o["held"] and not o["outgoing_requests"] and not chosen:
                assert {"request_piece", "message", "standby"} <= set(o["actions"])
                return dict(action="request_piece", neighbour=1)
            if o["held"]:
                assert shard(o) == chosen[0]
                if any(e["type"] == "ownership_notice" for e in o["recent_events"]):
                    assert o["wake_reason"] == "incoming item"
                    return message(o)
            return standby()
        if o["requests"]:
            q, = o["requests"]
            assert q["kind"] == "request_piece" and "shard" not in q
            assert q["accept_action"] == "accept_transfer"
            schema = reply_schema(o)
            accept = dict(action="accept_transfer", request=q["request"])
            assert not valid_command(accept, schema)
            assert not valid_command(dict(accept, source="999"), schema)
            chosen.append(shard(o))
            return dict(accept, source=chosen[0])
        return standby()

    rows = handoff(play, policy, turns=20)
    assert len(chosen) == 1
    received, = [r for r in rows if r["type"]=="completed" and r["kind"]=="accept_transfer"]
    assert received["participants"] == [1] and received["receiver"] == 0
    assert any(r["type"]=="decision" and r["agent"]==0 and r["time"]==received["end"]
               and r["reply"]["action"]=="message" for r in rows)


@pytest.mark.parametrize("kind", ["give", "request_piece", "request_receive", "request_give"])
def test_delivery_while_receiver_keeps_working(play, kind):
    piece = []

    def policy(o, t):
        actor = o["agent"]
        if t == 0 and actor == 0:
            piece.append(shard(o))
            if kind == "request_receive":
                return dict(message(o), disclose=o["held"][0][0])
            if kind in ("give","request_give"):
                return dict(action=kind, neighbour=1, source=piece[0])
            return standby()
        if actor == 1:
            if kind == "request_piece" and not t:
                assert not o["inventory_reports"]["0"]["shards"]
                return dict(action="request_piece", neighbour=0)
            if kind == "request_receive":
                if not t:
                    return standby()
                if t == 1:
                    return dict(action="request_receive", neighbour=0, source=piece[0])
            if kind == "request_give":
                if not t:
                    return standby()
                if t == 1:
                    return dict(action="accept_transfer", request=o["requests"][0]["request"])
            if t == {"give":0, "request_piece":1, "request_receive":2, "request_give":2}[kind]:
                return inspect(o)
        if actor == 0 and o["requests"]:
            q, = o["requests"]
            extra = dict(source=piece[0]) if kind=="request_piece" else {}
            return dict(action="accept_transfer", request=q["request"], **extra)
        return standby()

    rows = handoff(play, policy, turns=7)
    delivery, = [r for r in rows if r["type"]=="completed" and r["kind"] in ("give", "accept_transfer")]
    reading, = [r for r in rows if r["type"]=="completed" and r["kind"]=="fit"]
    assert delivery["participants"] == [0]
    assert delivery["holder"] == 0 and delivery["receiver"] == 1
    assert reading["agent"] == 1
    assert max(reading["start"], delivery["start"]) < min(reading["end"], delivery["end"])
    assert any(r["type"]=="decision" and r["agent"]==1 and r["time"] >= delivery["end"]
               and piece[0] in {f.split(".")[0] for f,*_ in r["observation"]["held"]} for r in rows)


def test_bidirectional_give_uses_no_receiver_lock(play):
    def policy(o, t):
        return standby() if t else dict(action="give", source=shard(o), neighbour=1-o["agent"])

    rows = handoff(play, policy)
    moves = [e for e in rows if e["type"]=="completed" and e["kind"]=="give"]
    assert len(moves)==2 and {e["start"] for e in moves} == {0}
    assert all(e["participants"]==[e["holder"]] for e in moves)
    assert {e["receiver"] for e in moves} == {0,1}


def test_no_alternate_duration_spam_and_no_inventory_leak(play):
    def policy(o, t):
        if not t:
            return dict(action="request_collaboration", neighbour=1-o["agent"], seconds=10)
        assert "request_collaboration" not in o["actions"]
        assert "message" in o["actions"]
        if t==1:
            assert "request_piece" in o["actions"]
            return dict(action="request_piece", neighbour=1-o["agent"])
        assert "request_piece" not in o["actions"]
        assert "request_receive" not in o["actions"]
        return standby()

    handoff(play, policy, turns=3)


def test_motion_cost_distinguishes_inspection_from_placement(play, pz16):
    """Same actor, pose, faces and decision count. Only the work changes."""
    header = handoff(play, lambda o, t: standby(), turns=1)[0]
    source, target = next(
        (a, b) for a, b in pz16.true_partner().items()
        if str(a[0]) in header["ownership"] and b[0] in header["anchors"]
    )
    actor = header["ownership"][str(source[0])]

    def attempt(action, *, correct=True, **options):
        def policy(o, t):
            if o["agent"] != actor:
                return standby()
            dest = "%d.%d" % target
            if not correct:
                dest = next(row[0] for row in o["on_vase"] if row[0] != dest)
            return dict(action=action, source="%d.%d" % source, target=dest)

        return handoff(play, policy, turns=1, real=True, **options)

    def motion(rows):
        event, = [r for r in rows if r["type"] == "completed" and r["agent"] == actor]
        assert event["start"] == 0
        assert event["end"] == pytest.approx(sum(s["duration"] for s in event["motion"]["segments"]))
        assert rows[-1]["elapsed_sim_seconds"] == round(event["end"], 3)
        return event

    look = motion(attempt("inspect_edges"))
    place = motion(attempt("snap"))
    miss = motion(attempt("snap", correct=False))
    assert look["pair"] == place["pair"]
    assert place["result"] is True and miss["result"] is False
    assert look["duration"] < place["duration"]
    assert look["motion"]["carry_m"] < place["motion"]["carry_m"]
    outbound, inbound = [s for s in miss["motion"]["segments"] if "rotation" in s]
    assert inbound["points"] == outbound["points"][::-1]
    assert inbound["duration"] == outbound["duration"] > 0

    # A deadline between the two completions admits the reading but no attachment.
    deadline = (look["end"] + place["end"]) / 2
    reading = attempt("inspect_edges", workbench_horizon_s=deadline)
    pending = attempt("snap", workbench_horizon_s=deadline)
    assert any(r["type"] == "measurement" and r["agent"] == actor for r in reading)
    snap, = [r for r in pending if r["type"] == "scheduled" and r["kind"] == "snap"]
    assert any(r["type"] == "interrupted" and r["event_id"] == snap["event_id"] for r in pending)
    assert pending[-1]["correct"] == 0


def test_last_placement_wakes_neighbour_and_preserves_empty_players_options(play, pz16):
    # One piece per player makes the first successful snap empty its owner's bench.
    n = len(pz16.shards) - len(pz16.anchors)
    edges = [[i, (i + 1) % n] for i in range(n)]
    header = handoff(play, lambda o, t: standby(), players=n, graph_edges=edges)[0]
    source, target = next((a, b) for a, b in pz16.true_partner().items()
                          if str(a[0]) in header["ownership"] and b[0] in header["anchors"])
    owner = header["ownership"][str(source[0])]
    peer = (owner + 1) % n

    def policy(o, t):
        if t == 0:
            assert o["latest_result"] is None
            assert o["team_progress"] == dict(total=n, attached=0, remaining=n)
        else:
            assert o["latest_result"]["agent"] == o["agent"]
            assert o["team_progress"] == dict(total=n, attached=1, remaining=n-1)
        if o["agent"] == owner:
            if t == 0:
                return dict(action="snap", source="%d.%d" % source, target="%d.%d" % target)
            assert not o["held"]
            assert {"message", "request_piece", "request_collaboration", "standby"} <= set(o["actions"])
            if t == 1:
                return dict(action="request_piece", neighbour=peer)
        elif t == 1:
            assert o["wake_reason"] == "vase placement"
        return standby()

    rows = handoff(play, policy, players=n, graph_edges=edges, real=True)
    assert rows[-1]["correct"] == 1
    assert any(r["type"] == "completed" and r["kind"] == "request_piece" for r in rows)


def test_queued_offer_releases_receiver_before_carrier_is_free(play):
    def policy(o, t):
        if o["agent"] == 0:
            if t == 0:
                return dict(action="request_give", source=shard(o), neighbour=1)
            if t == 1:
                return inspect(o)
        elif t == 1:
            return dict(action="accept_transfer", request=o["requests"][0]["request"])
        elif t == 2:
            assert not o["requests"]
            return message(o)
        return standby()

    rows = handoff(play, policy, turns=6)
    events = {r["kind"]:r for r in rows if r["type"]=="completed"}
    assert events["message"]["end"] < events["fit"]["end"] <= events["accept_transfer"]["start"]
    assert events["accept_transfer"]["participants"] == [0]


def test_standby_sees_concurrent_message_once(play):
    def policy(o, t):
        if t == 0 and o["agent"] == 0:
            return message(o)
        if t == 1 and o["agent"] == 1:
            assert o["wake_reason"] == "incoming item"
            assert sum(e["type"] == "peer_message" for e in o["recent_events"]) == 1
        return standby()

    rows = handoff(play, policy)
    assert rows[-1]["stop"] == "all_idle"
    assert rows[-1]["decisions"] == 4


def test_accepted_offers_can_cross_in_flight(play):
    def policy(o, t):
        if not t:
            return dict(action="request_give", neighbour=1-o["agent"], source=shard(o))
        if t == 1:
            return dict(action="accept_transfer", request=o["requests"][0]["request"])
        return standby()

    rows = handoff(play, policy)
    deliveries = [r for r in rows if r["type"]=="completed" and r["kind"]=="accept_transfer"]
    assert len(deliveries) == 2
    assert deliveries[0]["start"] == deliveries[1]["start"]
    assert {r["holder"] for r in deliveries} == {0,1}


def test_collaboration_keeps_other_links_open(play):
    def policy(o, t):
        if o["agent"] == 0 and t == 0:
            return dict(action="request_collaboration", neighbour=1, seconds=10)
        if o["agent"] == 1:
            if t == 1:
                return dict(action="accept_collaboration", request=o["requests"][0]["request"])
            if t == 2:
                assert o["collaboration"]["with"] == 0
                schema = reply_schema(o)
                assert valid_command(dict(action="request_piece", neighbour=2), schema)
                assert valid_command(dict(message(o), to=2), schema)
                return dict(action="give", source=shard(o), neighbour=2)
        if o["agent"] == 2 and t == 1:
            assert any(e["type"] == "ownership_notice" for e in o["recent_events"])
            return dict(message(o), to=1)
        return standby()

    rows = handoff(play, policy, turns=6, players=3, graph_edges=[[0, 1], [1, 2]])
    assert any(e["type"] == "completed" and e["kind"] == "message" and e["agent"] == 2 for e in rows)


@pytest.mark.parametrize("verb", ["snap", "join"])
@pytest.mark.parametrize("assistance", ["optional", "off"])
def test_failed_exact_tests_only_remove_one_pair(play, verb, assistance):
    # The stub verifier returns false for every completed placement.
    def policy(o, t):
        if o["agent"]:
            return standby()
        a, alternate = o["held"][0][0], o["held"][1][0]
        b = o["on_vase"][0][0] if verb == "snap" else o["held"][-1][0]
        cmd = dict(action=verb, source=a, target=b)
        schema = reply_schema(o)
        if not t:
            assert valid_command(cmd, schema)
            return cmd
        assert not valid_command(cmd, schema)
        assert not valid_command(dict(cmd, action="quote", operation=verb), schema)
        assert valid_command(dict(cmd, source=alternate), schema)
        assert valid_command(dict(cmd, action="inspect_edges"), schema)
        if verb == "join":
            assert not valid_command(dict(cmd, source=b, target=a), schema)
        if assistance == "optional":
            assert sorted((a, b)) in o["worksheet"]["exact_failures"]
        return standby()

    rows = handoff(play, policy, search_assistance=assistance)
    assert rows[-1]["decisions"] == 3


def test_seam_checks_are_private_and_cannot_be_reversed(play, pz16):
    header = handoff(play, lambda o, t: standby())[0]
    source, target = next((a, b) for a, b in pz16.true_partner().items()
                          if str(a[0]) in header["ownership"] and b[0] in header["anchors"])
    owner = header["ownership"][str(source[0])]

    def policy(o, t):
        if t == 0:
            if o["agent"] == owner:
                return dict(action="snap", source="%d.%d" % source, target="%d.%d" % target)
            return standby()
        a, b = o["seams"][0]
        cmd = dict(action="check", source=a, target=b)
        schema = reply_schema(o)
        if t == 1:
            assert valid_command(cmd, schema)
            return cmd
        assert not valid_command(cmd, schema)
        assert not valid_command(dict(cmd, source=b, target=a), schema)
        return standby()

    rows = handoff(play, policy, real=True)
    checks = [e["agent"] for e in rows if e["type"] == "completed" and e["kind"] == "check"]
    assert sorted(checks) == [0, 1]


def test_navigation_must_change_visible_rows(play):
    from itertools import product
    from swarm.search_workspace import worksheet
    from swarm.verified_memory import LOCATIONS, ORDERS

    def policy(o, t):
        # With one remaining unmeasured pair every view is identical.
        view = dict(o, held=o["held"][:1], on_vase=o["on_vase"][:1], page={})
        view["worksheet"] = worksheet(view)
        assert len(view["worksheet"]["unmeasured_rows"]) == 1
        assert not any(b["properties"]["action"]["const"] == "browse" for b in reply_schema(view)["anyOf"])
        view = dict(view, on_vase=o["on_vase"][:3], page={})
        view["worksheet"] = worksheet(view)
        menu = reply_schema(view)
        for source, location, order, offset in product(view["worksheet"]["source_counts"], LOCATIONS, ORDERS, range(3)):
            page = dict(source=source, search_location=location, worksheet_order=order, offset=offset)
            visible = worksheet(dict(view, page=page.copy()))["unmeasured_rows"]
            changed = visible != view["worksheet"]["unmeasured_rows"]
            assert valid_command(dict(action="browse", **page), menu) == changed
        return standby()

    handoff(play, policy)


def test_repeated_receipts_shrink_on_wire_and_replay_losslessly(play):
    from swarm.messaging import compact_history, expand_history
    from swarm.solo_turn import model_view

    rows = handoff(play, lambda o, t: message(o), turns=12)
    obs = [e["observation"] for e in rows if e["type"] == "decision"][-1]
    history = obs["action_history"]
    compact = model_view(obs)["action_history"]
    assert "record_runs" in compact
    assert len(json.dumps(compact)) < len(json.dumps(compact_history(history)))
    assert expand_history(compact) == history
    assert model_view(dict(obs, decision_revision=1))["action_history"] == compact_history(history)


def test_frozen_prompt_probe_keeps_order_controls_independent(play):
    from scripts.probe_team_brief import variants

    rows = handoff(play, lambda o, t: inspect(o) if o["agent"] == 0 and not t else standby())
    obs = next(r["observation"] for r in rows if r["type"] == "decision" and r["observation"]["latest_result"])
    packets = dict(variants(obs))
    current = packets["current"]
    assert packets["current-repeat"] == current == pilot.decision_request(obs)
    assert packets["previous"]["messages"][1] == current["messages"][1]
    assert packets["previous"]["messages"][0] != current["messages"][0]
    for key in ("previous", "current"):
        reverse = packets[key + "-reverse-held"]
        assert reverse["format"] == current["format"]
        user = json.loads(reverse["messages"][1]["content"])
        user["held"].reverse()
        assert user == json.loads(current["messages"][1]["content"])
    schema = packets["current-reverse-schema"]
    assert schema["messages"] == current["messages"]
    assert schema["format"]["anyOf"][::-1] == current["format"]["anyOf"]
    history = json.loads(packets["current-history-only"]["messages"][1]["content"])
    assert "latest_result" not in history
    assert history["action_history"] == json.loads(current["messages"][1]["content"])["action_history"]
