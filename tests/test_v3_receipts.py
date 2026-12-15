"""Capture through the real adapter, then disconnect and verify retained evidence."""

import json

import pytest

from swarm.v3 import model
from swarm.v3.model_stations import scenario
from swarm.v3.receipts import ReceiptError, validate_receipt


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    weights, server = tmp_path / "model.gguf", tmp_path / "server"
    weights.write_bytes(b"fake")
    server.write_bytes(b"stub")
    trial = scenario(72, "parallel", 4)
    trial.view["note"] = "[INST] <notice> é"

    def post(self, path, payload=None):
        if path == "/props":
            return {
                "default_generation_settings": {"n_ctx": 4096, "params": {}},
                "chat_template": "[INST]...[/INST]",
                "model_path": str(weights),
                "total_slots": 2,
                "build_info": "test",
                "model_alias": "test",
                "model_ftype": "Q4",
            }
        if path == "/apply-template":
            return {"prompt": "[INST]" + payload["messages"][0]["content"] + "[/INST]"}
        if path == "/tokenize":
            return {"tokens": [0, 100, 42]}
        assert path == "/completion"
        raw = model.compact({"work": trial.work, "packet": trial.packet, "note": "é"})
        return {
            "generation_settings": {**payload, "grammar": "grammar"},
            "content": raw,
            "stop_type": "eos",
            "stop": True,
            "model": "test",
            "truncated": False,
            "tokens_evaluated": 3,
            "tokens_predicted": 9,
        }

    monkeypatch.setattr(model.LocalModel, "_post", post)
    agent = model.LocalModel("http://127.0.0.1:1122", weights, server)
    return agent, trial


@pytest.fixture
def recorded(deployment, monkeypatch):
    agent, trial = deployment
    result = agent.decide(trial.view, trial.seed)
    monkeypatch.setattr(model.LocalModel, "_post", lambda *_: pytest.fail("offline check called server"))
    agent.weights.unlink()
    agent.server.unlink()
    return trial.view, trial.seed, agent.identity, result


def test_rebuild_request_from_exact_actor_view_and_seed(recorded):
    view, seed, identity, result = recorded
    validate_receipt(*recorded)
    for altered in (seed + 1, -1, False):
        with pytest.raises(ReceiptError):
            validate_receipt(view, altered, identity, result)
    with pytest.raises(ReceiptError):
        validate_receipt({**view, "note": "changed"}, seed, identity, result)
    with pytest.raises(ReceiptError):
        validate_receipt(view, seed, {**identity, "weights_sha256": "f" * 64}, result)


@pytest.mark.parametrize(
    "finish,raw",
    [
        ("limit", '{"work":{"kind":"idle"}}'),
        ("eos", '["idle"]'),
        ("eos", ""),
        ("eos", '{"work":0,"work":1}'),
        ("eos", '{"work":NaN}'),
        ("eos", "invalid"),
    ],
)
def test_invalid_player_output_is_charged_as_returned(recorded, finish, raw):
    result = recorded[-1]
    result.update(raw=raw, reply=None)
    result["metrics"]["finish"] = finish
    validate_receipt(*recorded)
    result["reply"] = {"work": {"kind": "idle"}}
    with pytest.raises(ReceiptError, match="parsed"):
        validate_receipt(*recorded)


@pytest.mark.parametrize(
    "field,value",
    [
        ("input_tokens", 4),
        ("output_tokens", 513),
        ("output_tokens", True),
        ("elapsed_s", -1),
        ("elapsed_s", float("inf")),
        ("finish", "word"),
        ("settings_sha256", None),
        ("grammar_sha256", "bad"),
        ("rendered_sha256", "0" * 64),
        ("request_sha256", "0" * 64),
    ],
)
def test_unreliable_metadata_is_rejected(recorded, field, value):
    recorded[-1]["metrics"][field] = value
    with pytest.raises(ReceiptError):
        validate_receipt(*recorded)


@pytest.mark.parametrize("change", ["grammar", "seed", "tokens", "capacity", "sampling", "turn", "reply"])
def test_changed_evidence_fails_even_with_recomputed_hashes(recorded, change):
    result = recorded[-1]
    request = json.loads(result["request_json"])
    if change == "grammar":
        request["json_schema"]["properties"]["work"]["anyOf"].reverse()
    elif change == "seed":
        request["seed"] += 1
    elif change == "tokens":
        request["prompt"][0] = False
    elif change == "capacity":
        request["prompt"] = [1] * 2049
        result["metrics"]["input_tokens"] = 2049
    elif change == "sampling":
        request["temperature"] = 0.1
    elif change == "turn":
        result["rendered"] = result["rendered"].replace("notice", "alternate")
        result["metrics"]["rendered_sha256"] = model.sha(result["rendered"])
    elif change == "reply":
        result.update(raw='{"note":false}', reply={"note": 0})
    result["request_json"] = model.compact(request)
    result["metrics"]["request_sha256"] = model.sha(result["request_json"])
    with pytest.raises(ReceiptError):
        validate_receipt(*recorded)


def test_play_preflights_every_pending_actor_before_first_generation(deployment, tmp_path, monkeypatch):
    import networkx as nx

    from swarm.v3.engine import settings
    from swarm.v3.puzzle import _deal
    from swarm.v3.run import play

    agent, _ = deployment
    path = tmp_path / "game"
    graph = nx.path_graph(2)
    sites = [(20000 * i, 0, 0) for i in range(9)]
    centers = [(20 * i, 0, 0) for i in range(9)]
    contacts = {(i, i + 1): (40, 50, 1, (20 * i + 10, 0, 0), (1, 0, 0)) for i in range(8)}
    puzzle = _deal(3, sites, 9, centers, [1] * 9, contacts)
    manifest = {
        "controller": "model",
        "model": agent.identity,
        "workers": 2,
        "rules": settings(17, horizon=1),
    }
    events = []
    post = agent._post

    def traced(route, payload=None):
        if route in ("/tokenize", "/completion"):
            events.append(route)
        if route == "/tokenize" and len(events) == 2:
            return {"tokens": [9] * 2049}
        result = post(route, payload)
        if route == "/completion":
            result["content"] = '{"work":{"kind":"idle"},"packet":{"kind":"none"}}'
        return result

    monkeypatch.setattr(agent, "_post", traced)
    with pytest.raises(model.ModelError, match="Refusing truncation"):
        play(path, manifest, puzzle, graph, model=agent)
    assert events == ["/tokenize", "/tokenize"]
    result = play(path, manifest, puzzle, graph, model=agent)
    assert events == ["/tokenize"] * 4 + ["/completion"] * 2
    assert result["invalid"] == 0 and result["decisions"] == 2
    monkeypatch.setattr(agent, "_post", lambda *_: pytest.fail("server contacted on replay"))
    assert play(path, manifest, puzzle, graph, model=agent) == result
    assert play(path, manifest, puzzle, graph, verify=True, expected=result["seal"]) == result
