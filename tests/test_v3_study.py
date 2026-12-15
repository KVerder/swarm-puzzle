"""End-to-end registration, qualification, interruption and analysis."""

import json
from pathlib import Path
from types import SimpleNamespace

import networkx as nx
import pytest

from swarm.v3 import analysis, register, study
from swarm.v3.keys import digest


def test_seed_register_and_paired_topology():
    a = register.assignments("test", "demo", "000000", 45)
    assert a == register.assignments("test", "demo", "000000", 45)
    assert a != register.assignments("test", "pilot", "000000", 45)
    assert {g["cell"] for g in a["games"]} == set(analysis.CELLS)
    for g in a["games"]:
        n = nx.Graph(g["edges"])
        assert nx.is_connected(n)
        assert set(dict(n.degree).values()) == {int(g["cell"][-1])}


def test_real_resume_replay_and_tamper(tmp_path, monkeypatch):
    path = tmp_path / "demo"
    original = register._prepare_block

    def crash(args):
        original(args)
        raise RuntimeError("power loss")

    monkeypatch.setattr(register, "_prepare_block", crash)
    with pytest.raises(RuntimeError, match="power loss"):
        register.prepare(path, size=9, horizon=4, seed=64)
    assert (path / "000000.draw.json").is_file()
    monkeypatch.setattr(register, "_prepare_block", original)
    with monkeypatch.context() as m:
        m.setattr(register, "generate", lambda *args: pytest.fail("repeated a completed draw"))
        commitment = register.resume(path)
    with pytest.raises(FileExistsError):
        register.prepare(path, size=9)
    run = study.collect(path, verify=False, expected=commitment)
    assert run == study.collect(path, verify=False, expected=commitment)
    assert run == study.collect(path, verify=True, expected=commitment, redraw=True)
    assert not run["missing"] and run["rows"][0]["packets"] > 0
    with pytest.raises(ValueError, match="commitment"):
        study.collect(path, verify=True, expected="other")
    record = next(path.glob("*.result.json"))
    raw = json.loads(record.read_bytes())
    raw["outcome"]["solved"] = not raw["outcome"]["solved"]
    record.write_text(json.dumps(raw))
    report = study.collect(path, verify=True)
    assert len(report["missing"]) == 1 and not report["rows"]
    with pytest.raises(ValueError, match="changed"):
        study.collect(path, verify=False)


def test_missing_database_cannot_redispatch(tmp_path):
    path = tmp_path / "demo"
    register.prepare(path, size=10, horizon=1, seed=33)
    study.collect(path, verify=False)
    for suffix in ("*.sqlite", "*.result.json", "results.json"):
        next(path.glob(suffix)).unlink()
    with pytest.raises(ValueError, match="refuse redispatch"):
        study.collect(path, verify=False)
    assert study.collect(path, verify=True)["missing"]


def test_real_full_block_with_loss(tmp_path):
    path = tmp_path / "network"
    sha = register.prepare(path, horizon=2, seed="315031")
    complete = study.collect(path, verify=False, expected=sha)
    assert complete["analysis"]["status"] == "descriptive" and len(complete["rows"]) == 4
    assert complete == study.collect(path, verify=True)
    (path / "000000-modular6.sqlite").write_bytes(b"corrupt")
    report = study.collect(path, verify=True)
    assert report["analysis"]["status"] == "incomplete"
    assert len(report["rows"]) == 3 and not report["analysis"]["effects"]
    assert report["missing"][0]["cell"] == "modular6"
    (path / "000000.json").unlink()
    report = study.collect(path, verify=True)
    assert len(report["missing"]) == 4 and not report["rows"]
    assert sorted(report["analysis"]["bounds"].values()) == [[-2, 2], [-1, 1], [-1, 1]]


@pytest.mark.parametrize("phase", register.PHASES[1:])
def test_demo_cannot_be_promoted_to_evidence(tmp_path, phase):
    path = tmp_path / "demo"
    with pytest.raises(ValueError):
        register.prepare(path, phase=phase)
    with pytest.raises(ValueError):
        register.prepare(
            path,
            controller="model",
            model=SimpleNamespace(identity={}),
            phase=phase,
            seed="public",
            profile="fine" if phase == "confirm" else "descriptive",
        )
    assert not path.exists()


def test_non_demo_requires_pinned_commitment(tmp_path):
    register.prepare(tmp_path / "d", size=9, seed=64)
    path = tmp_path / "d"
    manifest, _ = register.load(path)
    manifest["phase"] = "engineering"
    (path / "manifest.json").write_text(json.dumps(manifest))
    (path / "commitment.json").write_text(json.dumps(digest(manifest)))
    with pytest.raises(ValueError, match="independently recorded"):
        register.load(path)


def test_solo_requires_absolute_and_relative_competence():
    rows = [
        {"cell": "candidate", "solved": i < 6, "placed": 7 if i < 6 else 0, "decisions": 20, "invalid": 1}
        for i in range(10)
    ]
    rows += [{"cell": "uniform", "placed": 4} for _ in range(10)]
    assert study.gate("solo", rows, True)["passed"]
    assert not study.gate("solo", rows, False)["passed"]
    rows[-1]["placed"] = 6
    assert not study.gate("solo", rows, True)["passed"]
    rows[-1]["placed"] = 1
    rows[0]["invalid"] += 1
    assert not study.gate("solo", rows, True)["passed"]


