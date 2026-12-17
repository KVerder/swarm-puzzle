"""Read-only development sensitivity to the measurements in a delivered record.

Use the first visible delivery per owned piece in three sealed public games.
The coarsened screen is a diagnostic intervention on the measurements alone.
No trajectory is advanced. Replaying an original view measures repeatability.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random

from scripts.v31_gift_probe import SOURCES
from swarm.v3 import model, register
from swarm.v3.actions import resolve
from swarm.v3.engine import bounds
from swarm.v3.journal import Journal
from swarm.v3.keys import digest
from swarm.v3.model_stations import write_line
from swarm.v3.receipts import validate_receipt
from swarm.v3.register import require
from swarm.v3.run import decision_seed

ARCHIVES = {"visual14": "db0c8724c79e671fc40deefcfddb24826c7f8119b24c9f231ce510937160e404", **SOURCES}
PUBLIC_SHA = "fc155922f274f49a6ec1d673899fc6c3ab57cef46b391ff524280b15001c1076"


def extract(path):
    """A receipt can carry several cards. Treat the observation as one decision."""
    for name, seal in ARCHIVES.items():
        header = json.loads((path / name / "game.json").read_bytes())
        require(header["register"] == "development only" and header["seed"] == "513", "private fixture")
        seen = set()
        with Journal(path / name / "game.sqlite", header, read_only=True) as journal:
            journal.verify(seal)
            for frame in journal.frames():
                for actor, view in journal.views(frame["step"]).items():
                    arrivals = {r["card"] for r in view["inbox"] if r["kind"] == "record"}
                    stock = {p for group in view["groups"] for p in group}
                    owned = {r["card"] for r in view["cards"] if r["owner"] == actor and r["opened"]}
                    pieces = (arrivals & stock & owned) - seen
                    if pieces:
                        seen.update(pieces)
                        yield {
                            "source": [name, frame["step"], actor],
                            "pieces": sorted(pieces), "view": view,
                            "seed": decision_seed(header["rules"]["seed"], actor, view),
                        }


def coarsen(view, pieces):
    held = []
    for row in view["held"]:
        i, p, x, y, u, v = row
        if p in pieces:
            require(x == y and u == v, "arrival missing its fine reading")
            row = [i, p, *bounds(x), *bounds(u)]
        held.append(row)
    require(held != view["held"], "no measurement change")
    return {**view, "held": held}


def cases(source):
    if source.is_file():
        require(register.file_hash(source) == PUBLIC_SHA, "changed public screens")
        samples = [json.loads(line) for line in source.read_text().splitlines()]
    else:
        samples = list(extract(source))
    require(len(samples) == 43, "incomplete public set")
    rng = Random(315032)
    for data in samples:
        v, pieces = data["view"], data["pieces"]
        trials = [("fine", v), ("repeat", v), ("coarse", coarsen(v, pieces))]
        rng.shuffle(trials)
        for label, view in trials:
            yield [*data["source"], label, digest(view)], view, data["seed"], pieces


def collect(source, path, native):
    with path.open("x") as f:
        write_line(f, {"sources": ARCHIVES, "identity": native.identity})
        for key, view, seed, _ in cases(source):
            result = native.decide(view, seed)
            write_line(f, {"key": key, "result": result})


def check(source, path):
    items, settings = {}, {}
    with path.open() as f:
        header = json.loads(next(f))
        require(header["sources"] == ARCHIVES, "wrong source")
        for (key, view, seed, pieces), line in zip(cases(source), f, strict=True):
            row = json.loads(line)
            require(row["key"] == key, "changed case")
            entry = row["result"]
            validate_receipt(view, seed, header["identity"], entry)
            request = json.loads(entry["request_json"])
            del request["prompt"]
            address = tuple(key[:3])
            require(settings.setdefault(address, model.compact(request)) == model.compact(request),
                    "changed decoding settings or legal actions")
            items.setdefault(address, {})[key[3]] = (view, entry, set(pieces))
    # Only the offline observer may consult true matches, after all choices.
    puzzle, _ = register.draw("513", "demo", "000000", 45)
    counts = Counter()
    for group in items.values():
        moves = {}
        require(group["fine"][1]["request_json"] == group["repeat"][1]["request_json"],
                "repeat request changed")
        for label, (view, entry, pieces) in group.items():
            w, p, _, errors = resolve(view, entry["reply"])
            moves[label] = w, p
            counts[label + "_invalid"] += bool(errors)
            if w["kind"] != "snap":
                continue
            counts[label + "_snaps"] += 1
            source_face = w["source"]
            touched = puzzle.shard[source_face] in pieces
            correct = puzzle.mate[source_face] == w["target"]
            counts[label + "_true"] += correct
            counts[label + "_on_arrival"] += touched
            counts[label + "_true_on_arrival"] += correct and touched
        for name in ("repeat", "coarse"):
            for i, slot in enumerate(("work", "packet")):
                counts[name + "_changed_" + slot] += moves["fine"][i] != moves[name][i]
        counts["delivered_pieces"] += len(group["fine"][2])
    require(len(items) == 43, "duplicate case")
    return {
        "observations": len(items), "scores": counts, "identity": digest(header["identity"]),
        "sources": ARCHIVES, "sha256": register.file_hash(path),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("receipts", type=Path)
    cli.add_argument("--url")
    cli.add_argument("--weights", type=Path)
    cli.add_argument("--server", type=Path)
    args = cli.parse_args()
    if args.url or args.weights or args.server:
        actor = model.LocalModel(args.url, args.weights, args.server, 300)
        collect(args.source, args.receipts, actor)
    print(json.dumps(check(args.source, args.receipts), sort_keys=True, indent=2))
