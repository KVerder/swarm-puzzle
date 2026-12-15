"""Diagnostics must count the choices the model actually made."""

import pytest

from scripts import v31_diagnostics as diagnostic
from swarm.v3 import model_stations, register, study


def test_independent_packet_and_work_counts():
    trials = model_stations.schedule(119)
    replies = [{"work": t.work, "packet": t.packet} for t in trials]
    r = diagnostic.station_counts(trials, replies)
    assert r["counts"]["both_correct"] == 512
    assert r["counts"]["exact_send"] == 192
    assert r["counts"]["explicit_silence"] == 320
    assert r["counts"]["sent_despite_silence"] == 0
    for series in r["source_choice"].values():
        assert series["evidence_source_changed"] == 32
        assert series["order_source_changed"] == 0
        assert series["evidence_both_correct"] == 32
    for i, t in enumerate(trials):
        if t.packet["kind"] == "none":
            replies[i]["packet"] = None
        else:
            replies[i]["packet"] = {"kind": "none"}
    counts = diagnostic.station_counts(trials, replies)["counts"]
    assert counts["invalid"] == 320
    assert counts["explicit_silence"] == counts["exact_send"] == 0
    assert counts["work_correct"] == 512
    with pytest.raises(ValueError):
        diagnostic.station_counts(trials, replies[:-1])


@pytest.mark.parametrize("clock", ["rounds", "seconds"])
def test_diagnostic_reads_and_reconciles_sealed_evidence(tmp_path, clock):
    root = tmp_path / "dev"
    sha = register.prepare(root, seed="918", size=9, clock=clock, horizon=8)
    report = study.collect(root, verify=False, expected=sha)
    audit = diagnostic.games(root, sha)
    original = report["rows"][0]
    assert audit["counts"]["decisions"] == original["decisions"]
    assert sum(audit["slots"]["packet"].values()) == original["decisions"]
    assert audit["counts"]["invalid_decisions"] == original["invalid"] == 0
    assert sum(sum(s.values()) for s in audit["snaps"].values()) + audit["counts"][
        "unfinished_snap"
    ] == audit["slots"]["work"]["snap"]
    assert sum(s["conflict"] for s in audit["snaps"].values()) <= original["conflicts"]
    assert audit["counts"]["later_snapped_as_source"] <= audit["counts"]["source_pieces_failed"]
    assert study.collect(root, verify=True, expected=sha) == report
    with pytest.raises(ValueError, match="commitment"):
        diagnostic.games(root, "bad")


def test_published_scale_controls_reproduce():
    import json
    from pathlib import Path

    from scripts.v31_scale_controls import block

    stored = Path(__file__).parents[1] / "results/v3.1/measurement-development/controls.json"
    expected = json.loads(stored.read_bytes())[0]
    assert block(expected["seed"]) == expected
