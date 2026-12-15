"""Rebuild the public exclusion list from published warm-ups and development runs."""

import argparse
import json
from pathlib import Path

from swarm.v3.certify import COUNT, SIZES, _checkpoint
from swarm.v3.puzzle import Puzzle, generate
from swarm.v3.register import draw, require


def inventory(geometry, controls):
    data = Path(__file__).resolve().parents[1]
    grids = set()
    for name in ("manifest", "challenge"):
        archive = json.loads((data / f"fixtures/{name}.json").read_bytes())
        for entry in archive.values():
            if isinstance(entry, dict):
                grids.update(entry["accepted_sites_sha256"].values())
    require(len(grids) == 144, "incomplete feasibility tables")
    for n in SIZES:
        for i in range(COUNT):
            grids.add(_checkpoint(geometry, n, i)[0].grid_digest)
    require(len(grids) == 444, "overlapping or incomplete certification fixtures")
    suite = json.loads((data / "harness/controls.json").read_bytes())
    for i, expected in enumerate(suite["puzzles"]):
        body = json.loads((controls / f"{i:06d}.json").read_bytes())
        require(body["digest"] == expected, "unexpected control geometry")
        grids.add(Puzzle.from_dict(body).grid_digest)
    for seed, size in [(0, 9), (0, 10), (7, 45)]:
        grids.add(generate(seed, size).grid_digest)
    for folder in ("harness", "review"):
        local = json.loads((data / folder / "local.json").read_bytes())
        puzzle, _ = draw(local["register_seed"], "demo", local["header"]["block"], 9)
        require(puzzle.to_dict()["digest"] == local["header"]["puzzle"], "wrong model fixture")
        grids.add(puzzle.grid_digest)
    return sorted(grids)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("geometry", type=Path)
    cli.add_argument("controls", type=Path)
    args = cli.parse_args()
    print(json.dumps(inventory(args.geometry, args.controls), indent=2))
