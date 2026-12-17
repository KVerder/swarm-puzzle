from collections import Counter, defaultdict
from pathlib import Path

import pytest

from scripts.v31_record_probe import cases, coarsen
from swarm.v3.engine import bounds
from swarm.v3.model import schema


def test_identical_action_space_and_seed_after_coarsening():
    root = Path(__file__).resolve().parents[1]
    groups = defaultdict(dict)
    for key, v, seed, pieces in cases(root / "results/v3.1/gemma12b-qualification/record-views.jsonl"):
        address = tuple(key[:3])
        groups[address][key[3]] = (v, seed, pieces)
    assert len(groups) == 43
    counts = Counter()
    for entry in groups.values():
        assert entry["repeat"] == entry["fine"]
        (v, seed, pieces), (wide, other, ids) = entry["fine"], entry["coarse"]
        assert seed == other and pieces == ids
        assert not set(v) & {"mate", "dimensions", "files", "puzzle", "root", "seed"}
        assert {**wide, "held": v["held"]} == v
        assert schema(v, seed) == schema(wide, seed)
        assert v["held"] != wide["held"]
        for r, w in zip(v["held"], wide["held"], strict=True):
            i, p, x, y, u, t = r
            if p not in pieces:
                assert r == w
            else:
                assert x == y and u == t and w == [i, p, *bounds(x), *bounds(u)]
        counts["pieces"] += len(pieces)
    assert counts["pieces"] == 53


def test_already_coarse_or_missing_payload_is_invalid():
    view = {"held": [[2, 3, 100, 110, 130, 132]]}
    with pytest.raises(ValueError, match="fine reading"):
        coarsen(view, [3])
    with pytest.raises(ValueError, match="no measurement change"):
        coarsen(view, [5])
