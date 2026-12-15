"""Audit every published diagnostic register and its stored projections offline."""
import csv
from hashlib import sha256
import json

import pytest

from feasibility.study import ARMS_BY_VERSION, ROOT, VERSIONS, describe_cells, gates, summarize


def load_rows(path):
    with path.open() as stream:
        for row in csv.DictReader(stream):
            yield {k: (v if k in {"version", "cell", "arm", "trace_sha256", "trajectory"}
                       or v == "" else int(v)) for k, v in row.items()}


@pytest.mark.parametrize("phase", VERSIONS)
def test_archive_recomputes(phase):
    folder = ROOT / phase
    rows = list(load_rows(folder / "games.csv"))
    report = json.loads((folder / "summary.json").read_text())
    seeds = {json.loads(line)["seed"] for line in
             (ROOT / f"fixtures/{phase}.jsonl").read_text().splitlines()}
    assert {r["version"] for r in rows} == set(VERSIONS[phase])
    for version in VERSIONS[phase]:
        games = [r for r in rows if r["version"] == version]
        assert {r["seed"] for r in games} == seeds
        assert summarize(games, ARMS_BY_VERSION[version]) == report[version]
        for r in games:
            trajectory = list(map(int, r["trajectory"].split()))
            assert len(trajectory) == 36
            assert all(a <= b <= a + 14 for a, b in zip([0] + trajectory, trajectory))
            assert r["finish"] == (trajectory.index(42) + 1 if 42 in trajectory else "")
            assert r["restricted"] == min(24, r["finish"] or 24)
            assert r["placed"] == trajectory[23] and max(trajectory) <= 42
            for label, h in (("solved", 24), ("solved18", 18), ("solved36", 36)):
                assert r[label] == (trajectory[h-1] == 42)
            assert r["available"] <= r["delivered"] <= 42
            assert r["arrived4"] <= r["arrived12"] <= r["delivered"]
            assert len(bytes.fromhex(r["trace_sha256"])) == 32
    if phase == "challenge":
        assert report["checks"] == {v: gates(report[v]) for v in VERSIONS[phase]}
    else:
        assert report["checks"] == gates(report["revised"])
    if phase == "validation":
        assert report["descriptive"] == describe_cells(rows)


def test_challenge_has_a_fresh_unbroken_admission_stream():
    register = ROOT / "fixtures"
    prior = json.loads((register / "manifest.json").read_text())
    fresh = json.loads((register / "challenge.json").read_text())
    assert prior["asset_sha256"] == fresh["asset_sha256"]
    old = {v for phase in ("dev", "validation")
           for v in prior[phase]["accepted_sites_sha256"].values()}
    data = (register / "challenge.jsonl").read_bytes()
    meta = fresh["challenge"]
    assert sha256(data).hexdigest() == meta["sha256"]
    new = set(meta["accepted_sites_sha256"].values())
    assert len(new) == 48 and not old.intersection(new)
    seeds = [json.loads(line)["seed"] for line in data.splitlines()]
    assert seeds == sorted(map(int, meta["accepted_sites_sha256"]))
    assert sorted(seeds + list(map(int, meta["rejected"]))) == list(range(51000, seeds[-1] + 1))
    assert seeds[-1] < 51256


def test_descriptive_graph_contrasts_reject_pseudoreplication():
    from feasibility.diagnostics import data, effects
    rows = [r for r in data() if r["arm"] == "expert"]
    summary = effects(rows)
    assert summary["topology"]["n"] == 48
    assert summary["topology"]["mean"] == (35 + 39 - 33 - 35) / 96
    assert summary["density"]["mean"] == (35 + 39 - 33 - 35) / 96
    assert summary["interaction"]["mean"] == ((39 - 35) - (35 - 33)) / 48
    with pytest.raises(ValueError):
        effects(rows + rows[:1])
    # Unequal topology and degree effects expose accidental column swaps.
    challenge = effects(data("challenge", "half"))
    assert challenge["topology"]["mean"] == (21 + 36 - 25 - 23) / 96
    assert challenge["density"]["mean"] == (23 + 36 - 25 - 21) / 96
    assert challenge["interaction"]["mean"] == ((36 - 21) - (23 - 25)) / 48
