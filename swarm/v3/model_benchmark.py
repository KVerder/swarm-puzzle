"""Development-only context, timing and exact-action repeatability gates.

Run independently with client width equal to the server's configured slots.
Use the same 45-piece development fixture, IDs and seed across widths. No
automatic fallback after a transport error. Keep partial evidence on disk.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import chain, pairwise
from pathlib import Path
from random import Random
from statistics import median

import networkx as nx

from .actions import resolve, validate
from .engine import Game, settings
from .keys import canonical, derive
from .model import InputTooLong, LocalModel, ModelError, _file_sha, _loads, compact, sha
from .model_stations import model_args, write_line
from .motion import INSPECT_US, PICKUP_US, RELEASE_US, TEST_US
from .puzzle import Puzzle
from .receipts import validate_receipt

CONTEXT = 32768
INPUT_LIMIT = 30720
ROUND_PROBES = {"unicode", "escaping", "quotes", "remote_readings"}


def _step(game, special):
    orders = {a: special.get(a, {"work": {"kind": "idle"}}) for a in game.views()}
    result = game.advance(orders)
    if any(r["errors"] for r in result["decisions"]):
        raise ValueError("Invalid benchmark setup action")


def _crowded(game, actor):
    peers = game.views()[actor]["neighbours"]
    text = ("I've got some spare pieces. Are you available? " * 5)[:200]
    row = {"work": {"kind": "idle"}, "packet": {"kind": "text", "to": actor, "text": text}}
    for _ in range(2):
        _step(game, {i: row for i in peers})
    v = game.views()
    arrivals = {
        i: {**row, "work": {"kind": "give", "piece": v[i]["groups"][0][0], "to": actor}} for i in peers
    }
    _step(game, {**arrivals, actor: {"work": {"kind": "browse", "page": 0}, "note": text * 2}})
    return game.views()[actor]


def _midgame(game):
    """Plan a true join and a visible failed test in an offline development game."""
    p = game.p
    pairs = [i for i, j in enumerate(p.mate) if min(p.owner[p.shard[i]], p.owner[p.shard[j]]) >= 0]
    x = Random(derive(game.seed, "join")).choice(pairs)
    y = p.mate[x]
    u, v = p.shard[x], p.shard[y]
    actor = p.owner[v]
    g = nx.Graph(dict(enumerate(game.edges)))
    path = nx.shortest_path(g, p.owner[u], actor)
    for a, b in pairwise(path):
        _step(game, {a: {"work": {"kind": "give", "piece": u, "to": b}}})
    _step(game, {actor: {"work": {"kind": "join", "source": x, "target": y}}})
    joined = game.views()[actor]
    _step(game, {actor: {"work": {"kind": "split", "piece": u}}})
    x, y = next((f, t) for f, *_ in joined["held"] for t, *_ in joined["public"] if p.mate[f] != t)
    _step(game, {actor: {"work": {"kind": "snap", "source": x, "target": y}}})
    peers = joined["neighbours"]
    for j, b in enumerate(peers[:3]):
        orders = {actor: {"work": {"kind": "idle"}, "packet": {"kind": "request_piece", "to": b}}}
        if j == 2:
            orders.update(
                {
                    i: {"work": {"kind": "idle"}, "packet": {"kind": "request_piece", "to": actor}}
                    for i in peers
                }
            )
        _step(game, orders)
    many = game.views()[actor]
    if not many["failed"] or len(many["requests"]) != 9:
        raise ValueError("Expected failure evidence and nine active requests")
    return joined, many


def _late(game):
    # Setup code may use the evaluator's mate map. Only projected views cross
    # into the harness. Leave at least one shard loose through round 23.
    for _ in range(23):
        orders = {}
        for actor, v in game.views().items():
            targets = {row[0] for row in v["public"]}
            if game.total - game.placed - len(orders) > 1:
                for x, *_ in v["held"]:
                    if game.p.mate[x] in targets:
                        orders[actor] = {"work": {"kind": "snap", "source": x, "target": game.p.mate[x]}}
                        break
        _step(game, orders)
    views = game.views()
    if not any(not v["held"] for v in views.values()):
        raise ValueError("Development trace lacks an empty bench")
    ordered = sorted(views.values(), key=lambda v: len(v["held"]), reverse=True)
    # Reserve a slot even when exactly one player has an empty bench.
    return ordered[:11] + [ordered[-1]]


def fixtures(puzzle, seed):
    """Four distinct warmups, then 12 openings, midgame, crowded and late views each."""
    if puzzle.n != 45:
        raise ValueError("Use one full development puzzle")
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("Expected a nonnegative 63-bit seed")

    def fresh(index, degree=6):
        graph = nx.random_regular_graph(degree, 14, seed=derive(seed, "profile-graph", index))
        return Game(puzzle, graph, settings(derive(seed, "profile-game", index)))

    warm = list(fresh("warm").views().values())[:4]
    opening = list(fresh("opening", 4).views().values())[:12]
    mid = list(chain.from_iterable(_midgame(fresh(f"mid-{i}")) for i in range(6)))
    crowded = [_crowded(fresh(f"dense-{i}"), i) for i in range(12)]
    views = opening + mid + crowded + _late(fresh("late"))
    if len({sha(compact(v)) for v in warm + views}) != 52:
        raise ValueError("Duplicate benchmark views")
    return warm, views


def stress(text):
    """Deliberately oversized combination of independent round-based maxima.

    This is a serialization exercise, not a physically reachable game state.
    Per-call preflight is still mandatory, including for physical timelines.
    """
    if len(text) != 200:
        raise ValueError("Expected a full text field")
    peers = list(range(7, 13))
    cards = [
        {"card": i, "piece": i, "owner": i % 14, "opened": True, "visited": list(range(14))}
        for i in range(3, 45)
    ]
    groups = [[p] for p in range(3, 45)]
    held = [[f, 3 + f % 42, 11111, 12345, 1111, 1234] for f in range(330)]
    board = [[f, f % 3, 12345, 12345, 1234, 1234] for f in range(330, 360)]
    directions = [(i, 13) for i in peers] + [(13, i) for i in peers[:3]]
    requests = [
        {"from": a, "to": b, "request": sha(compact([a, b]))[:24], "expires": 24, "piece": None}
        for a, b in directions
    ]
    inbox = [{"from": a, "kind": "text", "text": text} for a in peers]
    inbox.extend(
        {"from": a, "kind": "received", "pieces": list(range(3 + j, 45, 6))} for j, a in enumerate(peers)
    )
    inbox.append({"kind": "sent", "packet": {"kind": "text", "to": peers[0], "text": text}})
    return {
        "actor": 13,
        "step": 24,
        "clock": "rounds",
        "now": 23,
        "deadline": 24,
        "remaining": 1,
        "total": 42,
        "placed": 0,
        "attached": [0, 1, 2],
        "neighbours": peers,
        "channel": "full",
        "can_send": True,
        "held": held,
        "public": board,
        "groups": groups,
        "cards": cards,
        "note": text * 2,
        "requests": requests,
        "failed": [[i, i + 100] for i in range(23)],
        "inspected": [[i, i + 150, 1000] for i in range(23)],
        "confirmed": [[200 + i, 250 + i] for i in range(23)],
        "inbox": inbox,
        "pages": 36,
        "selected_page": 23,
        "reserved": [],
        "readings": [],
        "history": [inbox[i % 6] for i in range(8)],
    }


def timed_stress(text):
    """Independent table ceilings for a 120-second timeline, combined synthetically.

    The failed-test ceiling ignores travel and the inspection ceiling allows
    no other work. Neither can coexist with 42 confirmed pairs in a real run.
    """
    view = stress(text)
    horizon_us = 120_000_000
    failures = (horizon_us - 1) // (PICKUP_US + TEST_US + RELEASE_US)
    inspections = (horizon_us - 1) // INSPECT_US
    texts = view["inbox"][:6]
    view.update(
        clock="seconds",
        now=119.95,
        deadline=120,
        remaining=0.05,
        step=1200,
        failed=[[i, i + 100] for i in range(failures)],
        inspected=[[100 + i // 30, 330 + i % 30, 1000] for i in range(inspections)],
        confirmed=[[200 + i, 250 + i] for i in range(42)],
        inbox=texts + texts[:2],
        pages=231,
    )
    x, y = view["failed"][-1]
    work, _, _, reasons = resolve(
        view,
        {
            "work": {"kind": "join", "source": x, "target": y},
            "packet": {"kind": "text", "to": 7, "text": " "},
            "note": "\n",
        },
    )
    view["inbox_archive"] = {
        "count": 240,
        "first_page": 200,
        "first_offset": 2,
        "last_page": 230,
        "work_result": {**work, "status": "ok"},
        "invalid": {"kind": "invalid", "slots": list(reasons), "reasons": reasons},
    }
    for request in view["requests"]:
        request["expires"] = 125.95
    return view


def _check_capacity_report(report):
    if (
        type(report) is not dict
        or set(report) != ROUND_PROBES | {"timed_paging"}
        or any(type(n) is not int or n <= 0 for n in report.values())
        or any(report[k] > INPUT_LIMIT for k in ROUND_PROBES)
    ):
        raise ValueError("Incomplete or invalid capacity gate")


def capacity(model):
    context = model.identity["context"]
    if type(context) is not int or context != CONTEXT:
        raise ModelError("Qualification requires 32,768 tokens per slot")
    model.check_capacity(INPUT_LIMIT)
    try:
        model.check_capacity(INPUT_LIMIT + 1)
    except InputTooLong as error:
        if error.limit != INPUT_LIMIT or error.count != INPUT_LIMIT + 1:
            raise
    else:
        raise ModelError("Exceeded the input limit")
    probes = {"unicode": "\U0010fffd" * 200, "escaping": "<s>" * 66 + "<>", "quotes": '\\"' * 100}
    tokens = {
        label: model.prepare(stress(text), i)["input_tokens"]
        for i, (label, text) in enumerate(probes.items())
    }
    remote = stress(probes["unicode"])
    remote["readings"] = [[face, piece, lo, per] for face, piece, lo, _, per, _ in remote["held"]]
    remote.update(held=[], groups=[], reserved=[row[0] for row in remote["public"][:13]])
    tokens["remote_readings"] = model.prepare(remote, 3)["input_tokens"]
    # Diagnostic only. Preserve the exact overage and propagate every service
    # or configuration failure. No probe is ever submitted for generation.
    try:
        tokens["timed_paging"] = model.prepare(timed_stress(probes["unicode"]), 4)["input_tokens"]
    except InputTooLong as error:
        if error.limit != INPUT_LIMIT or error.count <= INPUT_LIMIT:
            raise
        tokens["timed_paging"] = error.count
    _check_capacity_report(tokens)
    return tokens


def _server_peak_kib(server):
    # Linux VmHWM is peak RSS over the server lifetime. Launch a fresh server
    # per width. No inference PID is guessed if multiple binaries match.
    found = []
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if (entry / "exe").resolve(strict=True) == server:
                line = next(
                    x for x in (entry / "status").read_text().splitlines() if x.startswith("VmHWM:")
                )
                found.append(int(line.split()[1]))
        except (OSError, StopIteration):
            continue
    return found[0] if len(found) == 1 else None


def _call(model, prepared, queued):
    start = time.monotonic()
    result = model.infer(prepared)
    return {"result": result, "client_queue_s": start - queued, "inference_s": time.monotonic() - start}


def _width(identity):
    width = identity.get("slots") if isinstance(identity, dict) else None
    if type(width) is not int or width not in (1, 2, 4):
        raise ValueError("Expected 1, 2 or 4 slots")
    return width


def _seconds(value, *, allow_zero=False):
    # Client timestamps come from Python's monotonic nanosecond clock. A
    # positive sub-nanosecond HTTP request or pass cannot be a measurement.
    minimum = 0 if allow_zero else 1e-9
    return type(value) in (int, float) and minimum <= value < 2**63 / 1e9


def _call_timing(row):
    queue, duration = row["client_queue_s"], row["inference_s"]
    completion = row["result"]["metrics"]["elapsed_s"]
    if (
        not _seconds(queue, allow_zero=True)
        or not _seconds(duration)
        or not _seconds(completion)
        or completion > duration
    ):
        raise ValueError("Invalid benchmark call timing")
    return queue, duration


def _check_pass(end, turn, width, timings):
    elapsed, setup, rss = end["elapsed_s"], end["preflight_s"], end["peak_rss_kib"]
    if (
        type(end["turn"]) is not int
        or end["turn"] != turn
        or not _seconds(elapsed)
        or not _seconds(setup)
        or (rss is not None and (type(rss) is not int or rss <= 0))
    ):
        raise ValueError("Invalid benchmark pass record")
    # All jobs were submitted after preflight. Even with perfect overlap
    # each worker has at most this much wall time to serve its calls.
    available = elapsed - setup
    if (
        any(queue + duration > available for queue, duration in timings)
        or sum(duration for _, duration in timings) > available * width
    ):
        raise ValueError("Benchmark pass shorter than recorded work")


def benchmark(model, seed, puzzle, output):
    width = _width(model.identity)
    warm, views = fixtures(puzzle, seed)
    with Path(output).open("x", encoding="utf-8") as stream:
        write_line(
            stream,
            {
                "identity": model.identity,
                "seed": seed,
                "puzzle": puzzle.to_dict(),
                "benchmark_sha256": _file_sha(Path(__file__)),
            },
        )
        write_line(stream, {"capacity": capacity(model)})
        with ThreadPoolExecutor(width) as executor:
            for turn in range(4):
                batch = views if turn else warm
                indices = list(range(len(batch)))
                Random(derive(seed, "benchmark-order", turn)).shuffle(indices)
                start = time.monotonic()
                # Mirror all-or-nothing preflight of a game decision batch.
                inputs = {
                    i: model.prepare(batch[i], derive(seed, "benchmark", bool(turn), i)) for i in indices
                }
                ready = time.monotonic()
                futures = {executor.submit(_call, model, inputs[i], time.monotonic()): i for i in indices}
                timings = []
                try:
                    for job in as_completed(futures):
                        row = {"turn": turn, "index": futures[job], **job.result()}
                        write_line(stream, row)
                        timings.append(_call_timing(row))
                except BaseException:
                    for job in futures:
                        job.cancel()
                    raise
                end = {
                    "turn": turn,
                    "elapsed_s": time.monotonic() - start,
                    "preflight_s": ready - start,
                    "peak_rss_kib": _server_peak_kib(model.server),
                }
                write_line(stream, end)
                _check_pass(end, turn, width, timings)
    return _load(output)[0]


def _distribution(values):
    return {
        "median": median(values),
        "p95": sorted(values)[math.ceil(len(values) * 0.95) - 1],
        "maximum": max(values),
    }


def _agreement(a, b):
    return sum(x is not None and x == y for x, y in zip(a, b, strict=True))


def _record(stream, *fields):
    row = _loads(stream.readline())
    if set(row) != set(fields):
        raise ValueError("Invalid benchmark record fields")
    return row


def _load(path):
    with Path(path).open(encoding="utf-8") as f:
        header = _record(f, "identity", "seed", "puzzle", "benchmark_sha256")
        if header["benchmark_sha256"] != _file_sha(Path(__file__)):
            raise ValueError("Changed benchmark version")
        identity = header["identity"]
        width = _width(identity)
        if type(identity.get("context")) is not int or identity["context"] != CONTEXT:
            raise ValueError("Qualification requires 32,768 tokens per slot")
        puzzle = Puzzle.from_dict(header["puzzle"])
        capacity_report = _record(f, "capacity")["capacity"]
        _check_capacity_report(capacity_report)
        warm, views = fixtures(puzzle, header["seed"])
        prompts = {}
        choices, durations, queues, rates = [], [], [], []
        inputs, outputs, memory, preflight = [], [], [], []
        for turn in range(4):
            batch = views if turn else warm
            actions = {}
            timings = []
            for _ in batch:
                row = _record(f, "index", "turn", "result", "inference_s", "client_queue_s")
                i = row["index"]
                if (
                    type(i) is not int
                    or not 0 <= i < len(batch)
                    or i in actions
                    or type(row["turn"]) is not int
                    or row["turn"] != turn
                ):
                    raise ValueError("Missing or duplicated benchmark row")
                result = row["result"]
                seed = derive(header["seed"], "benchmark", bool(turn), i)
                validate_receipt(batch[i], seed, identity, result)
                timings.append(_call_timing(row))
                metrics = result["metrics"]
                fingerprint = (metrics["request_sha256"], metrics["rendered_sha256"])
                if prompts.setdefault((bool(turn), i), fingerprint) != fingerprint:
                    raise ValueError("Benchmark input changed between passes")
                work, packet, _, errors = validate(batch[i], result["reply"])
                actions[i] = None if errors else (work, packet)
                if turn:
                    durations.append(row["inference_s"])
                    queues.append(row["client_queue_s"])
                    inputs.append(metrics["input_tokens"])
                    outputs.append(metrics["output_tokens"])
            end = _record(f, "turn", "elapsed_s", "preflight_s", "peak_rss_kib")
            _check_pass(end, turn, width, timings)
            if turn:
                choices.append([actions[j] for j in range(len(batch))])
                memory.append(end["peak_rss_kib"])
                preflight.append(end["preflight_s"])
                rates.append(len(batch) / end["elapsed_s"])
        if f.read():
            raise ValueError("Trailing benchmark records")
    repeats = sum(_agreement(choices[0], v) for v in choices[1:])
    report = {
        "identity": identity,
        "width": width,
        "seed": header["seed"],
        "puzzle": header["puzzle"]["digest"],
        "grid": puzzle.grid_digest,
        "prompts_sha256": sha(compact([prompts[k] for k in sorted(prompts)])),
        "per_second": median(rates),
        "pass_rates": rates,
        "preflight_s": preflight,
        "peak_rss_kib": memory,
        "client_queue_s": _distribution(queues),
        "inference_s": _distribution(durations),
        "input_tokens": _distribution(inputs),
        "output_tokens": _distribution(outputs),
        "capacity": capacity_report,
        "timed_paging_fits": capacity_report["timed_paging"] <= INPUT_LIMIT,
        "invalid": sum(x is None for x in chain.from_iterable(choices)),
        "repeat_matches": repeats,
    }
    return report, choices[0]


def compare(paths):
    """Compare on the same views, candidate prompts and controller identity."""
    profiles = sorted((_load(path) for path in paths), key=lambda p: p[0]["width"])
    widths = [report["width"] for report, _ in profiles]
    if not widths or widths[0] != 1 or len(set(widths)) != len(widths) or set(widths) - {1, 2, 4}:
        raise ValueError("Use distinct supported widths including width one")
    reference, first = profiles[0]

    def contract(report):
        identity = {k: v for k, v in report["identity"].items() if k != "slots"}
        return canonical(
            [identity, report["seed"], report["puzzle"], report["capacity"], report["prompts_sha256"]]
        )

    stable_reference = reference["repeat_matches"] >= 92 and _agreement(first, first) >= 46
    passed = []
    for report, actions in profiles:
        if contract(report) != contract(reference):
            raise ValueError("Benchmark profiles differ beyond width")
        matches = _agreement(first, actions)
        report["width_one_matches"] = matches
        report["passed"] = stable_reference and matches >= 46 and report["repeat_matches"] >= 92
        if report["passed"]:
            passed.append(report)
    fastest = max((p["per_second"] for p in passed), default=0)
    selected = next((p for p in passed if p["per_second"] >= 0.95 * fastest), {})
    return {
        "passed": bool(passed),
        "stable_reference": stable_reference,
        "width": selected.get("width"),
        "identity": selected.get("identity"),
        "seed": reference["seed"],
        "profiles": [p for p, _ in profiles],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="cmd")
    run = sub.add_parser("run")
    model_args(run)
    run.add_argument("--puzzle", type=Path, required=True)
    sub.add_parser("compare").add_argument("profiles", nargs="+", type=Path)
    args = parser.parse_args()
    if args.cmd == "run":
        model = LocalModel(args.url, args.weights, args.server, args.timeout)
        report = benchmark(
            model, args.seed, Puzzle.from_dict(_loads(args.puzzle.read_text())), args.output
        )
    else:
        report = compare(args.profiles)
    print(json.dumps(report, indent=2))
    return 0 if report.get("passed", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
