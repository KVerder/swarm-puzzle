from copy import deepcopy

import pytest

from scripts import v31_qualification as audit
from swarm.v3.keys import digest


@pytest.mark.parametrize("field", ["gate", "records", "identity", "grids", "parent"])
def test_predecessor_authentication(field):
    prior = dict(register="trusted", model={"weights": 7}, grids={"one", "two"})
    result = dict(gate={"passed": True}, rows=[{"cell": "test", "placed": 17}])
    current = dict(
        parent="trusted", model=deepcopy(prior["model"]), excluded=["one", "two"],
        qualification=dict(previous="trusted", gate=deepcopy(result["gate"]), records=digest(result["rows"])),
    )
    audit._check_parent(current, prior, result)
    if field == "gate":
        result["gate"]["passed"] = False
    if field == "records":
        result["rows"][0]["placed"] = 18
    if field == "identity":
        current["model"]["weights"] += 1
    if field == "grids":
        current["excluded"].pop()
    if field == "parent":
        current["parent"] = "other"
    with pytest.raises(ValueError):
        audit._check_parent(current, prior, result)


def test_archive_must_be_separate(tmp_path):
    with pytest.raises(ValueError, match="independent archive"):
        audit.check(tmp_path, tmp_path / "archives")
