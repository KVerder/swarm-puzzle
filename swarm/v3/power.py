"""Synthetic operating characteristics of the three prespecified plans.

Run `python -m swarm.v3.power`. No vase, model or experimental outcome is used.
See docs/design-v3.1/power.md for the finite-sample power argument.
"""

import json
import math
from itertools import product

import numpy as np

from feasibility import precision

from .analysis import FIXED

PATTERNS = np.asarray(list(product((0, 1), repeat=4)))
DOUBLED = PATTERNS @ precision.WEIGHTS.T
SUPPORT_COUNTS = (DOUBLED[..., None] == 2 * precision.SUPPORT).astype(int)


def guarantees():
    """Conservative lower bounds at a 5-point normalized effect, after pilot."""
    delta = 0.05
    eta = 0.6
    out = {}
    for profile, (n, stake) in FIXED.items():
        curvature = (1 - stake) ** (-eta) - 1 - eta * stake

        def miss(q, n=n, stake=stake, curvature=curvature):
            # Small cushion above log(120) for outward endpoint rounding.
            return math.exp(
                eta * (precision.LOG_LIMIT + 1e-7) + n * math.log1p(-eta * stake * delta + curvature * q)
            )

        if profile == "fine":
            if 2 * curvature >= eta * stake:
                raise ArithmeticError("second-moment bound is not monotone on [0,1]")
            failure = miss(0.25 + delta**2)
            joint = 3 * failure
        else:
            failure = miss(1)
            # For binary four-cell outcomes, sum_j E[X_j²] <= 1.
            joint = failure + 2 * miss(0)
        out[profile] = {
            "blocks": n,
            "stake": stake,
            "max_normalized_variance": 0.25 if profile == "fine" else 1.0,
            "power_lower_each": 1 - failure,
            "power_lower_all": max(0.0, 1 - joint),
        }
    return out


def scenarios():
    def independent(marginals):
        p = np.asarray(marginals)
        return np.prod(np.where(PATTERNS, p, 1 - p), axis=1)

    def opposition(mass, effect):
        # Patterns 0011 and 1100. All remaining blocks are unanimous.
        return (
            (DOUBLED[:, 0] == 2) * ((mass + effect) / 2)
            + (DOUBLED[:, 0] == -2) * ((mass - effect) / 2)
            + (1 - mass) * tied
        )

    tied = (DOUBLED == 0).all(axis=1) / 2
    return {
        "tied": tied,
        "independent_null": independent(0.5),
        "opposition_null": opposition(1, 0),
        "independent_T05": independent([0.475, 0.475, 0.525, 0.525]),
        "independent_D05": independent([0.475, 0.525, 0.475, 0.525]),
        "independent_I10": independent([0.525, 0.475, 0.475, 0.525]),
        "independent_all": independent([0.475, 0.475, 0.475, 0.575]),
        "shared_all": 0.5 * tied + 0.5 * independent([0.45, 0.45, 0.45, 0.65]),
        "mixed_T05": opposition(0.4, 0.05),
        "opposition_T05": opposition(1, 0.05),
    }


def _operating_counts(hist, stake, mu):
    """Evaluate both products at zero and truth without full interval inversion."""

    def crosses(m, sign):
        return np.sum(hist * np.log1p(sign * stake * (precision.SUPPORT - m)), axis=-1) > (
            precision.LOG_LIMIT + 1e-11
        )

    above, below = crosses(0, 1), crosses(0, -1)
    mean = mu[None, :, None]
    true_null = np.isclose(mu, 0)
    wrong = crosses(mean, 1) | crosses(mean, -1)
    correct = np.where(mu > 0, above, below) & ~true_null
    return {
        "missed_coverage": int(wrong.any(axis=1).sum()),
        "false_positive_family": int(((above | below) & true_null).any(axis=1).sum()),
        "detected": correct.sum(axis=0).tolist(),
        "detected_all": int((correct | true_null).all(axis=1).sum()) if not true_null.all() else None,
    }


def simulate(seed=31415926, trials=20_000):
    """Draw full four-outcome vectors, with pilot independent of confirmation."""
    rng = np.random.default_rng(seed)
    table = [precision.Plan(i) for i in range(precision.PILOT * 4 + 1)]
    n_by_q = np.array([row.blocks for row in table])
    stakes = np.array([row.stake for row in table])
    result = {"seed": seed, "trials_each": trials, "guarantees": guarantees(), "scenarios": {}}
    for name, p in scenarios().items():
        mu = p @ DOUBLED / 2
        var = p @ (DOUBLED**2) / 4 - mu**2
        pilot = rng.multinomial(precision.PILOT, p, size=trials)
        solve_rate = (pilot @ PATTERNS).sum(axis=1) / (4 * precision.PILOT)
        passed = (0.15 <= solve_rate) & (solve_rate <= 0.85)
        q = (pilot @ (DOUBLED**2)).max(axis=1)
        design = {
            "coarse": (n_by_q[q], stakes[q], passed & (n_by_q[q] <= precision.CAP)),
            **{
                profile: (np.full(trials, n), np.full(trials, stake), passed)
                for profile, (n, stake) in FIXED.items()
            },
        }
        record = {
            "cell_probabilities": (p @ PATTERNS).round(8).tolist(),
            "effects": (mu * precision.SCALES).round(8).tolist(),
            "normalized_variance": var.round(8).tolist(),
        }
        for profile, (blocks, stake, ok) in design.items():
            record[profile] = {"eligible": int(ok.sum())}
            if ok.any():
                outcomes = rng.multinomial(blocks[ok], p)
                hist = np.einsum("ij,jkl->ikl", outcomes, SUPPORT_COUNTS)
                record[profile].update(_operating_counts(hist, stake[ok, None, None], mu))
        result["scenarios"][name] = record
    return result


if __name__ == "__main__":
    print(json.dumps(simulate(), indent=2, allow_nan=False))
