"""Replay the V3.1 development or validation card from immutable physical fixtures."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import replace
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean

import numpy as np

from .audit import audit, same_schedule
from .game import ARMS, LOOSE, N, ROUNDS, draw, play
from .networks import graph

ROOT = Path(__file__).resolve().parents[1] / "results/v3.1"
CELLS = ("modular4", "modular6", "random4", "random6")
H = 24
GRID = .15
SILENT = ("fine", "first", "coarse", "careful", "bench")
CHALLENGE = ("reference", "half", "area1", "area10")
ARMS_BY_VERSION = {
    "initial": ("fine", "first", "coarse", "careful", "records", "masked", "bench", "tools", "carry"),
    "revised": ARMS,
    **{trial: ("expert", "blank", "careful") for trial in CHALLENGE},
}
VERSIONS = {"dev": ("initial", "revised"), "validation": ("revised", "area10"),
            "challenge": CHALLENGE}
COMPARISONS = (("expert", "blank"), ("expert", "direct"), ("records", "masked"),
               ("tools", "carry"), ("tools", "bench"))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def score(result, trace, cell, version, sides):
    h = H
    curve = result["curve"]
    finish = result["finish"]
    events = result["events"]
    counts = events[h - 1].copy()
    del counts["useful"]
    # Only contacts received strictly before the horizon can inform a choice.
    available = events[h - 2]["useful"]
    return dict(seed=result["seed"], version=version, arm=result["arm"], cell=cell,
                contacts=sides // 2, solved18=int(curve[17] == LOOSE),
                solved=int(curve[h - 1] == LOOSE), solved36=int(curve[-1] == LOOSE),
                finish=finish or "", restricted=min(h, finish or h), placed=curve[h - 1],
                available=available, arrived4=events[3]["delivered"],
                arrived12=events[11]["delivered"], **counts,
                trajectory=" ".join(map(str, curve)), trace_sha256=digest(trace))


def work(trace):
    return [{k: v for k, v in frame.items() if k != "packets"} for frame in trace]


def one_version(fixture, version):
    minimum = {"area10": 10, "area1": 1}.get(version, 0)
    d = draw(fixture, .5 if version == "initial" else GRID, min_area=minimum)
    if version == "half":
        rng = np.random.default_rng([3101, d.seed, 10])
        d = replace(d, send_slots=rng.integers(2, size=(ROUNDS, N), dtype=bool))
    arms = ARMS_BY_VERSION[version]
    silent = {}
    rows = []
    for cell in CELLS:
        g = graph(N, int(cell[-1]), cell[:-1], d.seed)
        traces = {}
        for arm in arms:
            trace = []
            result = play(d, g, arm, trace)
            if arm in SILENT and cell != CELLS[0]:
                if trace != silent[arm]:
                    raise ValueError(f"Silent policy {arm} depends on graph")
                traces[arm] = trace
                continue
            audit(d, g, arm, trace, result)
            if arm in SILENT:
                silent[arm] = trace
            traces[arm] = trace
            rows.append(score(result, trace, "shared" if arm in SILENT else cell,
                              version, len(d.shard)))
        for active, masked, stationary in (("expert", "blank", "careful"),
                                            ("records", "masked", "coarse")):
            if active in traces:
                same_schedule(traces[active], traces[masked])
                if work(traces[masked]) != work(traces[stationary]):
                    raise ValueError("Masked traffic changed work")
        if "direct" in traces:
            same_schedule(traces["direct"], traces["blank"])
    return rows


def block(job):
    fixture, phase = job
    versions = VERSIONS[phase]
    return [row for v in versions for row in one_version(fixture, v)]


def paired(deltas):
    """Uncertainty belongs to independent fractures, including when all four cells differ."""
    n = len(deltas)
    # Distribution-free, one-sided 95% lower bound for one fixed contrast in [-1,1].
    return dict(mean=mean(deltas), positive=sum(d > 0 for d in deltas),
                tied=deltas.count(0), negative=sum(d < 0 for d in deltas),
                lower95=max(-1.0, mean(deltas) - math.sqrt(2 * math.log(20) / n)))


def summarize(rows, expected_arms):
    records = {(r["seed"], r["arm"], r["cell"]): r for r in rows}
    seeds = sorted({r["seed"] for r in rows})
    arms = sorted(expected_arms)
    if len(records) != len(rows) or len(seeds) != 48:
        raise ValueError("Require 48 unique complete blocks per version")
    def cells(a):
        return ("shared",) if a in SILENT else CELLS
    if set(records) != {(s, a, c) for s in seeds for a in arms for c in cells(a)}:
        raise ValueError("Missing or unexpected game")
    def wins(s, a):
        return mean(records[s, a, c]["solved"] for c in cells(a))
    by_arm = {}
    for a in arms:
        entries = [records[s, a, c] for s in seeds for c in cells(a)]
        by_arm[a] = dict(games=len(entries),
                         **{k: sum(e[k] for e in entries) for k in ("solved18", "solved", "solved36")},
                         **{k: mean(e[k] for e in entries)
                            for k in ("placed", "restricted", "available", "arrived4", "arrived12",
                                      "packets", "claims", "conflicts", "delivered", "gifts",
                                      "parallel", "relay_empty", "upgraded")})
    diffs = {f"{a}-{b}": paired([wins(s, a) - wins(s, b) for s in seeds])
             for a, b in COMPARISONS if a in arms and b in arms}
    return dict(game_rows=len(rows), blocks=len(seeds), arms=by_arm, paired=diffs)


def gates(revised):
    stats = revised["arms"]
    def rate(arm):
        return stats[arm]["solved"] / stats[arm]["games"]
    effect = revised["paired"]["expert-blank"]
    return {
        "interior_expert": .15 <= rate("expert") <= .85,
        "interior_silent": .15 <= rate("careful") <= .85,
        "paired_gain": effect["mean"] >= .15,
        "positive_lower_bound": effect["lower95"] > 0,
        "record_use_opportunity": stats["expert"]["available"] >= 21,
    }


def describe_cells(rows):
    """Only run after the final validation decision. These are descriptive."""
    results = {}
    for version in ("revised", "area10"):
        for arm in ("expert", "direct", "records", "tools"):
            group = [r for r in rows if r["version"] == version and r["arm"] == arm]
            if not group:
                continue
            stats = {}
            for cell in CELLS:
                matches = [r for r in group if r["cell"] == cell]
                stats[cell] = dict(solves=sum(r["solved"] for r in matches),
                                   games=len(matches),
                                   **{k: mean(r[k] for r in matches)
                                      for k in ("arrived4", "arrived12", "available",
                                                "restricted", "packets", "placed")})
            results[f"{version}-{arm}"] = stats
    return results


def run(phase, dest, workers):
    data = (ROOT / f"fixtures/{phase}.jsonl").read_bytes()
    register = "challenge" if phase == "challenge" else "manifest"
    manifest = json.loads((ROOT / f"fixtures/{register}.json").read_text())[phase]
    if sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError("Frozen fixture mismatch")
    jobs = [(json.loads(line), phase) for line in data.splitlines()]
    with ProcessPoolExecutor(workers) as pool:
        rows = [r for results in pool.map(block, jobs) for r in results]
    if set((r["version"], r["seed"]) for r in rows) != {
        (v, f["seed"]) for v in VERSIONS[phase] for f, _ in jobs
    }:
        raise ValueError("Incomplete study register")
    report = {v: summarize([r for r in rows if r["version"] == v], ARMS_BY_VERSION[v])
              for v in VERSIONS[phase]}
    if phase == "challenge":
        report["checks"] = {v: gates(report[v]) for v in CHALLENGE}
    else:
        report["checks"] = gates(report["revised"])
    if phase == "validation":
        report["descriptive"] = describe_cells(rows)
    dest.mkdir(parents=True, exist_ok=False)
    with (dest / "games.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (dest / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(phase, len(rows), report["checks"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=tuple(VERSIONS))
    parser.add_argument("dest", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    run(args.phase, args.dest, args.workers)