def test_engagement_and_pooled_gates():
    rows = [
        {
            "cell": "random6",
            "solved": i < 20,
            "decisions": 336,
            "invalid": 0,
            "forwarders": 2,
            "timely": 1,
            "actionable": int(i < 64),
        }
        for i in range(128)
    ]
    assert study.gate("pilot", rows, True)["passed"]
    rows[19]["solved"] = False
    assert study.gate("engineering", rows, True)["passed"]
    assert not study.gate("pilot", rows, True)["passed"]
    rows[1]["forwarders"] = 1
    assert not study.gate("engineering", rows, True)["passed"]


def test_qualification_lineage_sizes_and_clock_are_fixed(tmp_path, monkeypatch):
    # Intercept only at the expensive boundary of each phase. No controller
    # or puzzle is assigned the outcome of this administrative unit test.
    model = SimpleNamespace(identity={"slots": 2, "weights": "pinned"})
    monkeypatch.setattr(
        register,
        "_admit",
        lambda *args: {"stations": "verified", "benchmark": {"profiles": [{"grid": "width-board"}]}},
    )
    monkeypatch.setattr(
        register, "resume", lambda path, processes: json.loads((path / "design.json").read_bytes())
    )
    parent = register.prepare(tmp_path / "solo", phase="solo", model=model, controller="model")
    assert parent["size"] == 10 and parent["count"] == 10 and parent["rules"]["horizon"] == 36
    prior_blocks = [{"grid": "one", "block": "000000"}]
    evidence = {
        "gate": {"passed": True},
        "rows": [{"evidence": "retained"}],
        "plan": {"profiles": {"robust": {"eligible": True, "blocks": 9984}}},
    }
    monkeypatch.setattr(study, "collect", lambda *args, **kwargs: evidence)

    def prior(path, expected):
        assert expected == "independent"
        return {**parent, "blocks": prior_blocks}, "independent"

    monkeypatch.setattr(register, "load", prior)

    def stage(phase, **options):
        return register.prepare(
            tmp_path / phase,
            phase=phase,
            model=model,
            controller="model",
            previous=tmp_path / parent["phase"],
            previous_sha="independent",
            **options,
        )

    with pytest.raises(ValueError, match="requires engineering"):
        stage("pilot")
    evidence["gate"]["passed"] = False
    with pytest.raises(ValueError, match="failed solo"):
        stage("engineering")
    evidence["gate"]["passed"] = True
    parent = stage("engineering")
    assert parent["size"] == 45 and parent["count"] == 8 and parent["rules"]["horizon"] == 24
    parent = stage("pilot")
    assert parent["count"] == 32
    timing = stage("timing", clock="seconds", horizon=90)
    assert timing["root"] == parent["root"] and timing["paired"] == digest(prior_blocks)
    assert timing["rules"]["horizon"] == 90 and timing["draw_phase"] == "pilot"
    with pytest.raises(ValueError, match="registration"):
        stage("confirm", profile="robust")
    confirmed = stage("confirm", profile="robust", registration="test-only")
    assert confirmed["pilot"] == evidence["rows"] and confirmed["count"] == 9984
    assert confirmed["root"] != parent["root"] and confirmed["profile"] == "robust"
    assert "width-board" in confirmed["excluded"]
    assert (
        len(confirmed["excluded"])
        == len(json.loads(Path(register.__file__).with_name("historical.json").read_bytes())) + 4
    )


def test_width_and_station_logs_must_match_the_candidate(tmp_path, monkeypatch):
    from swarm.v3 import model_benchmark, model_stations

    model = SimpleNamespace(identity={"slots": 2})
    stations = {"passed": True, "identity": model.identity, "seed": 991}
    bench = {"passed": True, "profiles": [{"width": 1}, {"width": 2}], "identity": model.identity}
    monkeypatch.setattr(model_stations, "evaluate", lambda f: stations)
    monkeypatch.setattr(model_benchmark, "compare", lambda files: bench)
    record = tmp_path / "log"
    record.write_text("test")
    with pytest.raises(ValueError, match="held-out station"):
        register._admit(model, record, [record])
    stations["seed"] = 1000
    with pytest.raises(ValueError, match="widths"):
        register._admit(model, record, [record])
    bench["profiles"].append({"width": 4})
    assert register._admit(model, record, [record])["stations"] == stations
    bench["identity"] = {"slots": 4}
    with pytest.raises(ValueError, match="differs"):
        register._admit(model, record, [record])
    stations["passed"] = False
    with pytest.raises(ValueError, match="failed qualification"):
        register._admit(model, record, [record])


def test_disjoint_jobs_never_shrink_the_registered_denominator(tmp_path):
    path = tmp_path / "paired"
    sha = register.prepare(path, size=9, horizon=2, blocks=2, seed=64)
    for bounds in ((1, 1), (-1, 1), (1, 3), (True, 2)):
        with pytest.raises(ValueError, match="execution range"):
            study.collect(path, verify=False, batch=bounds)
    first = study.collect(path, verify=False, expected=sha, batch=(0, 1))
    assert "rows" not in first and first["gate"] is None and len(first["seals"]) == 1
    assert first == study.collect(path, verify=False, batch=(0, 1))
    assert not (path / "results.json").exists()
    early = study.collect(path, verify=True, expected=sha)
    assert len(early["rows"]) == len(early["missing"]) == 1
    assert early["missing"][0]["block"] == "000001"
    with pytest.raises(ValueError, match="execution range"):
        study.collect(path, verify=True, batch=(0, 1))
    second = study.collect(path, verify=False, expected=sha, batch=(1, 2))
    assert second["seals"][0]["block"] == "000001"
    assert not (path / "results.json").exists()
    full = study.collect(path, verify=True, expected=sha)
    assert not full["missing"]
    assert [r["seal"] for r in full["rows"]] == [part["seals"][0]["seal"] for part in (first, second)]
