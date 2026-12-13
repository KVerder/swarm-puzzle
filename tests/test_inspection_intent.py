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
