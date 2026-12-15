"""Check each frozen contact table independently of downstream games."""

from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path

import networkx as nx
import pytest

from feasibility import fixtures


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results/v3.1/fixtures"


def test_fracture_streams_have_no_gaps_or_overlap():
    manifest = json.loads((TABLES / "manifest.json").read_text())
    assert sha256(fixtures.ASSET.read_bytes()).hexdigest() == manifest["asset_sha256"]
    digests = set()
    for name, start in (("dev", 31000), ("validation", 41000)):
        data = (TABLES / f"{name}.jsonl").read_bytes()
        entry = manifest[name]
        assert sha256(data).hexdigest() == entry["sha256"]
        accepted = [json.loads(row)["seed"] for row in data.splitlines()]
        assert accepted == sorted(map(int, entry["accepted_sites_sha256"]))
        assert len(accepted) == 48
        rejected = list(map(int, entry["rejected"]))
        assert sorted(accepted + rejected) == list(range(start, accepted[-1] + 1))
        assert accepted[-1] < start + 256
        if name == "dev":
            assert accepted[-1] == 31079
            assert list(entry["rejected"].values()).count("near surface") == 2
            assert list(entry["rejected"].values()).count("disconnected") == 30
        digests.update(entry["accepted_sites_sha256"].values())
    assert len(digests) == 96


@pytest.mark.parametrize("name", ["dev", "validation"])
def test_every_fracture_has_connected_reciprocal_contacts(name):
    for line in (TABLES / f"{name}.jsonl").read_text().splitlines():
        table = json.loads(line)
        assert set(table) == {"seed", "n", "anchors", "faces"}
        assert table["n"] == 45
        assert len(table["anchors"]) == len(set(table["anchors"])) == 3
        assert set(table["anchors"]) <= set(range(45))
        faces = {(a, b): (area, perimeter) for a, b, area, perimeter in table["faces"]}
        assert len(faces) == len(table["faces"]) <= 360
        graph = nx.Graph()
        graph.add_edges_from(faces)
        assert set(graph) == set(range(45))
        assert nx.is_connected(graph)
        for (a, b), dims in faces.items():
            assert a != b
            assert all(isfinite(x) and x > 0 for x in dims)
            assert all(
                isclose(x, y, abs_tol=1e-5, rel_tol=1e-5)
                for x, y in zip(dims, faces[b, a], strict=True)
            )


def test_regenerate_one_real_fracture():
    expected = json.loads((TABLES / "dev.jsonl").read_text().splitlines()[0])
    actual, digest = fixtures.generate(31000)
    manifest = json.loads((TABLES / "manifest.json").read_text())
    assert digest == manifest["dev"]["accepted_sites_sha256"]["31000"]
    assert actual["anchors"] == expected["anchors"]
    assert len(actual["faces"]) == len(expected["faces"])
    for face, target in zip(actual["faces"], expected["faces"], strict=True):
        assert face[:2] == target[:2]
        assert face[2:] == pytest.approx(target[2:], rel=1e-5, abs=1e-5)
