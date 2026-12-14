import json
from copy import deepcopy

import pytest

from swarm.action_contract import receipt, valid_command
from swarm.action_history import ActionHistory
from swarm.search_workspace import decode_routed, routed_schema, worksheet
from swarm.verified_memory import (
    memory_schema,
    notebook_response,
    own_receipts,
    read_verified_skill,
    verified_entry,
    verify_packet,
    verify_terminal,
)


POLICY = dict(
    worksheet_order="nearest public dimensions",
    search_location="vase first",
    test_at_or_above=0.8,
)


def failed_snap():
    pair = ["1.0", "0.0"]
    command = dict(
        action="snap", source=pair[0], target=pair[1], execute=True, attached_after=1
    )
    action = dict(
        agent=0,
        decision_id="d",
        event_id=0,
        kind="snap",
        pair=pair,
        shard=1,
        duration=1,
    )
    score = dict(
        correct=0,
        total=1,
        elapsed_sim_seconds=1,
        solve_seconds=None,
        stop="wall_deadline",
    )
    return [
        dict(type="header", ownership={"1": 0}, manifest={"assembly_revision": 2}),
        dict(type="decision", agent=0, decision_id="d", reply=command, time=0),
        dict(type="scheduled", **action),
        dict(
            type="completed", **action, result=False, receipt=receipt(action, False, 0)
        ),
        dict(type="final", **score),
    ], score


def test_failed_snap_and_prediction_cannot_become_success_or_another_players_claim():
    events, score = failed_snap()
    receipts = own_receipts(events, 0)
    choice = dict(**POLICY, cite_events=[0])
    note = verified_entry(choice, receipts, score, "after")
    assert "successes 0, failures 1" in note and "Team result 0/1" in note
    packet = dict(
        agent=0,
        phase="after",
        strategy=note,
        request={
            "format": memory_schema(receipts),
            "messages": [
                {
                    "content": json.dumps(
                        {
                            "action_history": ActionHistory.from_events(events).view(0),
                            "team_score": score,
                        }
                    )
                }
            ],
        },
        response={"message": {"content": json.dumps(choice)}},
    )
    assert verify_packet(packet, events, 0, score, "after") == note
    forged = deepcopy(packet)
    forged["response"]["message"]["content"] = json.dumps(
        dict(choice, cite_events=[0, 99])
    )
    with pytest.raises(ValueError, match="verified history"):
        verify_packet(forged, events, 0, score, "after")
    forged["rejected_citations"] = [99]
    assert verify_packet(forged, events, 0, score, "after") == note
    with pytest.raises(ValueError):
        verify_packet(
            dict(packet, strategy=note.replace("successes 0", "successes 1")),
            events,
            0,
            score,
            "after",
        )
    assert own_receipts(events, 1) == {}
    with pytest.raises(ValueError):
        verified_entry(choice, own_receipts(events, 1), score, "after")
    with pytest.raises(ValueError):
        verify_terminal(events, dict(score, solve_seconds=1))


@pytest.mark.parametrize("change", ["cancel", "operands", "result", "incomplete"])
def test_receipt_requires_corresponding_executed_action(change):
    events, _ = failed_snap()
    if change == "cancel":
        events[1]["reply"]["execute"] = False
    elif change == "operands":
        events[1]["reply"]["target"] = "0.1"
    elif change == "result":
        events[3]["result"] = True
    else:
        del events[3]
    with pytest.raises(ValueError):
        own_receipts(events, 0)


def test_invalid_reflection_preserves_facts_and_carryover_detects_file_edit(tmp_path):
    from swarm.skill_notes import record_skill, skill_path

    events, score = failed_snap()
    score["trial"] = 1
    previous = ""
    notes = []
    for phase, prefix in (("before", "before"), ("after", "strategy")):
        history = events if phase == "after" else []
        receipts = own_receipts(history, 0)
        raw = json.dumps(POLICY) if phase == "before" else "I attached everything!"
        note, flags = notebook_response(raw, receipts, score, phase, previous)
        feedback = dict(
            team_score=score,
            your_prior_summary=previous,
            action_history=ActionHistory.from_events(history).view(0),
        )
        packet = dict(
            agent=0,
            phase=phase,
            strategy=note,
            **flags,
            request={
                "format": memory_schema(receipts),
                "messages": [{"content": json.dumps(feedback)}],
            },
            response={"message": {"content": raw}},
        )
        (tmp_path / f"{prefix}-01.json").write_text(json.dumps([packet]))
        notes.append(note)
        previous = note
    (tmp_path / "trial-01.jsonl").write_text("\n".join(map(json.dumps, events)))
    saved = record_skill(tmp_path, 0, 1, *notes)
    assert read_verified_skill(tmp_path, 0, [score]) == saved
    assert (
        "successes 0, failures 1" in saved
        and "pre-game settings were retained" in saved
    )
    skill_path(tmp_path, 0).write_text(saved.replace("successes 0", "successes 1"))
    with pytest.raises(ValueError, match="carry-forward skill"):
        read_verified_skill(tmp_path, 0, [score])


