"""Paired V3 solve outcomes. Each row represents one verified game.

The caller authenticates outcomes, verifies pilot independence and supplies the
complete, frozen block register. Absent primary outcomes stay unknown. Never
select a profile after seeing confirmation outcomes. See docs/design-v3.1/power.md.
"""

import math
from collections import Counter
from statistics import fmean, stdev

import numpy as np

from feasibility import precision

CELLS = ("modular4", "modular6", "random4", "random6")
# The coarse profile retains the feasibility design. The two larger profiles
# have a fixed N and stake, independent of the external pilot's results.
FIXED = {"fine": (2688, 0.10), "robust": (9984, 0.03)}
PROFILES = ("descriptive", "coarse", *FIXED)
COUNTS = ("placed", "total", "decisions", "packets", "gifts", "delivered", "invalid", "conflicts")
EXTRA_COUNTS = (
    "inspections",
    "interrupted",
    "timely",
    "actionable",
    "parallel",
    "forwarders",
    "senders",
    "input_tokens",
    "output_tokens",
)


def _check(row):
    if type(row.get("solved")) is not bool:
        raise ValueError("solved must be a boolean for a verified game")
    counts = (*COUNTS, *(k for k in EXTRA_COUNTS if k in row))
    if any(type(row.get(k)) is not int or row[k] < 0 for k in counts):
        raise ValueError("expected nonnegative integer counts")
    if not 0 <= row["placed"] <= row["total"] or not row["total"]:
        raise ValueError("invalid progress")
    if row["solved"] != (row["placed"] == row["total"]):
        raise ValueError("solve and progress disagree")
    if (
        type(row.get("restricted")) not in (int, float)
        or not math.isfinite(row["restricted"])
        or row["restricted"] < 0
    ):
        raise ValueError("invalid restricted time")
    if "elapsed" in row and (
        type(row["elapsed"]) not in (int, float)
        or not 0 <= row["elapsed"] <= row["restricted"]
        or row["solved"]
        and row["elapsed"] != row["restricted"]
    ):
        raise ValueError("invalid elapsed time")
    if "stop" in row and (
        row["stop"] not in ("solved", "quiescent", "horizon")
        or (row["stop"] == "solved") != row["solved"]
    ):
        raise ValueError("invalid stopping cause")


def _register(rows, expected):
    blocks = list(expected)
    if (
        not blocks
        or isinstance(expected, str)
        or any(type(b) is not str or not b for b in blocks)
        or len(set(blocks)) != len(blocks)
    ):
        raise ValueError("expected a register of distinct block IDs")
    seen = {b: {} for b in blocks}
    totals = set()
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("expected a game record")
        block, cell = row.get("block"), row.get("cell")
        if type(block) is not str or block not in seen or cell not in CELLS:
            raise ValueError("unregistered primary game")
        if cell in seen[block]:
            raise ValueError(f"duplicate game {block}/{cell}")
        _check(row)
        seen[block][cell] = row
        totals.add(row["total"])
    if len(totals) > 1:
        raise ValueError("mixed puzzle sizes")
    missing = [{"block": b, "cell": c} for b in blocks for c in CELLS if c not in seen[b]]
    outcomes = [[seen[b].get(c, {}).get("solved") for c in CELLS] for b in blocks]
    return seen, outcomes, missing


def _cells(games):
    out = {}
    for c in CELLS:
        rows = [block[c] for block in games.values() if c in block]
        solves = sum(r["solved"] for r in rows)
        n, scheduled = len(rows), len(games)
        fields = ("restricted", *COUNTS, *EXTRA_COUNTS, "elapsed")
        means = {k: fmean(r[k] for r in rows) for k in fields if n and all(k in r for r in rows)}
        if n:
            means["progress"] = fmean(r["placed"] / r["total"] for r in rows)
        # An unresolved game contributes to the denominator through the
        # deadline, even if quiescence ended the simulation early.
        arrivals = Counter(r["restricted"] for r in rows if r["solved"])
        completed, curve = 0, []
        for time, count in sorted(arrivals.items()):
            completed += count
            curve.append([time, completed])
        out[c] = {
            "scheduled": scheduled,
            "verified": n,
            "solves": solves,
            "solve_rate": solves / n if n == scheduled else None,
            "solve_bounds": [solves / scheduled, (solves + scheduled - n) / scheduled],
            "observed_means": means,
            "observed_cumulative_solves": curve,
        }
        if n and all("stop" in r for r in rows):
            out[c]["stops"] = dict(Counter(r["stop"] for r in rows))
    return out


def _secondary(games, cells):
    """Descriptive changes and their paired standard errors for complete metrics."""
    result = {}
    for key in cells[CELLS[0]]["observed_means"]:
        if key in ("total", "placed") or any(key not in c["observed_means"] for c in cells.values()):
            continue
        values = np.array(
            [[g[cell]["placed" if key == "progress" else key] for cell in CELLS] for g in games.values()],
            dtype=float,
        )
        if key == "progress":
            values /= cells[CELLS[0]]["observed_means"]["total"]
        scores = values @ precision.WEIGHTS.T * precision.SCALES / 2
        result[key] = {
            name: {
                "estimate": float(v.mean()),
                "paired_se": float(v.std(ddof=1)) / math.sqrt(len(v)) if len(v) > 1 else None,
            }
            for name, v in zip(precision.NAMES, scores.T, strict=True)
        }
    return result


