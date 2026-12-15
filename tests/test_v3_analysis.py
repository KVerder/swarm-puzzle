"""The four registered graphs are repeated measures within a fracture."""

import json
import math
from itertools import product
from random import Random

import numpy as np
import pytest

from feasibility import precision
from swarm.v3.analysis import CELLS, FIXED, plan, report
from swarm.v3.power import DOUBLED, guarantees, scenarios, simulate


def blocks(n):
    return [f"{i:06d}" for i in range(n)]


def games(values):
    return [
        {
            "block": f"{i:06d}",
            "cell": cell,
            "solved": bool(x),
            "restricted": 19 if x else 24,
            "placed": 42 if x else 26,
            "total": 42,
            "decisions": 220,
            "packets": 33,
            "gifts": 1,
            "delivered": 5,
            "invalid": 0,
            "conflicts": 7,
        }
        for i, row in enumerate(values)
        for cell, x in zip(CELLS, row, strict=True)
    ]


def pilot():
    # Mean 1/2. Each paired contrast is identically 0.
    return games([[1] * 4, [0] * 4] * 16)


def test_descriptive_contrasts_signs_and_independent_units():
    rows = games([[1, 0, 1, 1], [1, 0, 0, 1]])
    result = report(rows, blocks(2))
    assert result["status"] == "descriptive" and result["blocks"] == 2
    assert all("lower" not in value for value in result["effects"].values())
    for name, effect, se in zip(precision.NAMES, [0.25, -0.25, 1.5], [0.25, 0.25, 0.5], strict=True):
        contrast = result["effects"][name]
        assert contrast["estimate"] == effect
        assert contrast["paired_se"] == pytest.approx(se)
        assert result["bounds"][name] == [effect, effect]
    assert result["simple_differences"] == {
        "random_minus_modular_4": -0.5,
        "random_minus_modular_6": 1,
        "six_minus_four_modular": -1,
        "six_minus_four_random": 0.5,
    }
    assert result["cells"]["random4"]["observed_means"]["restricted"] == 21.5
    assert result["cells"]["modular4"]["solve_rate"] == 1
    Random(13).shuffle(rows)
    assert report(rows, blocks(2)) == result
    assert report(rows, blocks(2)[::-1]) == result
    json.dumps(result, allow_nan=False)


def test_descriptive_curves_and_paired_secondary_outcomes_keep_quiescent_games():
    rows = games([[1, 1, 0, 0], [1, 1, 1, 1]])
    for row in rows:
        row.update(
            stop="solved" if row["solved"] else "quiescent",
            inspections=3,
            interrupted=0,
            elapsed=19 if row["solved"] else 3,
        )
    summary = report(rows, blocks(2))
    r4 = summary["cells"]["random4"]
    assert r4["stops"] == {"quiescent": 1, "solved": 1}
    assert r4["observed_means"]["restricted"] == 21.5
    assert r4["observed_means"]["elapsed"] == 11
    assert r4["observed_cumulative_solves"] == [[19, 1]]
    assert summary["cells"]["modular4"]["observed_cumulative_solves"] == [[19, 2]]
    metrics = summary["descriptive_secondary"]
    assert metrics["restricted"]["topology"] == {"estimate": 2.5, "paired_se": 2.5}
    assert metrics["progress"]["topology"]["estimate"] == pytest.approx(-8 / 42)
    assert metrics["inspections"]["interaction"]["estimate"] == 0
    assert "descriptive_secondary" not in report(rows[1:], blocks(2))


@pytest.mark.parametrize(
    "bad",
    [
        {"cell": "unknown"},
        {"block": "oops"},
        {"placed": 41},
        {"solved": 1},
        {"solved": False},
        {"total": 0},
        {"invalid": -1},
        {"conflicts": 1.5},
        {"restricted": float("nan")},
        {"restricted": float("inf")},
        {"restricted": -1},
        {"elapsed": 3},
        {"elapsed": float("nan")},
        {"stop": "quiescent"},
        {"inspections": -1},
    ],
)
def test_malformed_observation_fails_closed(bad):
    rows = pilot()
    rows[0].update(bad)
    with pytest.raises(ValueError):
        report(rows, blocks(32))


def test_registration_and_independent_pilot_are_mandatory():
    for expected in ([], ["0", "0"], "00", [123]):
        with pytest.raises(ValueError):
            report([], expected)
    with pytest.raises(ValueError, match="duplicate"):
        report(pilot() + pilot()[:1], blocks(32))
    with pytest.raises(ValueError, match="32"):
        plan([], blocks(31))
    with pytest.raises(ValueError, match="unknown"):
        report([], blocks(1), profile="none")
    with pytest.raises(ValueError, match="independent"):
        report([], blocks(192), profile="coarse")
    with pytest.raises(ValueError, match="descriptive"):
        report(pilot(), blocks(32), pilot=pilot())
    for n in [191, 193]:
        with pytest.raises(ValueError, match="192"):
            report([], blocks(n), profile="coarse", pilot=pilot())
    with pytest.raises(ValueError, match="2688"):
        report([], blocks(192), profile="fine", pilot=pilot())


