"""One-step interface diagnostic on archived public opening observations only.

Default is an offline round trip of commands. Supply an isolated host for fresh
model selections. No choices are executed and no private answer file is read.
"""

import argparse
import json
import random
import tarfile
from collections import Counter
from copy import deepcopy
from pathlib import Path

from scripts import logical_pilot as pilot
from scripts import paired_trials
from swarm import model_calls
from swarm.action_contract import valid_command
from swarm.assembly_protocol import reply_schema
from swarm.search_workspace import decode_routed, routed_schema


def relabel(value, mapping):
    shard, dot, index = value.partition(".")
    return mapping[shard] + dot + index


def variant(original, change, seed):
    o = deepcopy(original)
    if o["action_history"]["turns"] or any(
        o[k]
        for k in (
            "requests",
            "recent_events",
            "own_fit_readings",
            "own_failed_snaps",
            "bench_groups",
            "outgoing_requests",
        )
    ):
        raise ValueError("only use fresh opening decisions")
    rng = random.Random(seed)
    ids = sorted({f.split(".")[0] for f in o["outline_handedness"]})
    shuffled = list(ids)
    if change == "labels":
        rng.shuffle(shuffled)
    mapping = dict(zip(ids, shuffled, strict=True))
    for key in ("held", "on_vase"):
        for row in o[key]:
            row[0] = relabel(row[0], mapping)
    o["outline_handedness"] = {relabel(f, mapping): v for f, v in o["outline_handedness"].items()}
    o["seams"] = [[relabel(f, mapping) for f in pair] for pair in o["seams"]]
    page = o["worksheet"]["unmeasured_rows"]
    for row in page:
        row["pair"] = ">".join(relabel(f, mapping) for f in row["pair"].split(">"))
    if change == "rows":
        rng.shuffle(page)
    return o, {v: k for k, v in mapping.items()}


def openings(archive):
    with tarfile.open(archive) as tf:
        for entry in tf:
            if not entry.name.endswith(".jsonl") or "/trial-" not in entry.name:
                continue
            seen = set()
            for row in map(json.loads, tf.extractfile(entry)):
                if row["type"] == "decision" and row["agent"] not in seen:
                    seen.add(row["agent"])
                    yield row
                    if len(seen) == 10:
                        break


def run(archive, folder, host=None):
    folder.mkdir(parents=True)
    if host:
        paired_trials.record_model(host, folder)
    counts = Counter()
    with (folder / "choices.jsonl").open("x") as log:
        for row in openings(archive):
            original = row["observation"]
            identity = row["decision_id"]
            wire = json.loads(row["reply"]["_audit"]["response"]["message"]["content"])
            if "pair" not in wire:
                raise ValueError("expected an opening worksheet pair")
            baseline = decode_routed(wire, original)
            records = {}
            for change in ("unchanged", "rows", "labels"):
                view, inverse = variant(original, change, identity)
                mapping = {v: k for k, v in inverse.items()}
                translated = dict(wire, pair=">".join(relabel(f, mapping) for f in wire["pair"].split(">")))
                schema = routed_schema(view, reply_schema(view))
                if not valid_command(translated, schema):
                    raise ValueError("presentation changed action legality")
                reply = decode_routed(translated, view)
                if host:
                    reply = model_calls.traced(
                        folder / "calls.jsonl", change, identity, pilot.ask, host, view, 60
                    )
                selected = {k: v for k, v in reply.items() if k != "_audit"}
                for key in ("source", "target"):
                    if key in selected:
                        selected[key] = relabel(selected[key], inverse)
                records[change] = selected
                if not host and selected != baseline:
                    raise ValueError("label round trip changed the physical choice")
                counts[change + "_same_as_control"] += selected == records["unchanged"]
            print(json.dumps(dict(decision=identity, model_called=bool(host), choices=records)), file=log)
            counts["openings"] += 1
    return dict(model_called=bool(host), **counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--archive", type=Path, default=Path("results/v2/ten-agent-ring-45-five/trial-logs.tar.gz")
    )
    parser.add_argument("--host", help="Opt into live inference for all three variants")
    args = parser.parse_args()
    print(json.dumps(run(args.archive, args.out), indent=2))