def plan(rows: list[dict], expected: list[str]) -> dict:
    """Plan from an independent pilot. Eligibility covers statistical gates only."""
    games, indicators, missing = _register(rows, expected)
    if len(games) != precision.PILOT:
        raise ValueError("register exactly 32 pilot blocks")
    old = precision.plan(indicators) if not missing else None
    rate = float(np.mean(indicators)) if old else None
    eligible = rate is not None and 0.15 <= rate <= 0.85
    profiles = {}
    for name, (blocks, stake) in {
        "coarse": (old.blocks, old.stake) if old else (None, None),
        **FIXED,
    }.items():
        profiles[name] = {
            "blocks": blocks,
            "stake": stake,
            "eligible": eligible and (name != "coarse" or old.within_cap),
            "games_including_pilot": 4 * (blocks + precision.PILOT) if blocks else None,
        }
    return {
        "pilot_blocks": len(games),
        "pilot_solve_rate": rate,
        "pilot_max_second_moment": old.max_sum_squares / (4 * precision.PILOT) if old else None,
        "missing": missing,
        "profiles": profiles,
        "eligible": profiles["coarse"]["eligible"],
        "blocks": profiles["coarse"]["blocks"],
    }


def _effects(samples, stake):
    # T, D and I/2 are all supported on {-1, -0.5, 0, 0.5, 1}. The same
    # inversion as the locked coarse study applies for any fixed stake in (0, .5).
    scores = samples @ precision.WEIGHTS.T / 2
    intervals = None
    if stake is not None:
        counts = (scores[..., None] == precision.SUPPORT).sum(axis=0)
        _, low, high = precision._intervals(counts, stake)
        intervals = zip(low * precision.SCALES, high * precision.SCALES, strict=True)
    effects = {}
    for name, values in zip(precision.NAMES, (scores * precision.SCALES).T, strict=True):
        item = {
            "estimate": float(values.mean()),
            "paired_se": stdev(values.tolist()) / math.sqrt(len(values)) if len(values) > 1 else None,
            "tied": int((values == 0).sum()),
            "positive": int((values > 0).sum()),
            "negative": int((values < 0).sum()),
        }
        if intervals is not None:
            lo, hi = next(intervals)
            item.update(lower=float(lo), upper=float(hi))
        effects[name] = item
    return effects


def report(
    rows: list[dict],
    expected: list[str],
    *,
    profile: str = "descriptive",
    pilot: list[dict] | None = None,
) -> dict:
    """Summarize one clock, controller and primary family. Omit lost rows.

    A complete descriptive run never gets formal intervals. A confirmatory run
    must pass the pilot gate and supply exactly the preregistered sample size.
    A missing outcome prevents all primary inference regardless of sample size.
    """
    if profile not in PROFILES:
        raise ValueError("unknown analysis profile")
    games, indicators, missing = _register(rows, expected)
    n = len(games)
    stake = None
    if profile != "descriptive":
        if pilot is None:
            raise ValueError("independent pilot required")
        decision = plan(pilot, [f"{i:06d}" for i in range(precision.PILOT)])["profiles"][profile]
        if not decision["eligible"]:
            raise ValueError("pilot failed the selected statistical gate")
        if n != decision["blocks"]:
            raise ValueError(f"expected {decision['blocks']} confirmation blocks")
        if rows and rows[0]["total"] != pilot[0]["total"]:
            raise ValueError("pilot and confirmation puzzle size mismatch")
        stake = decision["stake"]
    elif pilot is not None:
        raise ValueError("a descriptive analysis does not use an external pilot")
    summary = {
        "profile": profile,
        "blocks": n,
        "missing": missing,
        "cells": _cells(games),
        "effects": {},
        "bounds": {k: list(v) for k, v in precision.missing_bounds(indicators, n).items()},
    }
    if missing:
        return dict(summary, status="incomplete")
    samples = np.asarray(indicators, dtype=float)
    m4, m6, r4, r6 = samples.mean(axis=0).tolist()
    effects = _effects(samples, stake)
    summary.update(
        status="descriptive" if stake is None else "confirmed",
        effects=effects,
        descriptive_secondary=_secondary(games, summary["cells"]),
        simple_differences={
            "random_minus_modular_4": r4 - m4,
            "random_minus_modular_6": r6 - m6,
            "six_minus_four_modular": m6 - m4,
            "six_minus_four_random": r6 - r4,
        },
    )
    if stake is not None:
        target = 0.10 if profile == "coarse" else 0.05
        summary.update(
            stake=stake,
            simultaneous_coverage=0.95,
            precision_met=all(
                max(v["upper"] - v["estimate"], v["estimate"] - v["lower"]) <= target * scale + 1e-10
                for v, scale in zip(effects.values(), (1, 1, 2), strict=True)
            ),
        )
    return summary
