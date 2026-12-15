"""Crash boundaries spanning the register, game database and redundant results."""

import json
from functools import cache
from types import SimpleNamespace

import pytest

from swarm.v3 import register, study
from swarm.v3.journal import Journal, UncertainDispatch


@pytest.fixture(scope="module")
def generate():
    # Reuse only the immutable geometry for these same two addressed draws.
    return cache(register.generate)


@pytest.fixture(autouse=True)
def shared_geometry(monkeypatch, generate):
    monkeypatch.setattr(register, "generate", generate)


def test_saved_design_is_immediately_resumable(tmp_path, monkeypatch):
    path = tmp_path / "demo"
    original = register.write_once

    def interrupt(file, data):
        original(file, data)
        if file.name == "design.json":
            raise InterruptedError

    with monkeypatch.context() as patch:
        patch.setattr(register, "write_once", interrupt)
        with pytest.raises(InterruptedError):
            register.prepare(path, size=9, seed=64, horizon=1)
    for width in (0, -1, True, 1.5):
        with pytest.raises(ValueError, match="generator width"):
            register.resume(path, processes=width)
    sha = register.resume(path)
    assert register.load(path, sha)[1] == sha
    (path / "design.sha256").write_text('"corrupt"')
    with pytest.raises(ValueError, match="changed design"):
        register.resume(path)


@pytest.mark.parametrize("stage", ["sqlite", "marker", "play"])
def test_startup_interruption_before_any_decision_is_recoverable(tmp_path, monkeypatch, stage):
    path = tmp_path / "demo"
    sha = register.prepare(path, size=9, seed=64, horizon=1)

    def interrupt(*args, **kwargs):
        raise InterruptedError

    with monkeypatch.context() as patch:
        if stage == "sqlite":
            patch.setattr(Journal, "_append", interrupt)
        elif stage == "marker":
            patch.setattr(study, "write_once", interrupt)
        else:
            patch.setattr(study, "play", interrupt)
        with pytest.raises(InterruptedError):
            study.collect(path, verify=False, expected=sha)
    assert (path / "000000-tiny.started").exists() == (stage == "play")
    assert (path / "000000-tiny.sqlite").exists() == (stage != "sqlite")
    report = study.collect(path, verify=False, expected=sha)
    assert report == study.collect(path, verify=True, expected=sha)
    assert not report["missing"]


def test_ambiguous_model_call_is_never_reissued(tmp_path):
    path = tmp_path / "demo"
    calls = []

    def decide(view, seed):
        calls.append(seed)
        raise TimeoutError

    model = SimpleNamespace(identity={"slots": 1}, decide=decide)
    sha = register.prepare(path, size=9, seed=64, horizon=1, controller="model", model=model)
    for _ in range(2):
        with pytest.raises(UncertainDispatch):
            study.collect(path, verify=False, expected=sha, model=model)
    assert len(calls) == 1
    assert len(study.collect(path, verify=True, expected=sha)["missing"]) == 1


def test_missing_result_recovered_only_from_matching_report_and_journal(tmp_path, monkeypatch):
    path = tmp_path / "demo"
    sha = register.prepare(path, size=9, seed=64, horizon=1)
    report = study.collect(path, verify=False, expected=sha)
    record = path / "000000-tiny.result.json"
    prior = record.read_bytes()
    record.unlink()
    play = study.play

    def replay_only(*args, **kwargs):
        assert kwargs.get("verify") and kwargs.get("expected")
        return play(*args, **kwargs)

    monkeypatch.setattr(study, "play", replay_only)
    assert study.collect(path, verify=True, expected=sha) == report
    assert not record.exists()
    assert study.collect(path, verify=False, expected=sha) == report
    assert record.read_bytes() == prior

    report["rows"][0]["seal"] = "0" * 64
    (path / "results.json").write_text(json.dumps(report))
    assert study.collect(path, verify=True, expected=sha)["missing"]
    record.unlink()
    assert study.collect(path, verify=True, expected=sha)["missing"]
    (path / "results.json").write_text("corrupt")
    with pytest.raises(ValueError, match="result absent"):
        study.collect(path, verify=False, expected=sha)
    assert not record.exists()


def test_excessive_nesting_does_not_discard_other_games(tmp_path):
    path = tmp_path / "demo"
    sha = register.prepare(path, size=9, seed=64, horizon=1, blocks=2)
    study.collect(path, verify=False, expected=sha)
    for name in ("000000-tiny.result.json", "000000.json"):
        (path / name).write_text("[" * 10000 + "]" * 10000)
        report = study.collect(path, verify=True, expected=sha)
        assert [r["block"] for r in report["rows"]] == ["000001"]
        assert [r["block"] for r in report["missing"]] == ["000000"]
