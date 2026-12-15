"""Estimate the cost of confirmation from a complete, verified external pilot."""

import argparse
import json
import math
from pathlib import Path

from .register import load, require
from .study import collect


def forecast(pilot, elapsed, journal_bytes):
    """Use observed means for planning and a separate design maximum for calls.

    Elapsed is total wall time across all scheduled games, including their
    generation calls, waiting and journal writes. Never sum parallel latencies.
    """
    require(
        pilot["phase"] == "pilot" and not pilot["missing"] and len(pilot["rows"]) == 128,
        "a complete external pilot is required",
    )
    require(
        type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed > 0,
        "supply the positive measured pilot duration in seconds",
    )
    require(type(journal_bytes) is int and journal_bytes > 0, "journal sizes unavailable")
    totals = {k: sum(r[k] for r in pilot["rows"]) for k in ("decisions", "input_tokens", "output_tokens")}
    require(all(v > 0 for v in totals.values()), "missing pilot usage")
    rate = totals["decisions"] / elapsed
    profiles = {}
    for name, plan in pilot["plan"]["profiles"].items():
        n = plan["blocks"]
        games = 4 * n
        maximum = games * 14 * 24
        scale = games / len(pilot["rows"])
        profiles[name] = {
            "passes_pilot_gates": pilot["gate"]["passed"] and plan["eligible"],
            "new_games": games,
            "maximum_decisions": maximum,
            "days_at_observed_load": elapsed * scale / 86400,
            "days_at_full_occupancy_and_observed_rate": maximum / rate / 86400,
            "estimated_journal_gib": journal_bytes * scale / 2**30,
            "projected_usage": {k: math.ceil(v * scale) for k, v in totals.items()},
            # Hypothetical IID per-dispatch loss, without recovery.
            "max_loss_probability_for_95pct_complete_at_full_occupancy": -math.expm1(
                math.log(0.95) / maximum
            ),
        }
    return {
        "pilot_register": pilot["register"],
        "pilot_seconds": elapsed,
        "pilot_usage": totals,
        "pilot_journal_bytes": journal_bytes,
        "decisions_per_second": rate,
        "confirmation_only": profiles,
    }


def measure(path, expected, elapsed):
    manifest, root = load(path, expected)
    require(manifest["phase"] == "pilot", "use a registered network pilot")
    pilot = collect(path, expected=root, verify=True)
    size = sum((path / f"{r['block']}-{r['cell']}.sqlite").stat().st_size for r in pilot["rows"])
    return forecast(pilot, elapsed, size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--expected", required=True, help="registered pilot commitment")
    parser.add_argument("--elapsed", required=True, type=float, help="total measured execution seconds")
    args = parser.parse_args()
    print(json.dumps(measure(args.path, args.expected, args.elapsed), indent=2, allow_nan=False))
