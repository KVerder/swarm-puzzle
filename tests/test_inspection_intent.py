from scripts.logical_pilot import cost_review_request
from swarm.assembly_protocol import inspection_groups


def test_fit_modes_cover_every_original_pair_and_reversed_repeat():
    held = ["0.0", "1.0", "4.0"]
    targets = held + ["2.0", "3.0"]
    readings = [["0.0", "1.0", 0], ["1.0", "2.0", .0315]]
    choices = [(kind, a, b) for kind, sources, ts in inspection_groups(held, targets, readings)
               for a in sources for b in ts]
    assert len(choices) == len(held) * len(targets)
    assert {(a,b) for _,a,b in choices} == {(a,b) for a in held for b in targets}
    assert {(a,b) for kind,a,b in choices if kind == "recheck"} == {
        ("0.0", "1.0"), ("1.0", "0.0"), ("1.0", "2.0")}


def test_quote_shows_prior_even_when_zero_and_operands_reversed():
    import json
    obs = {"inspection_intent": True, "own_fit_readings": [["0.0","1.0",0.0]],
           "action_history": {}, "strategy": ""}
    def wording(target):
        request = cost_review_request(obs, {"action":"fit","source":"1.0","target":target}, {})
        return json.loads(request["messages"][1]["content"])["decision"]
    assert "at 0.0" in wording("0.0")
    assert "not measured" in wording("2.0")


def test_prediction_before_motion_and_group_snap_count():
    import pytest
    from scripts.audit_solo_series import verify_predictions

    records = [
        {"type": "cost_review", "decision_id":"A", "approved":True},
        {"type": "prediction", "decision_id":"A", "attached_before":0, "reply":{"attached_after":1}},
        {"type": "scheduled", "decision_id":"A"},
        {"type": "completed", "decision_id":"A", "kind":"snap", "result":True, "followers":{"2":[]}},
        {"type": "final", "correct":2}]
    assert verify_predictions(records) == [{"decision_id":"A", "command":"snap", "predicted":1, "actual":2}]
    with pytest.raises(ValueError, match="before observer prediction"):
        verify_predictions([records[0], records[2], records[1], *records[3:]])


def test_versioned_manual_preserves_historical_command_and_explains_new_scale():
    from swarm.assembly_protocol import solo_manual

    assert "`fit(source, target)`" in solo_manual(2)
    assert "`inspect_edges(source, target)`" in solo_manual(3)
    assert "0 = poorest match. 1 = closest match." in solo_manual(3)