def test_eligibility_uses_unsigned_disagreement_and_pooled_completion():
    design = plan(pilot(), blocks(32))
    assert design["eligible"] and design["blocks"] == 192
    assert design["profiles"]["fine"]["games_including_pilot"] == 10880
    assert design["profiles"]["robust"]["games_including_pilot"] == 40064
    absent = plan(pilot()[1:], blocks(32))
    assert absent["blocks"] is None
    assert not any(v["eligible"] for v in absent["profiles"].values())
    for v in [0, 1]:
        extreme = plan(games([[v] * 4] * 32), blocks(32))
        assert not any(v["eligible"] for v in extreme["profiles"].values())
    positive = games([[0, 0, 1, 1]] * 32)
    negative = games([[1, 1, 0, 0]] * 32)
    opposed = plan(positive, blocks(32))
    assert opposed == plan(negative, blocks(32))
    assert opposed["blocks"] == 1120 and not opposed["eligible"]
    assert opposed["profiles"]["robust"]["eligible"]
    for p in [positive, pilot()[:-1]]:
        with pytest.raises(ValueError, match="pilot failed"):
            report([], blocks(192), profile="coarse", pilot=p)


def test_missing_cells_keep_proper_denominators_and_prevent_confirmation():
    data = report(games([[1, 0, 0, 1]])[:-1], blocks(1))
    assert data["status"] == "incomplete"
    assert data["missing"] == [{"block": "000000", "cell": "random6"}]
    assert data["cells"]["random6"]["solve_rate"] is None
    assert data["cells"]["random6"]["solve_bounds"] == [0, 1]
    assert data["effects"] == {}
    assert data["bounds"] == {"topology": [-0.5, 0], "density": [-0.5, 0], "interaction": [1, 2]}
    rows = games([[1, 0, 0, 1]] * 192)[4:]
    partly_lost = report(rows, blocks(192), profile="coarse", pilot=pilot())
    assert partly_lost["status"] == "incomplete" and not partly_lost["effects"]
    assert len(partly_lost["missing"]) == 4
    assert partly_lost["bounds"]["interaction"] == [2 - 4 / 192, 2]
    assert partly_lost["cells"]["modular4"]["solve_bounds"] == [191 / 192, 1]
    json.dumps(partly_lost, allow_nan=False)


def test_coarse_inference_matches_frozen_feasibility_code():
    old = precision.plan([[0] * 4] * 32)
    full = list(product((0, 1), repeat=4)) * (old.blocks // 16)
    expected = precision.analyze(full, old)
    result = report(games(full), blocks(old.blocks), profile="coarse", pilot=pilot())
    assert result["status"] == "confirmed"
    assert not result["precision_met"]
    for name, interval in expected.items():
        assert interval.items() <= result["effects"][name].items()


@pytest.mark.parametrize("profile", ["fine", "robust"])
def test_fixed_profile_exact_log_inversion_and_positive_direction(profile):
    n, stake = FIXED[profile]
    rows = games([[1, 0, 0, 1]] * (n // 2) + [[1, 1, 1, 1]] * (n // 2))
    result = report(rows, blocks(n), profile=profile, pilot=pilot())
    assert result["status"] == "confirmed" and result["precision_met"]
    obs = result["effects"]["interaction"]
    assert 0 < obs["lower"] < obs["estimate"] == 1 < obs["upper"]
    for side, sign in (("lower", 1), ("upper", -1)):
        m = obs[side] / 2
        log_product = n / 2 * (math.log1p(sign * stake * (1 - m)) + math.log1p(-sign * stake * m))
        assert log_product == pytest.approx(math.log(120), abs=1e-8)
    assert result["effects"]["topology"]["tied"] == n
    assert result["effects"]["topology"]["lower"] < 0 < result["effects"]["topology"]["upper"]
    json.dumps(result, allow_nan=False)


def test_synthetic_distributions_and_guarantees():
    for probs in scenarios().values():
        assert np.all(probs >= 0) and probs.sum() == pytest.approx(1)
    assert np.all((DOUBLED**2).sum(axis=1) <= 4)
    bounds = guarantees()
    assert bounds["fine"]["power_lower_each"] > 0.8
    assert bounds["robust"]["power_lower_all"] > 0.8
    for n, stake in FIXED.values():
        curvature = (1 - stake) ** (-0.6) - 1 - 0.6 * stake
        assert n > 0
        for x in (-1, -0.5, 0, 0.5, 1):
            assert (1 + stake * x) ** (-0.6) <= 1 - 0.6 * stake * x + curvature * x * x + 1e-14
    data = simulate(trials=100)
    assert data["scenarios"]["opposition_null"]["coarse"] == {"eligible": 0}
    assert data["scenarios"]["tied"]["robust"]["missed_coverage"] == 0
    assert data["scenarios"]["independent_all"]["effects"] == [0.05, 0.05, 0.1]
