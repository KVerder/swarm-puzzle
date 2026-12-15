"""V3.1 planning and inference for paired solve indicators, one fracture per row.

Columns are modular-4, modular-6, random-4, random-6. Run as a module for
synthetic checks. See results/v3.1/precision/README.md for the design and proof.
"""

from dataclasses import dataclass
from itertools import product
import json
import math

import numpy as np


PILOT = 32
CAP = 512
TARGET = 0.10
LOG_LIMIT = math.log(6 / 0.05)
NAMES = ("topology", "density", "interaction")
# Rows give 2T, 2D and I. Use I/2 only internally for a common [-1,1] scale.
WEIGHTS = np.array([[-1, -1, 1, 1], [-1, 1, -1, 1], [1, -1, -1, 1]])
SCALES = np.array([1, 1, 2])
SUPPORT = np.arange(-2, 3) / 2


@dataclass(frozen=True)
class Plan:
    """Retain the pilot statistic and freeze it before collecting confirmation."""

    max_sum_squares: int  # largest pilot sum of squared *doubled* normalized scores

    def __post_init__(self):
        if type(self.max_sum_squares) is not int or not 0 <= self.max_sum_squares <= 4 * PILOT:
            raise ValueError("invalid pilot statistic")

    @property
    def variance_budget(self):
        return min(1, self.max_sum_squares / (4 * PILOT) + 2 / PILOT)

    @property
    def stake(self):
        return TARGET / (self.variance_budget + TARGET**2 + 2 * TARGET)

    @property
    def blocks(self):
        a = self.variance_budget + TARGET**2
        gain = TARGET / 2 - a * math.log1p(2 * TARGET / a) / 4
        return 32 * math.ceil(LOG_LIMIT / (32 * gain))

    @property
    def within_cap(self):
        return self.blocks <= CAP


def _cells(rows, expected, allow_missing=False):
    cells = np.asarray(rows, dtype=object)
    if type(expected) is not int or expected <= 0 or cells.shape != (expected, 4):
        raise ValueError(f"expected {expected} independent rows of four registered outcomes")
    for value in cells.flat:
        if allow_missing and value is None:
            continue
        if not isinstance(value, (int, float, np.integer, np.floating, np.bool_)) or value not in (0, 1):
            raise ValueError("expected binary solve indicators")
    return cells.astype(float)


def plan(pilot) -> Plan:
    """Size a future study using 32 complete, independent external pilot blocks."""
    doubled = _cells(pilot, PILOT) @ WEIGHTS.T
    return Plan(int((doubled**2).sum(axis=0).max()))


def missing_bounds(rows, planned_blocks: int) -> dict:
    """Sharp sample mean ranges. Mark each unverified cell with None."""
    data = _cells(rows, planned_blocks, allow_missing=True)
    known = np.nan_to_num(data).sum(axis=0)
    missing = np.isnan(data).sum(axis=0)
    observed = WEIGHTS @ known
    lower = (observed + WEIGHTS.clip(max=0) @ missing) * SCALES / (2 * planned_blocks)
    upper = (observed + WEIGHTS.clip(min=0) @ missing) * SCALES / (2 * planned_blocks)
    return {name: (float(lo), float(hi)) for name, lo, hi in zip(NAMES, lower, upper)}


def _intervals(counts, stake):
    """Invert two monotone log products. Last dimension holds five score counts."""
    mean = (counts @ SUPPORT) / counts.sum(axis=-1)

    def lower_bound(histogram, center):
        outside = np.full_like(center, -1.0)
        inside = center
        for _ in range(42):
            mid = (outside + inside) / 2
            growth = np.log1p(stake * (SUPPORT - mid[..., None]))
            rejected = (histogram * growth).sum(axis=-1) > LOG_LIMIT + 1e-11
            outside = np.where(rejected, mid, outside)
            inside = np.where(rejected, inside, mid)
        return outside  # round outward, including when the boundary never rejects

    return mean, lower_bound(counts, mean), -lower_bound(counts[..., ::-1], -mean)


