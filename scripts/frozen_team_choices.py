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
    ids = sorted(
        {f.split(".")[0] for f in o["outline_handedness"]}
        | {f.split(".")[0] for pair in o["seams"] for f in pair}
    )
    shuffled = list(ids)
    if change == "labels":
        rng.shuffle(shuffled)
    mapping = dict(zip(ids, shuffled, strict=True))
    for key in ("held", "on_vase"):
        for row in o[key]:
            row[0] = relabel(row[0], mapping)
    o["outline_handedness"] = {relabel(f, mapping): v for f, v in o["outline_handedness"].items()}
    o["seams"] = [[relabel(f, mapping) for f in pair] for pair in o["seams"]]
    if change == "neighbours":
        rng.shuffle(o["neighbours"])
        o["inventory_reports"] = {str(n): o["inventory_reports"][str(n)] for n in o["neighbours"]}
    if "source_counts" in o.get("worksheet", {}):
        o["worksheet"]["source_counts"] = {
            ("all" if f == "all" else relabel(f, mapping)): n
            for f, n in o["worksheet"]["source_counts"].items()
        }
    page = o.get("worksheet", {}).get("unmeasured_rows", [])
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


def current_openings(log):
    with log.open() as stream:
        for line in stream:
            event = json.loads(line)
            if event["type"] == "decision" and event["time"] == 0:
                if event["observation"].get("capability_revision") != 2:
                    raise ValueError("use an opening trial from the current team interface")
                yield event


def translate(command, mapping):
    translated = dict(command)
    for key in ("source", "target", "disclose"):
        if key in translated and translated[key] != "all":
            translated[key] = relabel(translated[key], mapping)
    return translated


def run(archive, folder, host=None, current=False):
    folder.mkdir(parents=True)
    if host:
        paired_trials.record_model(host, folder)
    counts = Counter()
    with (folder / "choices.jsonl").open("x") as log:
        for row in current_openings(archive) if current else openings(archive):
            original = row["observation"]
            identity = row["decision_id"]
            if current:
                baseline = {k: v for k, v in row["reply"].items() if k != "_audit"}
                changes = ["unchanged", "labels", "neighbours"]
                if "worksheet" in original:
                    changes.append("rows")
            else:
                wire = json.loads(row["reply"]["_audit"]["response"]["message"]["content"])
                if "pair" not in wire:
                    raise ValueError("expected an opening worksheet pair")
                baseline = decode_routed(wire, original)
                changes = ["unchanged", "rows", "labels"]
            records = {}
            for change in changes:
                view, inverse = variant(original, change, identity)
                mapping = {v: k for k, v in inverse.items()}
                if current:
                    translated = translate(baseline, mapping)
                    schema = reply_schema(view)
                else:
                    translated = dict(
                        wire, pair=">".join(relabel(f, mapping) for f in wire["pair"].split(">"))
                    )
                    schema = routed_schema(view, reply_schema(view))
                if not valid_command(translated, schema):
                    raise ValueError("presentation changed action legality")
                reply = translated if current else decode_routed(translated, view)
                if host:
                    reply = model_calls.traced(
                        folder / "calls.jsonl", change, identity, pilot.ask, host, view, 60
                    )
                selected = {k: v for k, v in reply.items() if k != "_audit"}
                selected = translate(selected, inverse)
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
    parser.add_argument("--current-trial", type=Path, help="Use a modern trial.jsonl instead of the archive")
    parser.add_argument("--host", help="Opt into live inference for every variant")
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.current_trial or args.archive, args.out, args.host, bool(args.current_trial)), indent=2
        )
    )
