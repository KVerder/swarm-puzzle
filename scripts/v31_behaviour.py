"""Offline analysis of ambiguity and communication in finished rounds games.

No network labels or per-game outcomes are emitted. The controller never sees
these diagnostics. Replacing a reading with its wider bin holds every other
part of the observation fixed and measures information, not causal behaviour.
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from scripts.v31_diagnostics import _edges
from scripts.v31_frozen_work import compare
from swarm.v3 import register, study
from swarm.v3.actions import resolve
from swarm.v3.engine import bounds
from swarm.v3.journal import Journal
from swarm.v3.register import require


def _local(v, p, counts):
    """Count possible public partners, widening only cards the holder has read."""
    actual = _edges(v)
    candidates = {h for h, piece, *_ in v["held"] if piece in p}
    if not candidates:
        return
    coarse = []
    for row in v["held"]:
        h, piece, a, b, x, y = row
        if h in candidates:
            require(a == b and x == y, "known card has no fine reading")
            row = [h, piece, *bounds(a), *bounds(x)]
        coarse.append(row)
    wider = _edges(dict(v, held=coarse))
    require(actual <= wider, "widening a reading removed a possibility")
    counts["observations_with_card"] += 1
    counts["fewer_pairs"] += len(actual) < len(wider)
    counts["coarse_pairs_for_read_faces"] += sum(h in candidates for _, h in wider)
    counts["fine_pairs_for_read_faces"] += sum(h in candidates for _, h in actual)


def _opportunity(v, mate, work, stats):
    """A local singleton can be a false match when the real partners are absent."""
    if work["kind"] != "snap":
        return
    t, h = work["target"], work["source"]
    if mate[t] == h:
        stats["sibling"] += 1
        return
    held = {row[0] for row in v["held"]}
    public = {row[0] for row in v["public"]}
    category = ("both" if mate[t] in held and mate[h] in public else
                "target_only" if mate[t] in held else
                "source_only" if mate[h] in public else "neither")
    options = _edges(v)
    if (t, h) not in options:
        label = "outside"
    elif sum(t == a or h == b for a, b in options) == 1:
        label = "isolated"
        require(category == "neither", "missed a local sibling in an isolated row")
    else:
        label = "crowded"
    stats[label + "_wrong_" + category] += 1


def _game(journal, puzzle, seed, groups):
    mate = puzzle.mate
    control = compare(journal, seed, mate)
    for name in ("proposals", "positions"):
        groups[name].update(control[name])
    high, tried, tested = set(), set(), set()
    known = defaultdict(set)
    opened = set()
    for f in journal.frames():
        step = f["step"]
        views, responses = journal.views(step), journal.responses(step)
        statuses = {e["actor"]: e["status"] for e in f["completed"] if e["slot"] == "work"}
        arrivals = []
        for d in f["decisions"]:
            a, w = d["actor"], d["work"]
            v = views[a]
            result = responses[a]
            if "metrics" in result:
                groups["tokens"]["input"] += result["metrics"]["input_tokens"]
                groups["tokens"]["output"] += result["metrics"]["output_tokens"]
            for slot, error in resolve(v, result["reply"])[-1].items():
                # No IDs or verbatim player text in public reports.
                reason = re.sub(r"pair \d+,\d+", "pair", error)
                reason = re.sub(r"face \d+", "face", reason)
                groups["errors"][slot + " " + reason] += 1
            _opportunity(v, mate, w, groups["partners_at_proposal"])
            if puzzle.players > 1:
                _local(v, known[a], groups["information"])
            if w["kind"] in ("inspect", "snap", "join"):
                x, y = sorted([w["target"], w["source"]])
                pair = a, x, y
                if w["kind"] == "inspect":
                    score = puzzle.inspect(a, x, y)
                    if score >= 800:
                        require(pair not in high, "repeat inspection")
                        high.add(pair)
                    else:
                        require(mate[x] != y, "false negative exclusion")
                        groups["inspection"]["excluded"] += 1
                elif pair in high:
                    require(pair not in tested, "known fit result retried")
                    tried.add(pair)
                    if statuses[a] != "conflict":
                        tested.add(pair)
            packet = d["packet"]
            if packet["kind"] == "forward":
                card = packet["card"]
                to = packet["to"]
                require(to in v["neighbours"], "non-neighbour forward")
                arrivals.append((to, card))
            for field in ("work", "packet"):
                action = d[field]
                if "to" in action:
                    require(action["to"] in v["neighbours"], "non-neighbour action")
        for to, card in arrivals:
            if puzzle.owner[card] == to:
                opened.add(card)
                known[to].add(card)
        for card in opened:
            holder = f["owners"][card]
            if holder >= 0 and f["cards"][card] == holder:
                known[holder].add(card)
        for event in f["closed"]:
            groups["request_closures"][event["status"]] += 1
    for name, pairs in (("high", high), ("proposed_after_high", tried), ("tested_after_high", tested)):
        groups["inspection"][name] += len(pairs)
        groups["inspection"][name + "_siblings"] += sum(mate[x] == y for _, x, y in pairs)


def audit(path, expected):
    manifest, root = register.load(path, expected)
    require(
        manifest["rules"]["clock"] == "rounds" and manifest["rules"]["delivery"] == "full"
        and manifest["phase"] in ("demo", "solo", "engineering", "pilot"),
        "only completed rounds qualification or demo games with full delivery",
    )
    report = study.collect(path, expected=root, verify=True)
    require(not report["missing"], "incomplete evidence")
    rows = {(r["block"], r["cell"]): r for r in report["rows"] if r["cell"] != "uniform"}
    groups = defaultdict(Counter)
    for b in manifest["blocks"]:
        puzzle = register.read_puzzle(path, b, manifest)
        for assignment in b["games"]:
            block, cell = b["block"], assignment["cell"]
            if cell == "uniform":
                continue
            header = {
                "register": root, "block": block, "cell": cell, "controller": manifest["controller"],
                "puzzle": b["puzzle"], "rules": dict(seed=b["game_seed"], **manifest["rules"]),
                "model": manifest["model"], "workers": manifest["workers"],
            }
            with Journal(path / f"{block}-{cell}.sqlite", header, read_only=True) as journal:
                journal.verify(rows[block, cell]["seal"])
                _game(journal, puzzle, b["game_seed"], groups)
    require(sum(groups["partners_at_proposal"].values()) == groups["proposals"]["n"], "proposal totals")
    require(groups["partners_at_proposal"]["sibling"] == groups["proposals"]["actual"], "sibling totals")
    require(
        groups["inspection"]["high"] + groups["inspection"]["excluded"]
        == sum(r["inspections"] for r in rows.values()), "inspection totals",
    )
    return {"register": root, "games": len(rows), **groups}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--expected", required=True)
    args = cli.parse_args()
    print(json.dumps(audit(args.path, args.expected), sort_keys=True, indent=2))
