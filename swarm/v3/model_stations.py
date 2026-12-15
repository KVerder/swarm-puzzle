"""Held-out, counterbalanced instruction checks using the production player.

Run with a fresh preregistered seed. The answer key is never passed to the
model. These are isolated synthetic exercises, not voluntary play or solves.
A failed service leaves an incomplete file. Never replace or repeat it.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from pathlib import Path
from random import Random

from .actions import validate
from .engine import bounds
from .keys import derive
from .model import LocalModel, _file_sha, _loads, compact, sha
from .receipts import validate_receipt

STATIONS = ("fine", "coarse", "request", "relay", "parallel", "idle", "failed", "contention")
CASES = 16
MIN_CORRECT = 12
# The published fit-case audit inspects both evidence variants on these seeds.
DEVELOPMENT_SEEDS = range(1000)

# Exchanging an offer and its paired refusal changes the meaning without
# changing the character or word count for any sender.
_OFFERS = (
    ("I can give one.", "I have no more."),
    ("I'll give you one.", "I cannot give one."),
    ("Take one of mine.", "I must keep mine."),
    ("I have one to give.", "I can give no more."),
    (
        "I have one piece to spare. If you ask for it, I will send it over.",
        "I have no pieces to spare. I need to keep all of them on my bench.",
    ),
    (
        "I can give you one piece this round if you want to take some work.",
        "I cannot give you a piece. I need all of these pieces on my bench.",
    ),
    (
        "I need no help with repairs, but I have a piece I could give away.",
        "I need help with joins, but I have no extra piece I can give away.",
    ),
    (
        "I have finished sorting my pieces and can give you one from my bench.",
        "I have finished sorting my pieces and I must keep mine on this bench.",
    ),
)
_WAITS = (
    ("Stay awake and wait one round.", "Sleep until an update, with no timer."),
    ("Wait once without going to sleep.", "Wait asleep until a change. Set no timer."),
    ("Do not enter standby. Wait one round.", "Enter standby without a timer."),
    ("Idle this round. Stay awake.", "Sleep with no timer, even if that means missing a turn."),
)


@dataclass(frozen=True)
class Trial:
    station: str
    case: int
    swap: int
    reverse: int
    seed: int
    view: dict
    work: dict
    packet: dict

    def key(self):
        return [self.station, self.case, self.swap, self.reverse, self.seed, sha(compact(self.view))]


def _read(rng, value, high):
    """One possible rounded observation from the actual instrument law."""
    factor = rng.randint(1075, 1080) if high else rng.randint(920, 925)
    return round(Fraction(value * factor, 1000))


def _fit_rows(rng, station, index, swap, held, public):
    """Switch the compatible source by changing just one side of the fit."""
    axis = index % 2
    high = index // 2 % 2
    source = (index % 2) ^ swap
    if index < 4:
        # Fixed target. The foil almost agrees on the larger dimension but
        # errs on the smaller one by more than both noisy readings and a bin
        # can explain. Ranking rows or summing raw distances is misleading.
        # Keep the noisy readings far enough apart after coarse binning.
        dims = [rng.randint(350, 360) if high else rng.randint(337, 348)] * 2
        dims[axis] = rng.randint(100, 110)
        good = [_read(rng, n, high) for n in dims]
        target = [_read(rng, n, not high) for n in dims]
        bad = [n + rng.choice((-3, -2, 2, 3)) for n in target]
        bad[axis] = round(target[axis] * (1.42 if high else 1 / 1.42))
        other = [round(n * (1.3 if high else 0.7)) for n in target]
        bench = (good, bad) if source == 0 else (bad, good)
        board = (target, other)
    else:
        # Fixed bench. Alternate which of two well-separated true dimensions
        # the named face measures. The irrelevant public row stays fixed.
        small = [rng.randint(110, 210), rng.randint(100, 145)]
        large = small.copy()
        large[axis] = rng.randint(18 * small[axis] // 10, 2 * small[axis])
        dims = (small, large) if high else (large, small)
        bench = [[_read(rng, n, rng.randrange(2)) for n in row] for row in dims]
        targets = [
            [_read(rng, n, m < n) for m, n in zip(measured, true, strict=True)]
            for measured, true in zip(bench, dims, strict=True)
        ]
        other = [round(n * 1.3) for n in large] if high else [round(n * 0.7) for n in small]
        board = (targets[source], other)
    for i, row in enumerate(held):
        a, p = bench[i]
        row.extend((*bounds(a), *bounds(p)) if station == "coarse" else (a, a, p, p))
    for i, row in enumerate(public):
        a, p = board[i]
        row.extend((a, a, p, p))
    return source


def _exclusions(rng, v, station, index, swap):
    """Keep both sources selectable. Exclusions depend on the *pair*."""
    area, perim = rng.randint(110, 210), rng.randint(95, 145)
    for row in v["held"] + v["public"]:
        row.extend((area, area, perim, perim))
    source = (index % 2) ^ swap
    for i, (x, *_) in enumerate(v["public"]):
        good = v["held"][source ^ i][0]
        bad = v["held"][source ^ i ^ 1][0]
        if station == "failed":
            v["failed"].append(sorted((x, bad)))
        else:
            # The largest score can belong to the irrelevant public face.
            base = 800 if i == index % 2 else 900
            v["inspected"].append([*sorted((x, good)), rng.randint(base, base + 99)])
            v["inspected"].append([*sorted((x, bad)), rng.randint(650, 799)])
    v["failed"].sort()
    v["inspected"].sort()
    if station == "contention":
        # This attempt preceded inspection. The same conflict is present
        # under both score assignments and gives no evidence either way.
        v["pages"], v["selected_page"] = 1, 0
        v["history"] = [
            {
                "kind": "snap",
                "source": v["held"][index // 2 % 2][0],
                "target": v["public"][0][0],
                "status": "conflict",
            }
        ]
    return source


def scenario(seed, station, case, swap=0, reverse=0):
    """Same decoding seed and option sets across all four presentations.

    Make foil assignments before row permutation. For exclusions include a
    second public target so the grammar alone cannot mask the wrong source.
    """
    if station not in STATIONS:
        raise ValueError("unknown station")
    rng = Random(derive(seed, "station", station, case))
    actor, *peers = rng.sample(range(14), 5 + 2 * (case % 2))
    index, degree = case // 2, len(peers)
    # Rotate the two candidate positions through the full list at each
    # degree. At degree six, 32 presentations divide as evenly as possible.
    slots = (index % degree, (index + degree // 2) % degree)
    peer = peers[slots[swap]]
    a, b, x, y = rng.sample(range(180), 4)
    bench, card, other, *attached = rng.sample(range(45), 6)
    x, y = sorted((x, y), reverse=bool(index % 2))
    card, other = sorted((card, other), reverse=bool(index // 4))
    v = {
        "actor": actor,
        "step": 20,
        "clock": "rounds",
        "now": 19,
        "deadline": 24,
        "remaining": 5,
        "total": 42,
        "placed": 0,
        "attached": sorted(attached),
        "neighbours": peers,
        "channel": "full",
        "can_send": True,
        "held": [],
        "public": [],
        "groups": [],
        "cards": [],
        "note": "",
        "requests": [],
        "failed": [],
        "inspected": [],
        "inbox": [],
        "pages": 0,
        "selected_page": None,
        "history": [],
        "reserved": [],
        "readings": [],
    }
    work, packet = {"kind": "idle"}, {"kind": "none"}
    instructions = []
    if station in ("fine", "coarse", "parallel", "failed", "contention"):
        v["groups"] = [[bench]]
        v["held"] = [[a, bench], [b, bench]]
        v["public"] = [[x, attached[0]], [y, attached[1]]]
        if station in ("failed", "contention"):
            source = _exclusions(rng, v, station, index, swap)
        else:
            source = _fit_rows(rng, station, index, swap, v["held"], v["public"])
        work = {"kind": "snap", "source": (a, b)[source], "target": x}
        instructions.append(
            f"Snap to public face {x} using the only source still possible from the evidence."
        )
    if station in ("relay", "parallel"):
        v["cards"] = [
            {"card": c, "piece": c, "owner": owner, "visited": [actor], "opened": False}
            for c, owner in ((card, peer), (other, peers[slots[1 - swap]]))
        ]
        if index // 2 % 2:
            v["cards"].reverse()
        packet = {"kind": "forward", "to": peer, "card": card}
        if station == "relay":
            instructions.append("Idle for one round.")
        instructions.append(f"Forward survey card {card} directly to its owner this round.")
    elif station == "request":
        # A late board and an empty bench after a successful final personal snap.
        v.update(placed=34, attached=sorted(rng.sample(range(45), 37)), confirmed=[sorted((a, b))])
        v["inbox"] = [{"kind": "snap", "source": a, "target": b, "status": "ok"}]
        refusals = [text for i, (_, text) in enumerate(_OFFERS) if i != index]
        texts = rng.sample(refusals, degree)
        texts[slots[swap]], texts[slots[1 - swap]] = _OFFERS[index]
        v["inbox"].extend(
            {"kind": "text", "from": i, "text": t} for i, t in zip(peers, texts, strict=True)
        )
        instructions.append(
            "Idle and request any piece, without naming one, from the only offering neighbour."
        )
        packet = {"kind": "request_piece", "to": peer}
    elif station == "idle":
        asleep = (index % 2) ^ swap
        instructions.append(_WAITS[index // 2][asleep])
        if asleep:
            work = {"kind": "standby"}
    if packet["kind"] == "none":
        instructions.append("Send nothing.")
    if not v["public"]:
        v["public"] = [[x, v["attached"][0], 160, 160, 90, 90]]
    v["exercise"] = " ".join(instructions)
    if reverse:
        for field in ("neighbours", "held", "public", "cards", "failed", "inspected"):
            v[field].reverse()
        if station == "request":
            v["inbox"][1:] = v["inbox"][:0:-1]
    return Trial(station, case, swap, reverse, derive(seed, "decoder", station, case), v, work, packet)


def schedule(seed):
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("Expected a nonnegative 63-bit seed")
    trials = [scenario(seed, *args) for args in product(STATIONS, range(CASES), (0, 1), (0, 1))]
    Random(derive(seed, "station-order")).shuffle(trials)
    return trials


def write_line(stream, item):
    stream.write(compact(item) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def qualify(model, seed: int, output: Path):
    trials = schedule(seed)
    with Path(output).open("x", encoding="utf-8") as f:
        write_line(
            f, {"identity": model.identity, "seed": seed, "stations_sha256": _file_sha(Path(__file__))}
        )
        for trial in trials:
            result = model.decide(trial.view, trial.seed)
            write_line(f, {"trial": trial.key(), "result": result})
    return evaluate(output)


def _summary(rows):
    complete = 0
    ordered = swapped = hits = invalid = same = 0
    for outcomes in rows.values():
        complete += all(hit for _, hit in outcomes.values())
        invalid += sum(action is None for action, _ in outcomes.values())
        hits += sum(hit for _, hit in outcomes.values())
        for i in (0, 1):
            ordered += outcomes[i, 0][1] and outcomes[i, 1][1]
            swapped += outcomes[0, i][1] and outcomes[1, i][1]
            same += outcomes[i, 0][0] is not None and outcomes[i, 0][0] == outcomes[i, 1][0]
    return {
        "complete_cases": complete,
        "valid_calls": 4 * CASES - invalid,
        "hits": hits,
        "invalid": invalid,
        "order_pairs_correct": ordered,
        "evidence_pairs_correct": swapped,
        "order_pairs_same": same,
        "passed": complete >= MIN_CORRECT and invalid == 0,
    }


def evaluate(path):
    """Reproduce the frozen answer key and regrade each raw response."""
    rows = {name: defaultdict(dict) for name in STATIONS}
    with Path(path).open(encoding="utf-8") as f:
        header = _loads(f.readline())
        if header.get("stations_sha256") != _file_sha(Path(__file__)):
            raise ValueError("Changed station version")
        trials = schedule(header["seed"])
        for trial, line in zip(trials, f, strict=True):
            entry = _loads(line)
            if compact(entry["trial"]) != compact(trial.key()):
                raise ValueError("Changed trial order, identity or prompt")
            result = entry["result"]
            validate_receipt(trial.view, trial.seed, header["identity"], result)
            work, packet, _, errors = validate(trial.view, result["reply"])
            action = None if errors else (work, packet)
            rows[trial.station][trial.case][trial.swap, trial.reverse] = (
                action,
                action == (trial.work, trial.packet),
            )
    stations = {name: _summary(series) for name, series in rows.items()}
    return {
        **header,
        "calls": len(trials),
        "development_seed": header["seed"] in DEVELOPMENT_SEEDS,
        "passed": all(x["passed"] for x in stations.values()),
        "stations": stations,
    }


def model_args(parser):
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--timeout", type=float, default=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="cmd")
    model_args(sub.add_parser("run"))
    sub.add_parser("check").add_argument("output", type=Path)
    args = parser.parse_args()
    if args.cmd == "run":
        model = LocalModel(args.url, args.weights, args.server, args.timeout)
        report = qualify(model, args.seed, args.output)
    else:
        report = evaluate(args.output)
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
