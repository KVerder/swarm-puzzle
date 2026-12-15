"""Development-only physical qualification for V3.1 (the puzzle half of Gate A).

    python -m swarm.v3.certify /private/gate-a --workers 2 --report summary.json

The directory contains private, atomically committed checkpoints. Rerun the
same command after an interruption. Only the small aggregate is suitable for
publication. A fresh directory checks the deterministic digest independently.
"""

import argparse
import inspect
import json
import math
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from statistics import mean, median

import networkx as nx

from .engine import bounds
from .geom_witness import witness
from .geometry import NORMALIZED_SHA256, certify_asset
from .keys import canonical, derive, digest
from .puzzle import ASSET_SHA256, REVISION, Puzzle, _central
from .register import draw, require, write_once

ROOT = "v31-geometric-qualification-v1"
SIZES = (9, 10, 45)
COUNT = 100


def _read(path):
    data = json.loads(path.read_bytes())
    require(digest(data["row"]) == data["checksum"], f"damaged checkpoint {path.name}")
    return data["row"]


def _write(path, row):
    write_once(path, {"row": row, "checksum": digest(row)})


def _draw(n, index):
    return draw(ROOT, f"geometry-dev-{n}", f"{index:06d}", n)


def _checkpoint(directory, n, index):
    path = directory / f"{n}-{index:03d}.json"
    if not path.exists():
        start, cpu = time.monotonic(), time.process_time()
        puzzle, rejected = _draw(n, index)
        elapsed, duration = time.monotonic() - start, time.process_time() - cpu
        _write(
            path,
            {
                "root": ROOT,
                "n": n,
                "index": index,
                "puzzle": puzzle.to_dict(),
                "rejections": rejected,
                "elapsed": elapsed,
                "cpu": duration,
            },
        )
    row = _read(path)
    require((row["root"], row["n"], row["index"]) == (ROOT, n, index), "wrong checkpoint address")
    require(all(math.isfinite(row[k]) and row[k] >= 0 for k in ("elapsed", "cpu")), "invalid timing")
    puzzle = Puzzle.from_dict(row["puzzle"])
    rejected = row["rejections"]
    require(puzzle.n == n and len(rejected) < 256, "invalid size or exhausted candidate stream")
    stream = [r["seed"] for r in rejected] + [puzzle.seed]
    for i, seed in enumerate(stream):
        require(
            seed == derive(ROOT, "fracture", f"geometry-dev-{n}", f"{index:06d}", i),
            "candidate stream mismatch",
        )
    return puzzle, row


def _sensor(puzzle):
    """Inspect all true pairs for every actor, including inaccessible ones.

    For wrong pairs count every cross-shard comparison. Central scores below
    700 cannot reach 800 even at maximum noise. For closer pairs evaluate the
    actual actor-specific reading. Nearest is the closest wrong side per
    source in displayed fine log area + log perimeter distance (ID tie break).
    """
    actors = range(puzzle.players)
    true = [puzzle.inspect(a, x, y) for x, y in enumerate(puzzle.mate) if x < y for a in actors]
    require(800 <= min(true) <= max(true) <= 1000, "true partner outside instrument range")
    for row in puzzle.fine:
        for reading in row:
            lo, hi = bounds(reading)
            require(1 <= lo <= reading <= hi, "coarse display excludes fine reading")
    logs = [tuple(map(math.log, r)) for r in puzzle.fine]
    nearest = [(math.inf, None)] * len(logs)
    wrong = high = 0
    hits = {}
    for x, y in combinations(range(len(logs)), 2):
        if y == puzzle.mate[x] or puzzle.shard[x] == puzzle.shard[y]:
            continue
        wrong += len(actors)
        d = abs(logs[x][0] - logs[y][0]) + abs(logs[x][1] - logs[y][1])
        nearest[x] = min(nearest[x], (d, y))
        nearest[y] = min(nearest[y], (d, x))
        a, b = puzzle.dimensions[x], puzzle.dimensions[y]
        if _central(min(a, b), max(a, b)) >= 700:
            k = sum(puzzle.inspect(actor, x, y) >= 800 for actor in actors)
            high += k
            hits[x, y] = k
    closest = [hits.get((min(x, y), max(x, y)), 0) for x, (_, y) in enumerate(nearest) if y is not None]
    return {
        "true_pairs": len(true),
        "true_min": min(true),
        "true_max": max(true),
        "wrong_pairs": wrong,
        "wrong_high": high,
        "closest_pairs": len(closest) * len(actors),
        "closest_high": sum(closest),
    }


def _binding():
    """Do not mix generator or verification code across interrupted workers."""
    sources = ("geometry", "puzzle", "keys", "certify", "geom_witness", "engine", "actions", "audit")
    return {
        "domain": ROOT,
        "draw": digest(inspect.getsource(draw)),
        "source": {
            name: sha256(Path(__file__).with_name(name + ".py").read_bytes()).hexdigest()
            for name in sources
        },
    }


