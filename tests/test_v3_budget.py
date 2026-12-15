import math

import pytest

from swarm.v3.budget import forecast


def sample():
    return {
        "phase": "pilot",
        "missing": [],
        "register": "example",
        "gate": {"passed": True},
        "plan": {
            "profiles": {
                "robust": {"blocks": 9984, "eligible": True},
                "coarse": {"blocks": 544, "eligible": False},
            }
        },
        "rows": [{"decisions": 168, "input_tokens": 12345, "output_tokens": 1500}] * 128,
    }


def test_confirmation_budget_uses_paired_block_count_and_measured_occupancy():
    costs = forecast(sample(), 128 * 168, 2**30)
    plans = costs["confirmation_only"]
    assert not plans["coarse"]["passes_pilot_gates"]
    robust = plans["robust"]
    assert robust["passes_pilot_gates"]
    assert costs["decisions_per_second"] == 1
    assert robust["new_games"] == 39936
    assert robust["estimated_journal_gib"] == 312
    assert robust["projected_usage"]["input_tokens"] == 39936 * 12345
    assert robust["maximum_decisions"] == 39936 * 336
    assert robust["days_at_full_occupancy_and_observed_rate"] == 2 * robust["days_at_observed_load"]
    p = robust["max_loss_probability_for_95pct_complete_at_full_occupancy"]
    assert math.exp(robust["maximum_decisions"] * math.log1p(-p)) == pytest.approx(0.95)
    pilot = sample()
    pilot["gate"]["passed"] = False
    assert not forecast(pilot, 2, 100)["confirmation_only"]["robust"]["passes_pilot_gates"]


@pytest.mark.parametrize("elapsed", [False, None, math.nan, math.inf, 0, -1])
def test_never_invents_speed_or_imputes_missing_games(elapsed):
    with pytest.raises(ValueError):
        forecast(sample(), elapsed, 1)
    incomplete = sample()
    incomplete["rows"].pop()
    with pytest.raises(ValueError):
        forecast(incomplete, 24, 1)
