"""Read-only V3.1 diagnostics. No inference, grading overrides or game writes.

Run as python -m scripts.v31_diagnostics. For private cohorts, expose only
pooled descriptive counts. Never feed these retrospective measures back
to a player. Station tasks measure compliance, games measure voluntary play.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from swarm.v3.actions import resolve
from swarm.v3.journal import Journal
from swarm.v3.model import _file_sha
from swarm.v3.model_stations import evaluate, schedule
from swarm.v3.presentation import chart
from swarm.v3.register import load, require
from swarm.v3.study import collect


def station_counts(trials, replies):
    """Measure both unwanted sends and omitted sends, independent of work."""
    metrics = Counter()
    groups = defaultdict(dict)
    for t, raw in zip(trials, replies, strict=True):
        work, packet, _, errors = resolve(t.view, raw)
        send = t.packet["kind"] != "none"
        actual = packet["kind"] != "none"
        explicit = isinstance(raw, dict) and isinstance(raw.get("packet"), dict)
        metrics.update(
            decisions=1,
            explicit_packet=explicit,
            invalid=int(bool(errors)),
            work_correct=work == t.work and not ({"envelope", "work"} & errors.keys()),
            both_correct=not errors and (work, packet) == (t.work, t.packet),
            send_requested=send,
            sent_on_request=send and actual,
            exact_send=send and packet == t.packet,
            silence_requested=not send,
            sent_despite_silence=not send and actual,
            explicit_silence=not send and explicit and not actual and not ({"envelope", "packet"} & errors.keys()),
        )
        if t.work["kind"] == "snap":
            choice = (work.get("target"), work.get("source")) if work["kind"] == "snap" else None
            groups[t.station, t.case][t.swap, t.reverse] = (choice, t.work)
    by = defaultdict(Counter)
    for (station, _), items in groups.items():
        for i in (0, 1):
            for change, keys in (
                ("evidence", ((0, i), (1, i))),
                ("order", ((i, 0), (i, 1))),
            ):
                (a, x), (b, y) = (items[k] for k in keys)
                series = by[station]
                series[change + "_pairs"] += 1
                named = a is not None and b is not None and a[0] == x["target"] and b[0] == y["target"]
                series[change + "_both_named"] += named
                series[change + "_source_changed"] += named and a[1] != b[1]
                series[change + "_both_correct"] += named and a[1] == x["source"] and b[1] == y["source"]
    return {"counts": dict(metrics), "source_choice": dict(by)}


def stations(path):
    """Require the ordinary verifier first, then summarize the same bytes."""
    checksum = _file_sha(path)
    report = evaluate(path)
    with path.open(encoding="utf-8") as f:
        next(f)
        summary = station_counts(
            schedule(report["seed"]), (json.loads(line)["result"]["reply"] for line in f)
        )
    require(_file_sha(path) == checksum, "changed station file")
    return {
        "sha256": checksum,
        "development": report["development_seed"],
        "passed": report["passed"],
        "stations": report["stations"],
        **summary,
    }


def classify(view, work):
    """Describe a snap from its pre-choice evidence, without reading true mates."""
    edges = set()
    for ts, hs in chart(view):
        edges.update((t, h) for t in ts for h in hs)
    pair = work["target"], work["source"]
    if not edges:
        return "no_overlap_available"
    if pair not in edges:
        return "outside_overlap"
    if sum(pair[0] == t or pair[1] == h for t, h in edges) == 1:
        return "isolated"
    return "ambiguous"


def game_counts(journal):
    """Separate lost claims, wrong physical tests, and accepted packet decisions."""
    counts = Counter()
    kinds = defaultdict(Counter)
    snaps = defaultdict(Counter)
    attempted = {}
    failed = set()
    recovered = set()
    for frame in journal.frames():
        views = journal.views(frame["step"])
        for d in frame["decisions"]:
            actor, work, packet = d["actor"], d["work"], d["packet"]
            view = views[actor]
            counts["decisions"] += 1
            counts["invalid_decisions"] += bool(d["errors"])
            for slot in ("work", "packet"):
                if "envelope" in d["errors"] or slot in d["errors"]:
                    kinds[slot]["invalid"] += 1
                else:
                    kinds[slot][d[slot]["kind"]] += 1
            if packet["kind"] == "forward":
                card = next(c for c in view["cards"] if c["card"] == packet["card"])
                counts["to_owner"] += packet["to"] == card["owner"]
                counts["revisited"] += packet["to"] in card["visited"]
                counts["already_open"] += card["opened"]
            if work["kind"] == "snap":
                piece = next(row[1] for row in view["held"] if row[0] == work["source"])
                attempted[frame["step"], actor] = (classify(view, work), piece)
        for e in frame["completed"]:
            key = e["step"], e["actor"]
            if e["slot"] != "work" or key not in attempted:
                continue
            category, piece = attempted.pop(key)
            snaps[category][e["status"]] += 1
            if e["status"] == "failed":
                failed.add(piece)
            elif e["status"] == "ok" and piece in failed:
                recovered.add(piece)
    counts.update(
        unfinished_snap=len(attempted),
        source_pieces_failed=len(failed),
        later_snapped_as_source=len(recovered),
    )
    return {"counts": counts, "slots": dict(kinds), "snaps": dict(snaps)}


def games(path, expected):
    """Aggregate only sealed games with verified reports. No between-cell comparisons."""
    report = collect(path, expected=expected, verify=True)
    require(not report["missing"], "incomplete evidence")
    manifest, root = load(path, expected)
    rows = {(row["block"], row["cell"]): row for row in report["rows"]}
    totals = Counter()
    grouped = {"slots": defaultdict(Counter), "snaps": defaultdict(Counter)}
    for block in manifest["blocks"]:
        for game in block["games"]:
            cell, index = game["cell"], block["block"]
            if cell == "uniform":
                continue
            row = rows[index, cell]
            header = {
                "register": root, "block": index, "cell": cell, "controller": manifest["controller"],
                "puzzle": block["puzzle"], "rules": dict(seed=block["game_seed"], **manifest["rules"]),
                "model": manifest["model"], "workers": manifest["workers"],
            }
            with Journal(path / f"{index}-{cell}.sqlite", header, read_only=True) as journal:
                journal.verify(row["seal"])
                data = game_counts(journal)
            totals.update(data["counts"])
            totals["games"] += 1
            totals.update({k: row[k] for k in ("solved", "placed", "delivered", "actionable", "input_tokens", "output_tokens")})
            for part, groups in grouped.items():
                for label, counts in data[part].items():
                    groups[label].update(counts)
    return {"register": root, "phase": manifest["phase"], "counts": totals, **grouped}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(required=True, dest="command")
    sub.add_parser("stations").add_argument("path", type=Path)
    run = sub.add_parser("games")
    run.add_argument("path", type=Path)
    run.add_argument("--expected", required=True)
    args = cli.parse_args()
    result = stations(args.path) if args.command == "stations" else games(args.path, args.expected)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
