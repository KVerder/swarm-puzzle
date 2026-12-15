"""Diagnostics must count the choices the model actually made."""

from collections import Counter
from types import SimpleNamespace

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


def test_retrospective_snap_opportunities_and_conflict():
    view = dict(
        actor=0, step=1, public=[[0, 1, 40, 40, 50, 50]],
        held=[[1, 2, 40, 40, 50, 50], [2, 3, 40, 40, 50, 50]],
        groups=[[2], [3]], reserved=[], failed=[], inspected=[],
        requests=[], cards=[], can_send=False,
    )
    mate = [1, 0, 3, 2]
    work = dict(kind="snap", target=0, source=1)
    choice = dict(actor=0, work=work, packet=dict(kind="none"), errors=[])
    result = dict(actor=0, step=1, slot="work", status="conflict")
    frames = [dict(step=1, decisions=[choice], completed=[result])]
    journal = SimpleNamespace(views=lambda _: {0: view}, frames=lambda: frames)
    audit = diagnostic.game_counts(journal, mate=mate)
    assert audit["counts"]["true_snap_proposed"] == 1
    assert audit["counts"]["true_snap_lost_to_conflict"] == 1
    assert audit["counts"]["source_pieces_failed"] == 0
    result["status"] = "failed"
    with pytest.raises(ValueError, match="inexact fit"):
        diagnostic.game_counts(journal, mate=mate)
    work["source"] = 2
    audit = diagnostic.game_counts(journal, mate=mate)
    assert audit["counts"]["wrong_with_alternative"] == 1
    assert audit["counts"]["true_snap_available"] == 1
    view["held"].pop(0)
    assert diagnostic.game_counts(journal, mate=mate)["counts"]["wrong_without_alternative"] == 1
    result["status"] = "ok"
    with pytest.raises(ValueError, match="inexact fit"):
        diagnostic.game_counts(journal, mate=mate)


def test_reject_omitted_true_pair_but_never_count_reserved_target_as_available():
    view = dict(held=[[1]], public=[[0]], reserved=[0])
    mate, counts = [1, 0], Counter()
    with pytest.raises(ValueError, match="omitted"):
        diagnostic._geometry(view, set(), dict(kind="idle"), mate, counts)
    diagnostic._geometry(view, {(0, 1)}, dict(kind="idle"), mate, counts)
    assert counts["holding_decisions"] == 1 and counts["true_snap_available"] == 0


def test_delivery_opportunities_exclude_other_cards_and_deduplicate_requests():
    counts, seen, feasible = Counter(), set(), set()
    view = dict(
        can_send=True, neighbours=[1], actor=0, groups=[[2, 4]], attached=[8],
        requests=[dict(to=0, piece=p, request=str(p)) for p in (None, 4, 7)],
        cards=[
            dict(card=4, piece=4, owner=2, opened=False),
            dict(card=8, piece=8, owner=1, opened=False),
            dict(card=7, piece=7, owner=1, opened=True),
        ],
    )
    for card in (8, 7, 4):
        diagnostic._traffic(view, dict(kind="forward", card=card, to=1), counts, seen, feasible)
    assert counts["indirect_opportunities"] == 3 and counts["indirect_pending_forwards"] == 1
    assert counts["direct_opportunities"] == 0
    assert len(seen) == 3 and feasible == {"None", "4"}
    view["neighbours"].append(2)
    diagnostic._traffic(view, dict(kind="forward", card=4, to=2), counts, seen, feasible)
    assert counts["direct_opportunities"] == counts["direct_to_addressee"] == 1
