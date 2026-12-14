"""Failure probes for the matched study. No model or network needed."""

import io
import json
from copy import deepcopy
from types import SimpleNamespace

import pytest
from scripts import logical_pilot as pilot, network_study as study, paired_trials
from scripts.audit_request_opportunities import audit
from scripts.check_paired_trials import replay, rows, verify_choice
from scripts.team_audit import verify_ledger
from swarm import fixtures, team
from swarm.asset import save_puzzle
from swarm.study import cells, digest, pin
from swarm.verified_memory import verify_packet


@pytest.fixture
def puzzle(pz16, tmp_path):
    root, private = tmp_path / "public", tmp_path / "private"
    root.mkdir()
    private.mkdir(mode=0o700)
    asset = private / "fracture-01"
    asset.mkdir()
    save_puzzle(pz16, asset)
    data = root / "observations-01.json"
    pilot.prepare(asset, asset / "siblings.json", data)
    entry = fixtures.bind(
        dict(iteration=1, seed=3, digest=digest(data.read_bytes())), asset, data.read_bytes()
    )
    (root / "fractures.jsonl").write_text(json.dumps(entry) + "\n")
    return root, asset, entry


@pytest.mark.parametrize("name", ["puzzle.json", "puzzle.npz", "siblings.json"])
def test_private_file_swap_fails_before_inference(puzzle, name):
    root, asset, entry = puzzle
    (asset / name).write_bytes(b"other fracture")
    with pytest.raises(ValueError, match="private fixture"):
        fixtures.load_entry(root, asset.parent, entry, 1)


def test_legacy_answer_swap_fails_even_without_hash(puzzle):
    root, asset, entry = puzzle
    entry.pop("private_hashes")
    (asset / "siblings.json").write_text("[]")
    with pytest.raises(ValueError, match="answer key"):
        fixtures.load_entry(root, asset.parent, entry, 1)


def test_distinct_speed_and_completion_effects():
    data = [
        dict(
            c,
            fixture="one",
            progress=1.0,
            complete=True,
            solve_seconds=10 if c["degree"] == 6 else 100,
            exposure_ok=True,
        )
        for c in cells(14, 0)
    ]
    effects = study.contrasts(data)
    key = "full k6 minus k4 lattice"
    assert effects["solve_seconds"][key]["mean"] == -90
    assert effects["completion_probability"][key]["mean"] == 0
    assert "full minus messages lattice k4" in effects
    for row in data:
        row.update(horizon=30, restricted_seconds=min(row["solve_seconds"], 30), complete=row["degree"] == 6)
    effects = study.contrasts(data)
    assert effects["restricted_solve_seconds"][key]["mean"] == -20
    assert effects["completion_probability"][key]["mean"] == 1
    for row in data:
        row.update(progress=0.0, complete=False, solve_seconds=None, restricted_seconds=30)
    assert study.contrasts(data)["restricted_solve_seconds"][key]["mean"] == 0
    for mutate in (
        dict(agents=15),
        dict(policy="another"),
        dict(fixture="other"),
        dict(graph_edges=[]),
        dict(model_errors=1),
        dict(suspended=[2]),
        dict(exposure_ok=False),
    ):
        with pytest.raises(ValueError):
            study.contrasts([{**data[0], **mutate}, *data[1:]])
    with pytest.raises(ValueError):
        study.contrasts(data[:-1])


