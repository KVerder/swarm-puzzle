"""Test the operations check with a sealed log generated from a public fixture."""

import json

import pytest

from scripts import v31_operations as ops
from swarm.v3 import model, register
from swarm.v3.journal import Journal
from swarm.v3.model_stations import scenario


def sample(tmp_path, monkeypatch, alteration=None):
    view = scenario(24, "fine", 2).view
    a = view["actor"]
    q = {
        "from": view["neighbours"][0], "to": a,
        "piece": view["groups"][0][0], "request": "a" * 24, "expires": 22,
    }
    view["requests"] = [q]
    request = {"json_schema": model.schema(view, 23)}
    timing = dict(prompt_ms=600, predicted_ms=300, cache_n=0)
    envelope = dict(
        rendered=model.compact(view), request_json=model.compact(request),
        reply=dict(work=dict(kind="idle"), packet=dict(kind="none")),
        metrics=dict(input_tokens=30, elapsed_s=1.05, timings=timing),
    )
    if alteration == "missing":
        envelope["rendered"] = ""
    if alteration == "grammar":
        request["json_schema"]["properties"]["work"]["anyOf"] = []
        envelope["request_json"] = model.compact(request)
    if alteration == "cache":
        timing["cache_n"] = 30
    root = "test"
    b = dict(block="000000", games=[dict(cell="public")], game_seed=1, puzzle="dummy")
    m = dict(phase="engineering", blocks=[b], rules={}, model={}, workers=1)
    monkeypatch.setattr(register, "load", lambda path, expected: (m, root))
    header = dict(register=root, block="000000", cell="public", controller="model",
                  puzzle="dummy", rules=dict(seed=1), model={}, workers=1)
    with Journal(tmp_path / "000000-public.sqlite", header) as journal:
        journal.collect(1, {a: view}, lambda actor, obs: envelope)
        journal.commit(1, dict(step=1))
        seal = journal.seal(dict(solved=False))
    archive = tmp_path / "saved.json"
    data = dict(register=root, phase=m["phase"], missing=[], gate=dict(complete=True, decisions=1),
                rows=[dict(block="000000", cell="public", seal=seal, input_tokens=30)])
    archive.write_text(json.dumps(data))
    return ops.summarize(tmp_path, root, archive)


def test_count_feasible_unfulfilled_gift(tmp_path, monkeypatch):
    summary = sample(tmp_path, monkeypatch)
    assert summary["transfer_check"]["recipient_opportunities"] == 1
    assert summary["transfer_check"]["attempted_gifts"] == 0
    assert summary["prompt_ms"] == 600 and summary["api_s"] == 1.05


@pytest.mark.parametrize("change", ["missing", "grammar", "cache"])
def test_refuse_inconsistent_assumptions(tmp_path, monkeypatch, change):
    with pytest.raises(ValueError, match="missing request|missing from grammar|prompt reuse"):
        sample(tmp_path, monkeypatch, change)
