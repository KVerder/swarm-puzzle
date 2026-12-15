"""Physical development cohort auditing and resumption."""

import json
from itertools import combinations

import pytest

from swarm.v3 import certify
from swarm.v3.puzzle import Puzzle


def test_resume_replay_and_latent_readings(tmp_path, monkeypatch):
    # The exact asset sweep is covered separately in test_v3_puzzle.
    monkeypatch.setattr(certify, "certify_asset", lambda: None)
    monkeypatch.setattr(certify, "SIZES", (9,))
    first = certify.certify(tmp_path, count=1)
    assert first["physical_cohort_complete"] is False
    report = first["sizes"]["9"]
    assert report["boards"] == report["witness_by_24"] == 1
    assert sum(int(k) * v for k, v in report["attempts_histogram"].items()) == report["attempts"]
    assert certify.certify(tmp_path, count=1, replay=True) == first
    raw = tmp_path / "9-000.json"
    checkpoint = json.loads(raw.read_text())
    puzzle = Puzzle.from_dict(checkpoint["row"]["puzzle"])
    # Compare the fast path with enumerating actor-specific wrong readings.
    diagnostic = report["actor_pairs"]
    assert diagnostic["true_pairs"] == len(puzzle.mate) * puzzle.players // 2
    scores = [
        puzzle.inspect(a, x, y)
        for a in range(puzzle.players)
        for x, y in combinations(range(len(puzzle.mate)), 2)
        if y != puzzle.mate[x] and puzzle.shard[x] != puzzle.shard[y]
    ]
    assert diagnostic["wrong_pairs"] == len(scores)
    assert diagnostic["wrong_high"] == sum(score >= 800 for score in scores) > 0
    assert 800 <= diagnostic["true_min"] <= diagnostic["true_max"] <= 1000
    assert "schedule" not in json.dumps(first) and "sites" not in json.dumps(first)

    def fail(*args):
        raise AssertionError("resume must use the committed board and verified diagnostics")

    monkeypatch.setattr(certify, "_draw", fail)
    monkeypatch.setattr(certify, "witness", fail)
    assert certify.certify(tmp_path, count=1) == first
    checkpoint["row"]["index"] += 1
    raw.write_text(json.dumps(checkpoint))
    with pytest.raises(ValueError, match="damaged checkpoint"):
        certify.certify(tmp_path, count=1)


def test_missing_and_duplicate_cohorts_fail():
    with pytest.raises(ValueError, match="incomplete"):
        certify._aggregate([], 1)
    duplicates = [{"n": n, "index": 0, "identity": "same"} for n in certify.SIZES]
    with pytest.raises(ValueError, match="duplicate physical puzzle"):
        certify._aggregate(duplicates, 1)


def test_reject_invalid_counts_before_sampling(tmp_path):
    for count in (True, 0, 101):
        with pytest.raises(ValueError, match="board count"):
            certify.certify(tmp_path, count=count)
