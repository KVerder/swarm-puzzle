"""Counterfactual next-action checks on unassisted, agent-initiated fit readings."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from scripts.logical_pilot import request_action


def probe_inputs(root):
    seen = set()
    for log in sorted(root.glob("*/trial-*.jsonl")):
        if log.parent.name not in ("strategy", "no-memory"):
            continue
        pending = {}
        with log.open() as stream:
            for row in map(json.loads, stream):
                agent = row.get("agent")
                if row["type"] == "measurement":
                    pending[agent] = row
                elif row["type"] == "decision" and agent in pending:
                    m = pending.pop(agent)
                    key = (log.name, agent, *sorted(m["pair"]), log.parent.name)
                    if key in seen:
                        continue
                    seen.add(key)
                    observed = row["observation"]
                    clean = deepcopy(observed)
                    pair = m["pair"]
                    # Only replace the tested pair's numeric reading wherever the interface repeats it.
                    for reading in clean["own_fit_readings"]:
                        if reading[:2] == pair:
                            reading[2] = round(m["clean"], 4)
                    for event in clean["recent_events"]:
                        if (
                            event.get("action", event.get("kind")) in ("fit", "accept_compare")
                            and event.get("pair") == pair
                        ):
                            event["result"] = round(m["clean"], 4)
                    if observed != clean:
                        yield str(log.relative_to(root)), row, m, clean


def action(reply):
    return [reply.get(k) for k in ("action", "source", "target")]


def run(root, host, one_per_trial=False):
    n = reproducible = changed = 0
    sampled_logs = set()
    with (root / "fit-decision-probes.jsonl").open("x") as out:
        for log, row, measurement, clean in probe_inputs(root):
            if one_per_trial and log in sampled_logs:
                continue
            sampled_logs.add(log)
            body = row["reply"]["_audit"]["request"]
            if json.loads(body["messages"][-1]["content"]) != row["observation"]:
                raise ValueError("archived request disagrees with decision observation")
            noisy_reply = request_action(host, body, 60)
            alternative = deepcopy(body)
            alternative["messages"][-1]["content"] = json.dumps(clean, separators=(",", ":"))
            clean_reply = request_action(host, alternative, 60)
            same = action(noisy_reply) == action(row["reply"])
            flipped = action(noisy_reply) != action(clean_reply)
            n += 1
            reproducible += same
            changed += same and flipped
            print(
                json.dumps(
                    {
                        "log": log,
                        "decision_id": row["decision_id"],
                        "measurement": measurement,
                        "logged_action": action(row["reply"]),
                        "reproduced": same,
                        "flipped": flipped,
                        "noisy_reply": noisy_reply,
                        "clean_reply": clean_reply,
                    }
                ),
                file=out,
                flush=True,
            )
    print(
        f"{n} distinct next-decision probes, {reproducible} reproduced, {changed} changed on removing noise"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11435")
    parser.add_argument(
        "--one-per-trial",
        action="store_true",
        help="probe the first eligible measurement per arm and fracture",
    )
    args = parser.parse_args()
    run(args.root, args.host, args.one_per_trial)
