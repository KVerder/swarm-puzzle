"""Tests for locked planning, interval inversion and partial identification."""

from itertools import product
import math

import numpy as np
import pytest

from feasibility.precision import analyze, missing_bounds, plan, simulate


def _contrasts(row):
    m4, m6, r4, r6 = row
    return ((r4 - m4 + r6 - m6) / 2, (m6 - m4 + r6 - r4) / 2, r6 - r4 - m6 + m4)


def test_design_cap_and_frozen_confirmation_length():
    flat = plan([[0] * 4] * 32)
    assert flat.blocks == 192
    assert flat.variance_budget == 2 / 32
    variable = plan([[0, 0, 1, 1]] * 8 + [[1] * 4] * 24)
    assert variable == plan([[1, 1, 0, 0]] * 8 + [[0] * 4] * 24)
    assert variable.variance_budget == 0.3125
    assert variable.blocks == 448
    assert variable.within_cap
    for length in (447, 449):
        with pytest.raises(ValueError):
            analyze([[0] * 4] * length, variable)
    opposed = plan([[0, 0, 1, 1]] * 32)
    assert opposed.blocks == 1120
    assert not opposed.within_cap
    with pytest.raises(ValueError):
        analyze([[0] * 4] * 1120, opposed)


@pytest.mark.parametrize("value", [None, np.nan, np.inf, -1, 0.1, 2, "0"])
def test_incomplete_or_invalid_rows_never_confirm(value):
    rows = [[1, value, 0, 1]]
    with pytest.raises(ValueError):
        plan(rows * 32)
    with pytest.raises(ValueError):
        analyze(rows * 192, plan([[1] * 4] * 32))
    if value is not None:
        with pytest.raises(ValueError):
            missing_bounds(rows, 1)


def test_ties_and_boundaries_give_positive_width():
    design = plan([[0] * 4] * 32)
    radius = (120 ** (1 / design.blocks) - 1) / design.stake
    for row in product([0, 1], repeat=4):
        summary = analyze([row] * design.blocks, design)
        assert list(summary) == ["topology", "density", "interaction"]
        for effect, scale, actual in zip(_contrasts(row), (1, 1, 2), summary.values()):
            assert actual["estimate"] == effect
            assert actual["lower"] == pytest.approx(max(-scale, effect - scale * radius), abs=1e-10)
            assert actual["upper"] == pytest.approx(min(scale, effect + scale * radius), abs=1e-10)


def test_direct_capital_and_precision_for_heterogeneous_rows():
    design = plan([[0, 0, 1, 1]] * 8 + [[1] * 4] * 24)
    rows = list(product([0, 1], repeat=4)) * (design.blocks // 16)
    summary = analyze(rows, design)
    samples = zip(*map(_contrasts, rows))
    for scores, scale, actual in zip(samples, (1, 1, 2), summary.values()):
        assert np.var(scores) / scale**2 < design.variance_budget
        for key, side in [("lower", 1), ("upper", -1)]:
            assert 0 < -side * actual[key] / scale <= 0.10
            wealth = math.prod(
                1 + side * design.stake * (x - actual[key]) / scale for x in scores
            )
            assert wealth == pytest.approx(120, rel=1e-9)


def test_missing_cells_match_all_completions():
    known = (1, 0, 0, 1)
    for row in product([0, 1, None], repeat=4):
        result = missing_bounds([known, row], 2)
        completions = product(*[(0, 1) if x is None else (x,) for x in row])
        for bounds, fixed, possible in zip(
            result.values(), _contrasts(known), zip(*map(_contrasts, completions))
        ):
            assert bounds == ((fixed + min(possible)) / 2, (fixed + max(possible)) / 2)
    with pytest.raises(ValueError):
        missing_bounds([known], planned_blocks=2)


def test_synthetic_extremes():
    scenarios = simulate(trials=50)["scenarios"]
    assert scenarios["tied"]["approved"] == 50
    assert scenarios["tied"]["excluded_zero"] == [0, 0, 0]
    assert scenarios["opposite_families"]["approved"] == 0
    assert scenarios["interaction_20"]["true_effects"] == [0, 0, 0.2]
