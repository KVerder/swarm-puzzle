"""Compare one fresh opening decision per fracture under two inventory orders."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import random

from scripts.logical_pilot import request_action


def run(root, out, host):
    with out.open("x") as stream:
        for log in sorted((root / "no-memory").glob("trial-*.jsonl")):
            with log.open() as trial:
                decision = next(
                    r for r in map(json.loads, trial) if r["type"] == "decision" and r["agent"] == 0
                )
            packet = decision["reply"]["_audit"]["request"]
            iteration = int(log.stem.split("-")[-1])
            rng = random.Random(3600 + iteration)
            orders = ["id", "shuffled"] if iteration % 2 else ["shuffled", "id"]
            for order in orders:
                body = deepcopy(packet)
                system = body["messages"][0]["content"]
                # The prompt must describe both variants equally accurately.
                rule = "Inventories are complete, in\nID order."
                if rule not in system:
                    raise ValueError("unexpected inventory rule")
                body["messages"][0]["content"] = system.replace(rule, "Inventories are complete.")
                obs = json.loads(body["messages"][1]["content"])
                if obs["own_fit_readings"] or obs["requests"]:
                    raise ValueError("expected an opening decision")
                if order == "shuffled":
                    rng.shuffle(obs["held"])
                    rng.shuffle(obs["on_vase"])
                body["messages"][1]["content"] = json.dumps(obs, separators=(",", ":"))
                reply = request_action(host, body, 45)
                held = [r[0] for r in obs["held"]]
                source = reply.get("source")
                result = {
                    "trial": iteration,
                    "order": order,
                    "held_row": held.index(source) + 1 if source in held else None,
                    "action": reply.get("action"),
                    "source": source,
                    "target": reply.get("target"),
                    "reply": reply,
                }
                print(json.dumps(result), file=stream, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11435")
    args = parser.parse_args()
    run(args.root, args.output, args.host)
