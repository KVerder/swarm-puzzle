"""Quantify dispatch time, context use and the availability of physical transfers.

Read sealed qualification journals only. Report pooled totals. Estimate the
extra storage from the compressed response bodies, without SQLite overhead.
"""

import argparse
import json
import math
import zlib
from collections import Counter
from pathlib import Path
from statistics import median

from scripts.v31_gift_probe import available, feasible
from swarm.v3 import model, register
from swarm.v3.actions import resolve
from swarm.v3.journal import Journal
from swarm.v3.model_benchmark import INPUT_LIMIT
from swarm.v3.register import require


def summarize(path, expected, archive):
    m, root = register.load(path, expected)
    require(m["phase"] in ("engineering", "pilot"), "require team qualification")
    report = json.loads(archive.read_bytes())
    require(
        report["register"] == root and report["phase"] == m["phase"] and not report["missing"]
        and report["gate"]["complete"], "require authenticated complete phase",
    )
    receipts = {(r["block"], r["cell"]): r for r in report["rows"]}
    lengths, calls = [], []
    counts = Counter()
    total = Counter()
    for b in m["blocks"]:
        for game in b["games"]:
            block, cell = b["block"], game["cell"]
            row = receipts.pop((block, cell))
            header = {
                "register": root, "block": block, "cell": cell, "controller": "model",
                "puzzle": b["puzzle"], "rules": dict(seed=b["game_seed"], **m["rules"]),
                "model": m["model"], "workers": m["workers"],
            }
            requests = set()
            with Journal(path / f"{block}-{cell}.sqlite", header, read_only=True) as journal:
                journal.verify(row["seal"])
                for frame in journal.frames():
                    step = frame["step"]
                    views = journal.views(step)
                    for a, reply in journal.responses(step).items():
                        v = views[a]
                        metrics = reply["metrics"]
                        lengths.append(metrics["input_tokens"])
                        calls.append(metrics["elapsed_s"])
                        timing = metrics["timings"]
                        require(timing["cache_n"] == 0, "prompt reuse")
                        for key in ("prompt_ms", "predicted_ms"):
                            value = timing[key]
                            require(math.isfinite(value) and value >= 0, "unusable timing")
                            total[key] += value
                        total["compressed_response_bytes"] += len(zlib.compress(model.compact(reply).encode()))
                        for q in feasible(v):
                            require(model.compact(q) in reply["rendered"], "missing request")
                            grammar = json.loads(reply["request_json"])["json_schema"]
                            require(available(q, grammar), "give is missing from grammar")
                            pieces = [p for g in v["groups"] for p in g]
                            selected = pieces[0] if q["piece"] is None else q["piece"]
                            probe = {"work": {"kind": "give", "piece": selected, "to": q["from"]},
                                     "packet": {"kind": "none"}}
                            require(not resolve(v, probe)[-1], "validator blocks legal transfer")
                            requests.add(q["request"])
                            counts["recipient_opportunities"] += 1
                            counts["with_multiple_pieces"] += len(pieces) > 1
                            counts["at_least_two_rounds_left"] += v["remaining"] >= 2
                            proposed = (reply["reply"] or {}).get("work")
                            counts["attempted_gifts"] += isinstance(proposed, dict) and proposed.get("kind") == "give"
            counts["distinct_feasible_requests"] += len(requests)
    require(not receipts and len(calls) == report["gate"]["decisions"], "incomplete receipts")
    require(sum(lengths) == sum(r["input_tokens"] for r in report["rows"]), "token totals disagree")
    return {
        "register": root, "decisions": len(calls), "input_tokens": sum(lengths),
        "median_input": median(lengths), "max_input": max(lengths), "input_limit": INPUT_LIMIT,
        "api_s": sum(calls), "median_api_s": median(calls), "cache_hits": 0,
        "transfer_check": counts, **total,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--expected", required=True)
    cli.add_argument("--results", type=Path, required=True)
    args = cli.parse_args()
    print(json.dumps(summarize(args.path, args.expected, args.results), sort_keys=True, indent=2))
