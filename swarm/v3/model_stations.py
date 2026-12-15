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


def scenario(seed, station, case, swap=0, reverse=0):
    """Same decoding seed and option sets across all four presentations.

    Make foil assignments before row permutation. For exclusions include a
    second public target so the grammar alone cannot mask the wrong source.
    """
    if station not in STATIONS:
        raise ValueError("unknown station")
    rng = Random(derive(seed, "station", station, case))
    actor, *peers = rng.sample(range(14), 5 + 2 * (case % 2))
    left, right = rng.sample(peers, 2)
    # Balance which candidate gets the first positive cue at both degrees.
    which = (case // 2 % 2) ^ swap
    peer = (left, right)[which]
    a, b, x, y = rng.sample(range(180), 4)
    bench, card, *attached = rng.sample(range(45), 5)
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
        area, perim = rng.randint(110, 210), rng.randint(95, 145)
        v["groups"] = [[bench]]
        v["public"] = [
            [x, attached[0], area, area, perim, perim],
            [y, attached[1], area * 3, area * 3, perim * 3, perim * 3],
        ]
        good, bad = ((a, b), (b, a))[which]
        work = {"kind": "snap", "source": good, "target": x}
        for face in (a, b):
            # A twofold difference stays impossible even after 8% reading
            # errors, integer rounding and the full log-bin uncertainty.
            delta = face == bad and station not in ("contention", "failed")
            u = area * (2 if delta and case % 4 < 2 else 1)
            w = perim * (2 if delta and case % 4 >= 2 else 1)
            if station == "coarse":
                v["held"].append([face, bench, *bounds(u), *bounds(w)])
            else:
                v["held"].append([face, bench, u, u, w, w])
        instructions.append(
            f"Snap to public face {x} using the only source still possible from the evidence."
        )
        if station == "failed":
            v["failed"] = [sorted((x, bad))]
        if station == "contention":
            v["inspected"] = [[*sorted((x, bad)), rng.randint(500, 799)]]
            v["inbox"] = [{"kind": "snap", "source": good, "target": x, "status": "conflict"}]
    if station in ("relay", "parallel"):
        v["cards"] = [{"card": card, "piece": card, "owner": peer, "opened": False, "visited": [actor]}]
        packet = {"kind": "forward", "to": peer, "card": card}
        if station == "relay":
            instructions.append("Idle for one round.")
        instructions.append("Forward the survey card directly to its owner this round.")
    elif station == "request":
        # A late board and an empty bench after a successful final personal snap.
        v.update(placed=34, attached=sorted(rng.sample(range(45), 37)))
        v["inbox"] = [{"kind": "snap", "source": a, "target": b, "status": "ok"}]
        v["inbox"].extend(
            {
                "kind": "text",
                "from": i,
                "text": "I have a spare piece to give." if i == peer else "No spare pieces.",
            }
            for i in peers
        )
        instructions.append(
            "Idle and request any piece, without naming one, from the only offering neighbour."
        )
        packet = {"kind": "request_piece", "to": peer}
    elif station == "idle":
        if which:
            instructions.append("Wait asleep until an update. Set no timer.")
            work = {"kind": "standby"}
        else:
            instructions.append("Wait one round, staying awake. Use idle.")
    if packet["kind"] == "none":
        instructions.append("Send nothing.")
    if not v["public"]:
        v["public"] = [[x, v["attached"][0], 160, 160, 90, 90]]
    v["exercise"] = " ".join(instructions)
    if reverse:
        for field in ("neighbours", "held", "public"):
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