def _verify(job):
    directory, n, index, redraw = job
    puzzle, row = _checkpoint(directory, n, index)
    path = directory / f"checked-{n}-{index:03d}.json"
    previous = _read(path) if path.exists() else None
    if previous is not None:
        require(previous["input"] == digest(row), "changed draw after verification")
        if not redraw:
            return previous["result"]
    if redraw:
        other, rejected = _draw(n, index)
        require(
            other.to_dict()["digest"] == row["puzzle"]["digest"] and rejected == row["rejections"],
            "candidate regeneration mismatch",
        )
    start = time.process_time()
    solution = witness(puzzle)
    sensor = _sensor(puzzle)
    cpu = time.process_time() - start
    graph = nx.Graph((puzzle.shard[x], puzzle.shard[y]) for x, y in enumerate(puzzle.mate))
    result = {
        "n": n,
        "index": index,
        "identity": puzzle.identity,
        "geometry": puzzle.geometry_digest,
        "grid": puzzle.grid_digest,
        "fixture": row["puzzle"]["digest"],
        "rejections": row["rejections"],
        "proposals": puzzle.proposals,
        "sensor": sensor,
        "witness": digest(solution),
        "rounds": solution["rounds"],
        "contacts": graph.number_of_edges(),
        "diameter": nx.diameter(graph),
        "min_volume": min(puzzle.volumes),
        "min_area": min(a for a, _, _ in puzzle.dimensions),
        "timings": {"elapsed": row["elapsed"], "cpu": row["cpu"], "checks_cpu": cpu},
    }

    if previous is not None:
        # Keep the original timings on replay. They never enter the certificate.
        result["timings"] = previous["result"]["timings"]
        require(result == previous["result"], "diagnostic regeneration mismatch")
    else:
        _write(path, {"input": digest(row), "result": result})
    return result


def _range(values):
    return [min(values), median(values), max(values)]


def _summary(rows):
    rejected = [r for row in rows for r in row["rejections"]]
    timings = [r["timings"] for r in rows]
    attempts = len(rows) + len(rejected)
    sensor = [r["sensor"] for r in rows]
    pairs = {
        k: sum(s[k] for s in sensor)
        for k in ("true_pairs", "wrong_pairs", "wrong_high", "closest_pairs", "closest_high")
    }
    counts = Counter(len(row["rejections"]) + 1 for row in rows)
    return {
        "boards": len(rows),
        "attempts": attempts,
        "acceptance": len(rows) / attempts,
        "attempts_histogram": {str(k): counts[k] for k in sorted(counts)},
        "rejections": dict(Counter(r["reason"] for r in rejected)),
        "site_proposals": sum(r["proposals"] for r in rows + rejected),
        "witness_by_24": sum(r["rounds"] <= 24 for r in rows),
        "witness_by_36": sum(r["rounds"] <= 36 for r in rows),
        "min_median_max": {
            k: _range([r[k] for r in rows])
            for k in ("rounds", "contacts", "diameter", "min_volume", "min_area")
        },
        "actor_pairs": {
            **pairs,
            "true_min": min(s["true_min"] for s in sensor),
            "true_max": max(s["true_max"] for s in sensor),
            "boards_with_confusion": sum(bool(s["wrong_high"]) for s in sensor),
            "wrong_high_fraction": pairs["wrong_high"] / pairs["wrong_pairs"],
            "closest_high_fraction": pairs["closest_high"] / pairs["closest_pairs"],
        },
        "seconds_per_board": {k: round(mean(row[k] for row in timings), 5) for k in timings[0]},
    }


def _aggregate(rows, count):
    rows = sorted(rows, key=lambda row: (row["n"], row["index"]))
    require(
        [(r["n"], r["index"]) for r in rows] == [(n, i) for n in SIZES for i in range(count)],
        "incomplete qualification set",
    )
    for key in ("identity", "geometry", "grid"):
        require(len({r[key] for r in rows}) == len(rows), "duplicate physical puzzle")
    by_size = {str(n): _summary([r for r in rows if r["n"] == n]) for n in SIZES}
    confusion = any(v["actor_pairs"]["wrong_high"] for v in by_size.values())
    if count == COUNT:
        require(confusion, "no confusing pair in development cohort")
    stable = [{k: v for k, v in row.items() if k != "timings"} for row in rows]
    return {
        "domain": ROOT,
        "revision": REVISION,
        "asset": ASSET_SHA256,
        "normalized": NORMALIZED_SHA256,
        "certificate_digest": digest(stable),
        "physical_cohort_complete": count == COUNT,
        "sizes": by_size,
    }


def certify(directory, *, workers=1, count=COUNT, replay=False):
    """Validate the physical cohort. Counts below 100 are explicitly diagnostic."""
    require(type(count) is int and 1 <= count <= COUNT, "invalid board count")
    require(type(workers) is int and workers > 0, "invalid worker count")
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_once(directory / "binding.json", _binding())
    certify_asset()
    jobs = [(directory, n, i, replay) for i in range(count) for n in SIZES]
    if workers == 1:
        rows = list(map(_verify, jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            rows = list(pool.map(_verify, jobs))
    return _aggregate(rows, count)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="private checkpoint directory")
    parser.add_argument("--report", type=Path, help="aggregate output only, use a new filename")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--count", type=int, default=COUNT, help="boards per size, 100 for the full cohort"
    )
    parser.add_argument(
        "--replay", action="store_true", help="also regenerate each draw and compare all bytes"
    )
    args = parser.parse_args()
    summary = certify(args.directory, workers=args.workers, count=args.count, replay=args.replay)
    if args.report:
        write_once(args.report, summary)
    print(canonical(summary).decode())


if __name__ == "__main__":
    main()