def test_worksheet_uses_only_visible_measurements_and_preserves_direct_commands():
    obs = dict(
        strategy="Next search settings " + json.dumps(POLICY),
        verified_memory=3,
        held=[["1.0", 1, 1]],
        on_vase=[["0.0", 2, 2], ["0.1", 1, 1]],
        seams=[],
        bench_groups=[],
        own_failed_snaps=[],
        action_history={"records": []},
        own_fit_readings=[["0.0", "1.0", 0.92]],
    )
    obs["worksheet"] = worksheet(obs)
    fields = dict(
        action={"const": "snap"},
        source={"enum": ["1.0"]},
        target={"enum": ["0.0", "0.1"]},
    )
    branch = dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )
    schema = routed_schema(obs, {"anyOf": [branch]})
    assert valid_command(
        dict(route="direct", action="snap", source="1.0", target="0.1"), schema
    )
    wire = dict(route="worksheet", action="snap", pair="1.0>0.0")
    assert valid_command(wire, schema)
    assert decode_routed(wire, obs) == dict(action="snap", source="1.0", target="0.0")
    rejected = deepcopy(obs)
    rejected["own_failed_snaps"] = [["1.0", "0.0"]]
    rejected["worksheet"] = worksheet(rejected)
    assert not valid_command(wire, routed_schema(rejected, {"anyOf": [branch]}))


def test_known_failure_marker_only_uses_completed_receipt_and_preserves_price_and_consent():
    events, _ = failed_snap()
    failed = events[3]["receipt"]
    observation = dict(
        combined_solo_turn=1,
        verified_memory=5,
        worksheet={"test_at_or_above": 0.8, "unmeasured_rows": [], "measured_rows": []},
        action_history={"records": [{"events": [failed]}]},
    )
    fields = dict(
        action={"const": "snap"},
        source={"const": "1.0"},
        target={"enum": ["0.0|2|3", "0.1|2|3"]},
        execute={"type": "boolean"},
        attached_after={"type": "integer"},
    )
    base = dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )
    schema = routed_schema(observation, {"anyOf": [base]})
    (direct,) = schema["anyOf"]
    assert direct["properties"]["target"]["enum"] == [
        "0.0|2|3|prior_exact=false@0",
        "0.1|2|3",
    ]
    for approve in (False, True):
        wire = dict(
            route="direct",
            action="snap",
            source="1.0",
            target="0.0|2|3|prior_exact=false@0",
            execute=approve,
            attached_after=0,
        )
        assert valid_command(wire, schema)
        assert decode_routed(wire, observation)["target"] == "0.0"


def test_new_solo_schema_excludes_completed_failure_but_not_cancellations():
    from swarm.assembly_protocol import reply_schema
    from swarm.solo_turn import priced_schema

    events, _ = failed_snap()
    obs = dict(solo_diagnostic=True, combined_solo_turn=1, loose_count=1, verified_memory=5,
               action_contract_revision=1, decision_revision=2, neighbours=[], neighbour_faces={},
               collaboration=None, requests=[], seams=[], held=[["1.0", 1, 1]],
               on_vase=[["0.0", 1, 1], ["0.1", 1, 1]], action_history=ActionHistory.from_events(events).view(0),
               price_sheet=dict(rows=["1.0"], columns=["1.0", "0.0", "0.1"], check_s=[], split_s={},
                                grid=[[0, 1, 1]], price_codes=[[None]*3, [1, 2, 3]]),
               worksheet=dict(measured_rows=[], unmeasured_rows=[], test_at_or_above=0.8))
    direct = dict(route="direct", action="snap", source="1.0", target="0.0|2|3", execute=True, attached_after=1)

    def menu():
        return routed_schema(obs, priced_schema(obs, reply_schema(obs)))

    assert not valid_command(direct, menu())
    assert valid_command(dict(direct, target="0.1|2|3"), menu())
    obs["action_history"]["records"][0]["events"] = [{"status": "cancelled"}]
    assert valid_command(direct, menu())
