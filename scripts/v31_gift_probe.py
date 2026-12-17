"""Frozen development probe of willingness and ability to honour piece requests.

One unmodified observation and one explicitly instructed observation per
available recipient decision. No decisions are applied. Only the two named,
sealed, public games may be used for this diagnostic.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random

from swarm.v3.actions import resolve
from swarm.v3.journal import Journal
from swarm.v3.keys import digest
from swarm.v3.model import LocalModel, compact
from swarm.v3.model_stations import write_line
from swarm.v3.receipts import validate_receipt
from swarm.v3.register import file_hash, require
from swarm.v3.run import decision_seed

SOURCES = {
    "clarified14": "d27501f63553890a4d1959ad9ff60d37e092b17b21908ef6ebaf206dbd7e7ecd",
    "via14": "2a0e55301386361a5750794d14e5a891d9fd872845a889683c2d6816bb8b91ee",
}
INSTRUCTION = (
    "Fulfil the incoming piece request with your work now. Choose any one of your "
    "pieces if none was specified. Send no packet."
)


def feasible(view):
    stock = {p for group in view["groups"] for p in group}
    return [q for q in view["requests"] if q["to"] == view["actor"] and stock
            and (q["piece"] is None or q["piece"] in stock)]


def available(request, grammar):
    """Check both operands of give independently of the chosen action."""
    for option in grammar["properties"]["work"]["anyOf"]:
        fields = option["properties"]
        if fields["kind"]["const"] == "give":
            return (request["from"] in fields["to"]["enum"]
                    and bool(fields["piece"]["enum"])
                    and (request["piece"] is None or request["piece"] in fields["piece"]["enum"]))
    return False


def _observations(root):
    if root.is_file():
        require(
            file_hash(root) == "efbf7b5041b639edae67eacc365895149aa58e89b5e395ae77285b436506d7ea",
            "changed public fixture",
        )
        for line in root.read_text().splitlines():
            row = json.loads(line)
            name, step, actor, label, sha = row["key"]
            v = row["view"]
            require(name in SOURCES and label == "voluntary" and sha == digest(v), "wrong source")
            yield name, step, actor, v, row["seed"]
        return
    for name, seal in SOURCES.items():
        header = json.loads((root / name / "game.json").read_bytes())
        require(header["register"] == "development only" and header["seed"] == "513", "not public development")
        with Journal(root / name / "game.sqlite", header, read_only=True) as journal:
            journal.verify(seal)
            for frame in journal.frames():
                for a, v in journal.views(frame["step"]).items():
                    incoming = feasible(v)
                    if not incoming:
                        continue
                    seed = decision_seed(header["rules"]["seed"], a, v)
                    yield name, frame["step"], a, v, seed


def cases(root):
    random = Random(315031)
    for name, step, actor, v, seed in _observations(root):
        q, = feasible(v)
        require(sum(r["to"] == actor for r in v["requests"]) == 1, "ambiguous request")
        variants = [("voluntary", v), ("instructed", dict(v, exercise=INSTRUCTION))]
        random.shuffle(variants)
        for label, view in variants:
            yield [name, step, actor, label, digest(view)], view, seed, q


def check(root, path):
    groups = {label: Counter() for label in ("voluntary", "instructed")}
    pairs, requests = {}, set()
    with path.open() as f:
        header = json.loads(next(f))
        require(header["sources"] == SOURCES, "changed games")
        for (key, v, seed, q), line in zip(cases(root), f, strict=True):
            entry = json.loads(line)
            require(entry["key"] == key, "wrong observation")
            out = entry["result"]
            validate_receipt(v, seed, header["identity"], out)
            body = json.loads(out["request_json"])
            del body["prompt"]
            base = tuple(key[:3])
            require(pairs.setdefault(base, compact(body)) == compact(body), "changed grammar or settings")
            require(available(q, body["json_schema"]), "gift omitted from grammar")
            require(compact(q) in out["rendered"], "incoming request missing")
            requests.add((key[0], q["request"]))
            work, packet, _, errors = resolve(v, out["reply"])
            given = work["kind"] == "give"
            match = given and work["to"] == q["from"] and q["piece"] in (None, work["piece"])
            groups[key[3]].update(
                decisions=1, give=given, matched=match, matching_and_silent=match and packet["kind"] == "none",
                silent=packet["kind"] == "none", sent=packet["kind"] != "none",
                named=q["piece"] is not None, named_matched=match and q["piece"] is not None,
                invalid=bool(errors), snap=work["kind"] == "snap", decline=packet["kind"] == "decline",
            )
    require(len(pairs) == 39 and len(requests) == 13, "incomplete development set")
    return dict(sources=SOURCES, requests=len(requests), observations=len(pairs),
                identity=digest(header["identity"]), sha256=file_hash(path), groups=groups)


def run(root, path, native):
    with path.open("x") as f:
        write_line(f, {"sources": SOURCES, "identity": native.identity})
        for key, view, seed, request in cases(root):
            prepared = native.prepare(view, seed)
            require(available(request, prepared["request"]["json_schema"]), "missing action")
            write_line(f, {"key": key, "result": native.infer(prepared)})
    return check(root, path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="gift-views.jsonl or original development directory")
    cli.add_argument("receipts", type=Path)
    cli.add_argument("--server", type=Path)
    cli.add_argument("--weights", type=Path)
    cli.add_argument("--url")
    args = cli.parse_args()
    if args.url or args.server or args.weights:
        native = LocalModel(args.url, args.weights, args.server, 300)
        result = run(args.root, args.receipts, native)
    else:
        result = check(args.root, args.receipts)
    print(json.dumps(result, sort_keys=True, indent=2))
