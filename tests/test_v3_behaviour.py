"""The retrospective observer may grade a decision but must never feed it back."""

from collections import Counter
from copy import deepcopy

import pytest

from scripts import v31_behaviour as audit
from swarm.v3 import register, study
from swarm.v3.engine import bounds


def test_local_singleton_need_not_be_a_sibling():
    v = dict(actor=0, step=1, failed=[], inspected=[], public=[[0, 0, 93, 93, 95, 95]],
             held=[[1, 1, 99, 99, 95, 95]])
    work = dict(kind="snap", target=0, source=1)
    counts = Counter()
    audit._opportunity(v, [2, 3, 0, 1], work, counts)
    audit._opportunity(v, [1, 0], work, counts)
    assert counts == {"isolated_wrong_neither": 1, "sibling": 1}
    # An inconsistent answer key may not turn an omitted sibling into evidence.
    v["held"].append([2, 2, 999, 999, 999, 999])
    with pytest.raises(ValueError, match="missed a local sibling"):
        audit._opportunity(v, [2, 3, 0, 1], work, counts)


def test_card_widening_preserves_actor_evidence():
    v = dict(actor=0, step=1, failed=[], inspected=[], public=[[0, 0, 120, 120, 95, 95]],
             held=[[1, 1, 100, 100, 95, 95], [2, 2, *bounds(95), *bounds(95)]])
    counts, original = Counter(), deepcopy(v)
    audit._local(v, set(), counts)
    assert not counts
    audit._local(v, {1}, counts)
    assert counts["fewer_pairs"] == counts["coarse_pairs_for_read_faces"] == 1
    assert counts["fine_pairs_for_read_faces"] == 0
    assert v == original
    with pytest.raises(ValueError, match="fine reading"):
        audit._local(v, {2}, counts)


def test_pooled_audit_requires_complete_sealed_rounds(tmp_path):
    path = tmp_path / "game"
    root = register.prepare(path, size=9, seed=64, horizon=9, controller="inspect")
    with pytest.raises(ValueError, match="incomplete evidence"):
        audit.audit(path, root)
    row = study.collect(path, verify=False, expected=root)["rows"][0]
    data = audit.audit(path, root)
    assert data["games"] == 1 and data["register"] == root
    assert data["inspection"]["high"] + data["inspection"]["excluded"] == row["inspections"] > 0
    assert data["inspection"]["tested_after_high"] <= data["inspection"]["high"]
    assert data["proposals"]["actual"] == row["placed"]
    assert "cell" not in str(data)
    with pytest.raises(ValueError, match="commitment"):
        audit.audit(path, "wrong")
