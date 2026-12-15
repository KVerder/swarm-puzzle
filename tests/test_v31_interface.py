"""Check data isolation, frozen queries, evidence swaps and the capacity register."""
import json

import numpy as np

from feasibility.interface import FACES, grade, hands, schedule, shortlist
from feasibility.study import ROOT


def test_real_reading_stations_are_unambiguous():
    for d in hands():
        target, (answer, *decoys) = shortlist(d)
        assert np.all(answer / 1.08 - .5 <= target / .92 + .5)
        assert np.all(target / 1.08 - .5 <= answer / .92 + .5)
        assert all(((wrong >= 2 * target) | (2 * wrong <= target)).any() for wrong in decoys)


def test_query_is_blind_and_has_factorial_variants():
    seen = set()
    for request, options, key in schedule():
        seen.add((key["seed"], key["swap"], key["reverse"]))
        query = request["messages"][-1]["content"]
        assert str(key["seed"]) not in query
        assert {json.loads(o)["work"] for o in options} == {*FACES, "idle", "standby"}
        assert len(set(options)) == 15
        assert key["work"] == FACES[-1 if key["swap"] else 0]
        assert (query.index("M7") > query.index("L2")) == key["reverse"]
    assert len(seen) == 16


def test_archived_followup_is_complete():
    stats = grade(ROOT / "interface")
    assert stats["calls"] == 16
    assert stats["open_full"]["n"] == stats["open_handles"]["n"] == 56
    assert stats["stress_full"]["n"] == stats["stress_handles"]["n"] == 4
