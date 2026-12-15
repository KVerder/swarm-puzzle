"""Mutation tests for the independent V3.1 diagnostic ledger."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from feasibility.audit import audit, same_schedule
from feasibility.game import ARMS, draw, play
from feasibility.networks import graph


@pytest.fixture(scope="module", params=[0.5, 0.15])
def block(request):
    path = Path(__file__).resolve().parents[1] / "results/v3.1/fixtures/dev.jsonl"
    with path.open() as source:
        d = draw(json.loads(next(source)), step=request.param)
    g = graph(14, 4, "modular", d.seed)
    games = {}
    for arm in ARMS:
        trace = []
        result = play(d, g, arm, trace)
        games[arm] = trace, result
    return d, g, games


@pytest.mark.parametrize("arm", ARMS)
def test_independent_replay(block, arm):
    d, g, games = block
    audit(d, g, arm, *games[arm])


def test_target_priority_precedes_fit(block):
    d, g, games = block
    trace, result = deepcopy(games["fine"])
    # A correct snap that loses the target is still a loser.
    frame, piece = next(
        (r, d.shard[x]) for r in trace for a, x, y in r["snaps"]
        if a in r["conflicts"] and d.mate[x] == y
    )
    frame["winners"].append(piece)
    with pytest.raises(ValueError, match="wrong winners"):
        audit(d, g, "fine", trace, result)


def test_no_effect_until_next_round_or_after_masking(block):
    d, g, games = block
    intact, intact_result = deepcopy(games["records"])
    masked, masked_result = deepcopy(games["masked"])
    same_schedule(intact, masked)
    i = next(i for i, (a, b) in enumerate(zip(intact, masked)) if a["snaps"] != b["snaps"])
    assert i >= 1
    masked[i]["snaps"] = intact[i]["snaps"]
    with pytest.raises(ValueError, match="wrong snaps"):
        audit(d, g, "masked", masked, masked_result)
    intact[0]["snaps"] = games["fine"][0][0]["snaps"]
    with pytest.raises(ValueError, match="wrong snaps"):
        audit(d, g, "records", intact, intact_result)


def test_dropped_packet_breaks_both_checks(block):
    d, g, games = block
    masked, result = deepcopy(games["masked"])
    masked[0]["packets"].pop()
    with pytest.raises(ValueError, match="wrong packets"):
        audit(d, g, "masked", masked, result)
    with pytest.raises(ValueError, match="wrong packets"):
        same_schedule(games["records"][0], masked)


def test_only_one_material_action_per_player(block):
    d, g, games = block
    trace, result = deepcopy(games["tools"])
    trace[0]["gifts"].append(trace[0]["gifts"][0])
    with pytest.raises(ValueError, match="wrong gifts"):
        audit(d, g, "tools", trace, result)


def test_replay_rejects_truncation_and_bad_intermediate_counters(block):
    d, g, games = block
    trace, result = deepcopy(games["first"])
    with pytest.raises(ValueError, match="early stop"):
        audit(d, g, "first", trace[:-1], result)
    result["events"][0]["claims"] += 1
    with pytest.raises(ValueError, match="wrong events"):
        audit(d, g, "first", trace, result)


def test_draw_integrity_is_checked_even_for_first_choice_policy(block):
    d, g, games = block
    bad = replace(d, coarse=d.coarse.copy())
    bad.coarse[0, 0] += 1
    with pytest.raises(ValueError, match="wrong coarse quantization"):
        audit(bad, g, "first", *games["first"])


def test_direct_delivery_keeps_relay_traffic_but_hides_indirect_evidence(block):
    d, g, games = block
    direct, result = games["direct"]
    same_schedule(direct, games["expert"][0])
    same_schedule(direct, games["blank"][0])
    indirect = {
        p for r in direct for _, p, b in r["packets"]
        if b == d.owner[p] and d.files[p] not in g[b]
    }
    assert indirect
    assert 0 < result["useful"] <= result["delivered"] - len(indirect)
    wrong_summary = {**result, "useful": result["delivered"]}
    with pytest.raises(ValueError, match="wrong useful"):
        audit(d, g, "direct", direct, wrong_summary)