def mock_play(puzzle, tmp_path, monkeypatch, *, invalid=False, cap=18, stop=None):
    root, asset, entry = puzzle
    folder = tmp_path / "study"
    folder.mkdir()
    model = dict(digest=pilot.MODEL_ID)
    (folder / "model.json").write_text(json.dumps(model))
    design = cells(10, 0)
    cell = next(c for c in design if c["communication"] == "messages")
    config = dict(policy="model", proposals=cap, seconds=45, assistance="off", noise=0.1)
    key = pin(folder / "study.json", dict(cells=design, fixtures=[entry], model=model, **config))
    args = SimpleNamespace(root=root, private=asset.parent, host="http://mock.invalid", **config)

    def backend(req, timeout):
        body = json.loads(req.data)
        obs = json.loads(body["messages"][1]["content"])
        if "team_score" in obs:
            assert set(body["format"]["properties"]) == {"future_plan"}
            reply = dict(future_plan="Relay observations.")
        elif invalid:
            reply = dict(action="fabricated")
        elif obs["agent"] < 4 and obs["action_history"]["turns"] == 0:
            reply = dict(
                action="inspect_edges", source=obs["held"][0][0], target=obs["on_vase"][obs["agent"]][0]
            )
        else:
            reply = dict(action="message", to=float(obs["neighbours"][0]), message="hello")
        return io.BytesIO(
            json.dumps(
                dict(message=dict(content=json.dumps(reply)), prompt_eval_count=5, eval_count=2)
            ).encode()
        )

    folder = folder / "cell"
    with monkeypatch.context() as m:
        m.setattr(pilot, "urlopen", backend)
        m.setattr(paired_trials, "urlopen", backend)
        if stop:
            original = pilot.trial

            def limited(*a, **kw):
                return original(*a, **kw, replay_wall_stop=stop)

            m.setattr(pilot, "trial", limited)
        result = study.play(args, folder, cell, entry, key)
    return result, folder


@pytest.mark.parametrize("cap,attempts", [(10, 10), (None, 30)])
def test_failed_arm_is_quarantined(puzzle, tmp_path, monkeypatch, cap, attempts):
    score, folder = mock_play(puzzle, tmp_path, monkeypatch, invalid=True, cap=cap)
    assert score["decisions"] == score["model_errors"] == attempts
    assert score["decoded"] == score["executable"] == 0 and not score["exposure_ok"]
    if cap is None:
        assert len(score["suspended"]) == 10 and score["stop"] == "retry_limit"
    with pytest.raises(ValueError, match="exposure"):
        study.contrasts([score])


def test_interrupted_replay_and_provenance(puzzle, tmp_path, monkeypatch):
    root, asset, _ = puzzle
    result, folder = mock_play(puzzle, tmp_path, monkeypatch, stop=16)
    assert result["stop"] == "wall_deadline" and result["decisions"] == 16
    assert not result["exposure_ok"]
    log = folder / "trial.jsonl"
    plans = json.loads((folder / "plans.json").read_text())
    public = json.loads((root / "observations-01.json").read_text())
    notes = [p["strategy"] for p in plans]
    replay(log, asset, public, notes, None)
    records = rows(log)
    decision = next(r for r in records if r["type"] == "decision")
    for field in ("model", "seed", "temperature", "role", "extra"):
        changed = deepcopy(decision)
        body = changed["reply"]["_audit"]["request"]
        if field == "model":
            body["model"] = "other"
        elif field == "role":
            body["messages"][0]["role"] = "user"
        elif field == "extra":
            body["messages"].insert(1, dict(role="system", content="extra"))
        else:
            body["options"][field] = 123
        with pytest.raises(ValueError):
            verify_choice(changed)
    plan = deepcopy(plans[0])
    msg = plan["request"]["messages"][1]
    content = json.loads(msg["content"])
    content["team_score"]["neighbours"] = [999]
    msg["content"] = json.dumps(content)
    with pytest.raises(ValueError, match="notebook request"):
        verify_packet(plan, [], 0, {}, "before", team.player_goal(records[0], 0))
    ledger = folder / "calls.jsonl"
    ledger.write_text("\n".join(ledger.read_text().splitlines()[:-1]))
    with pytest.raises(ValueError, match="incomplete"):
        verify_ledger(ledger, records, plans)
    records[0]["manifest"]["study_hash"] = "forged"
    log.write_text("".join(json.dumps(e) + "\n" for e in records))
    with pytest.raises(ValueError, match="identity"):
        replay(log, asset, public, notes, None)


def test_modern_inspection_rank():
    def line(page):
        return json.dumps(
            dict(
                type="decision",
                reply=dict(action="inspect_edges", source="1.0", target="3.1"),
                observation=dict(capability_revision=2, requests=[], **page),
            )
        )

    def sheet(pair=None):
        return dict(
            worksheet=dict(
                unmeasured_count=5, unmeasured_rows=[dict(pair=pair, target_location="vase")] if pair else []
            )
        )

    counts, _, ranks, _, _ = audit([line(sheet("1.0>3.1")), line(sheet("1.0>4.1")), line(sheet()), line({})])
    assert ranks == {1: 1}
    assert counts["empty_page"] == counts["pair_off_page"] == counts["worksheet_disabled"] == 1
