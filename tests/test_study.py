import io
import json

import pytest

from scripts import diagnostic_trial, paired_trials
from scripts import logical_pilot as pilot
from scripts.audit_assembly import verify_calls
from scripts.check_paired_trials import replay, rows
from scripts.network_study import contrasts
from swarm import model_calls
from swarm.asset import save_puzzle
from swarm.experiment import Experiment
from swarm.study import cells, digest, pin
from swarm.verified_memory import read_verified_skills


def test_fully_matched_cells_and_paired_estimates():
    design = cells(14, 17)
    assert design == cells(14, 17) and len(design) == 12
    assert len({tuple(c["seats"]) for c in design}) == 1
    assert len({c["deal_seed"] for c in design}) == 1
    for cell in design:
        assert cell["metrics"]["edges"] == 7 * cell["degree"]
        assert cell["metrics"]["degrees"] == [cell["degree"]] * 14
        assert cell["metrics"]["components"] == 1
    fake = [dict(c, progress=c["degree"] / 10, exposure_ok=True) for c in design]
    assert contrasts(fake)["silent k6 minus k4 lattice"]["mean"] == pytest.approx(0.2)
    with pytest.raises(ValueError, match="incomplete exposure"):
        contrasts([{**fake[0], "exposure_ok": False}])


def test_manifest_drift_cannot_overwrite(tmp_path):
    file = tmp_path / "study.json"
    pin(file, dict(agents=3))
    before = file.read_bytes()
    with pytest.raises(ValueError, match="identity"):
        pin(file, dict(agents=4), resume=True)
    assert file.read_bytes() == before


@pytest.mark.parametrize("content", [b"broken", b'{"message":{}}', b'{"done_reason":"length"}'])
def test_failed_attempts_are_auditable(tmp_path, content):
    file = tmp_path / "calls.jsonl"

    def send():
        with model_calls.exchange(
            "http://example.invalid", {"options": {}}, 1, lambda *a, **k: io.BytesIO(content)
        ):
            pytest.fail("response was unusable")

    with pytest.raises(model_calls.CallError):
        model_calls.traced(file, "decision", "1.2.3", send)
    start, end = rows(file)
    assert start["call_id"] == end["call_id"]
    assert end["state"] == "failed" and ("response" in end or "raw" in end)
    assert model_calls.usage({"decision": [end]})[1] == 1


def test_model_adapter_and_series_resume(pz16, tmp_path, monkeypatch):
    """Exercise the full model path with recorded-format packets and a bounded proposal window."""
    root = tmp_path / "public"
    root.mkdir()
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    out = tmp_path / "games"
    ledger = []
    for n in (1, 2):
        asset = private / f"fracture-{n:02}"
        asset.mkdir()
        save_puzzle(pz16, asset)
        data = root / f"observations-{n:02}.json"
        pilot.prepare(asset, asset / "siblings.json", data)
        ledger.append(json.dumps(dict(iteration=n, seed=3, digest=digest(data.read_bytes()))))
    (root / "fractures.jsonl").write_text("\n".join(ledger))
    errors = {0}
    reflection_timeouts = [True]

    def backend(req, timeout):
        if isinstance(req, str) and req.endswith("/api/version"):
            packet = {"version": "test-server"}
        elif isinstance(req, str):
            packet = dict(models=[dict(name=pilot.MODEL, digest=pilot.MODEL_ID, size=1, details={})])
        elif req.full_url.endswith("/show"):
            packet = {"model_info": {"general.parameter_count": 1}}
        else:
            body = json.loads(req.data)
            view = json.loads(body["messages"][1]["content"])
            if "team_score" in view:
                if view.get("phase") == "after" and reflection_timeouts:
                    reflection_timeouts.pop()
                    raise TimeoutError("reflection timeout")
                choice = dict(
                    worksheet_order="inventory order",
                    search_location="both locations",
                    test_at_or_above="0.7",
                    future_plan="Ask a neighbour before a long move.",
                )
                if "cite_events" in body["format"]["properties"]:
                    choice["cite_events"] = []
            elif view["agent"] in errors:
                errors.remove(view["agent"])
                choice = dict(action="fabricated")
            else:
                choice = dict(action="message", to="all", message="hello")
            packet = dict(message=dict(content=json.dumps(choice)), prompt_eval_count=12, eval_count=3)
        return io.BytesIO(json.dumps(packet).encode())

    monkeypatch.setattr(pilot, "urlopen", backend)
    monkeypatch.setattr(paired_trials, "urlopen", backend)
    original = pilot.trial

    def short(*a, **kw):
        kw.setdefault("sample_turns", 5)
        return original(*a, **kw)

    monkeypatch.setattr(pilot, "trial", short)
    for i in (1, 2):
        config = Experiment(fracture=i, agents=2)
        diagnostic_trial.run(
            root, private, out, "http://example.invalid", config, team_series=True, render_last=False
        )
        log = out / f"trial-{i:02}.jsonl"
        records = rows(log)
        plans, post = [
            json.loads((out / f"{label}-{i:02}.json").read_text()) for label in ("before", "strategy")
        ]
        score = rows(out / "scores.jsonl")[-1]
        assert score["decisions"] == 5 and score["tokens"]["decision_input"] == 60
        assert score["policy"] == "model"
        assert score["initial_worksheet_orders"] == ["inventory order"] * 2
        for agent, plan in enumerate(plans):
            guide = json.loads(plan["request"]["messages"][1]["content"])["mechanics"]
            snapshot = out / "skills" / f"agent-{agent:02}" / "history" / f"game-{i:02}.md"
            assert snapshot.read_text() == guide
            assert json.loads(post[agent]["request"]["messages"][1]["content"])["mechanics"] == guide
            decision = next(r for r in records if r["type"] == "decision" and r["agent"] == agent)
            assert decision["reply"]["_audit"]["request"]["messages"][0]["content"] == guide
        verify_calls(records, plans, post, score, (i - 1) * 135)
        replay(
            log,
            private / f"fracture-{i:02}",
            json.loads((root / f"observations-{i:02}.json").read_text()),
            [p["strategy"] for p in plans],
            None,
        )
    assert json.loads((out / "model.json").read_bytes())["ollama_version"] == "test-server"
    assert not reflection_timeouts
    assert sum(len(p.get("previous_attempts", [])) for p in json.loads(
        (out / "strategy-01.json").read_text())) == 1
    assert any(e["state"] == "failed" for e in rows(out / "calls.jsonl"))
    assert "Ask a neighbour" in read_verified_skills(out, range(2), rows(out / "scores.jsonl"))[0]