def analyze(confirmation, design: Plan) -> dict:
    """Return the three full-scale estimates and simultaneous 95% intervals."""
    if not design.within_cap:
        raise ValueError("planning limit exceeded")
    scores = _cells(confirmation, design.blocks) @ WEIGHTS.T / 2
    counts = (scores[..., None] == SUPPORT).sum(axis=0)
    mean, low, high = _intervals(counts, design.stake)
    return {
        name: dict(estimate=float(m * s), lower=float(lo * s), upper=float(hi * s))
        for name, m, lo, hi, s in zip(NAMES, mean, low, high, SCALES)
    }


# Synthetic stress tests. Each pattern is a complete paired block. A multinomial
# sample counts occurrences of those patterns without generating individual games.
_PATTERNS = np.array(list(product([0, 1], repeat=4)))
_DOUBLED = _PATTERNS @ WEIGHTS.T


def _scenario(rng, trials, probabilities):
    pilot_counts = rng.multinomial(PILOT, probabilities, size=trials)
    stats = (pilot_counts @ (_DOUBLED**2)).max(axis=1)
    table = [Plan(j) for j in range(4 * PILOT + 1)]
    n = np.array([row.blocks for row in table])[stats]
    passed = n <= CAP
    mu = (probabilities @ _DOUBLED) / 2
    record = dict(
        cell_probabilities=(probabilities @ _PATTERNS).round(8).tolist(),
        true_effects=((mu * SCALES).round(8) + 0.0).tolist(),
        approved=int(passed.sum()),
        median_requested=float(np.median(n)),
    )
    if not passed.any():
        return record
    stake = np.array([row.stake for row in table])[stats[passed], None, None]
    outcomes = rng.multinomial(n[passed], probabilities)
    hist = np.einsum("ij,jkl->ikl", outcomes, _DOUBLED[..., None] == 2 * SUPPORT)
    mean, low, high = _intervals(hist, stake)
    largest_radius = np.maximum(mean - low, high - mean).max(axis=1)
    missed = ((low > mu) | (high < mu)).any(axis=1)
    excluded = (low > 0) | (high < 0)
    record.update(
        mean_blocks_if_approved=round(float(n[passed].mean()), 2),
        missed_family=int(missed.sum()),
        missed_precision=int((largest_radius > TARGET + 1e-10).sum()),
        excluded_zero=excluded.sum(axis=0).tolist(),
        false_positive_family=int((excluded & np.isclose(mu, 0)).any(axis=1).sum()),
        median_max_radius=round(float(np.median(largest_radius)), 5),
    )
    return record


def simulate(seed=314159, trials=20_000):
    """Independent pilot and confirmation draws for each synthetic study."""
    rng = np.random.default_rng(seed)

    def independent(p):
        return np.prod(np.where(_PATTERNS, p, 1 - np.asarray(p)), axis=1)

    tied = (_DOUBLED == 0).all(axis=1) / 2  # 0000 or 1111
    fair = independent(0.5)
    opposite = (abs(_DOUBLED[:, 0]) == 2) / 2  # 0011 or 1100
    scenarios = {
        "tied": tied,
        "rare_disagreement": 0.98 * tied + 0.02 * opposite,
        "shared_difficulty": 0.6 * tied + 0.4 * fair,
        "independent_null": fair,
        "opposite_families": opposite,
        "main_10": independent([0.45, 0.45, 0.55, 0.55]),
        "main_15": independent([0.425, 0.425, 0.575, 0.575]),
        "interaction_20": independent([0.55, 0.45, 0.45, 0.55]),
        "main_05": independent([0.475, 0.475, 0.525, 0.525]),
        "mixed_opposition": 0.70 * tied + 0.30 * opposite,
    }
    return {
        "seed": seed,
        "trials_each": trials,
        "scenarios": {name: _scenario(rng, trials, p) for name, p in scenarios.items()},
    }


if __name__ == "__main__":
    print(json.dumps(simulate(), indent=2))
