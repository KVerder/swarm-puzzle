import pytest

from swarm import qualification as gate


def games():
    def score(name, i):
        solved = i <= (6 if name == "model" else 5)
        return dict(policy=name, trial=i, fixture=str(i), agents=1, total=7, correct=7 if solved else 2,
                    exposure_ok=True, model_errors=0, suspended=[], decisions=30 if solved else 42,
                    complete=solved, solve_seconds=12 if solved else None,
                    stop="solved" if solved else "sample_complete")
    return {p: [score(p, i) for i in range(1, 11)] for p in gate.policies("optional")}


def test_minimum_and_comparable_controls():
    data = games()
    assert gate.assess(data, "optional", set())["passed"]
    data["model"][5] = dict(data["model"][6], trial=6, fixture="6", correct=6)
    report = gate.assess(data, "optional", set())
    assert all(report["beats"].values()) and not report["passed"]


def test_tie_needs_faster_matched_solves():
    data = games()
    data["first"] = [dict(row, policy="first") for row in data["model"]]
    assert not gate.assess(data, "optional", set())["passed"]
    data["first"][0]["solve_seconds"] += 1
    assert gate.assess(data, "optional", set())["passed"]
    data["dimensions"][5] = dict(data["model"][5], policy="dimensions", solve_seconds=10)
    assert not gate.assess(data, "optional", set())["passed"]


@pytest.mark.parametrize("change", [dict(model_errors=1), dict(suspended=[0]), dict(exposure_ok=False),
                                    dict(fixture="other"), dict(decisions=43), dict(agents=2)])
def test_reject_mismatched_or_failed_solo_games(change):
    data = games()
    data["model"][0].update(change)
    with pytest.raises(ValueError, match="ineligible"):
        gate.assess(data, "optional", set())


def test_no_shared_fractures_or_missing_controls():
    data = games()
    with pytest.raises(ValueError, match="held-out"):
        gate.assess(data, "optional", {"2"})
    del data["first"]
    with pytest.raises(ValueError, match="missing"):
        gate.assess(data, "optional", set())
    assert gate.assess(data, "off", set())["passed"]


def test_network_run_stops_before_cells_when_solo_fails(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from scripts import network_study as study
    from swarm import fixtures

    root = tmp_path / "public"
    root.mkdir()
    data = b'{"anchors":[1,2,3]}'
    (root / "observations-01.json").write_bytes(data)
    (root / "fractures.jsonl").write_text(json.dumps(dict(iteration=1, digest=study.digest(data))) + "\n")
    monkeypatch.setattr(fixtures, "load_entry", lambda root, private, entry, i: entry)
    monkeypatch.setattr(study.paired_trials, "record_model", lambda *a: {"digest": "fixture"})
    monkeypatch.setattr(study, "collect", lambda *a: pytest.fail("network collection started"))

    def fail(*args):
        raise ValueError("solo qualification failed")

    monkeypatch.setattr(study, "qualify", fail)
    args = SimpleNamespace(root=root, private=tmp_path, out=tmp_path / "out", policy="model",
                           assistance="optional", proposals=20, blocks=1, seed=1, seconds=10,
                           agents=10, noise=0.1, host="http://unused.invalid")
    with pytest.raises(ValueError, match="solo qualification failed"):
        study.run(args)
    assert json.loads((args.out / "failure.json").read_bytes())["phase"] == "solo"
    assert not (args.out / "scores.jsonl").exists()


def test_modified_solo_evidence_prevents_offline_analysis(tmp_path):
    import json
    from scripts import network_study as study

    folder = tmp_path / "solo"
    for policy, group in games().items():
        for i, row in enumerate(group, 1):
            cell = folder / f"{i:02}" / policy
            cell.mkdir(parents=True)
            (cell / "score.json").write_text(json.dumps(row))
    report = gate.evidence(folder, "optional", set())
    settings = dict(policy="model", assistance="optional", fixtures=[], qualification=report,
                    protocol=dict(decision_revision=2))
    (tmp_path / "qualification.json").write_text(json.dumps(report))
    (tmp_path / "study.json").write_text(json.dumps(dict(settings=settings)))
    (folder / "01/model/score.json").write_text(json.dumps(dict(games()["model"][0], decisions=31)))
    with pytest.raises(ValueError, match="evidence changed"):
        study.analyze(tmp_path, None, None)
