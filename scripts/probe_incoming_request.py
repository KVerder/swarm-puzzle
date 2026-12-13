"""Single-observation, unscored interventions on a previously recorded comparison request."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from scripts.logical_pilot import request_action


def run(prompt_file, out, host):
    evidence = json.loads(prompt_file.read_text())
    recipient = evidence["8.0.7"]["request"]
    sender = json.loads(evidence["8.2.2"]["request"]["messages"][1]["content"])
    ratings = {(a, b): value for a, b, value in sender["own_fit_readings"]}
    conditions = ("original", "reported_reading", "reply_mechanics", "both")
    with out.open("x") as f:
        # Rotate the order. The model sees a single stateless call on every repetition.
        for repeat in range(4):
            for condition in conditions[repeat:] + conditions[:repeat]:
                packet = deepcopy(recipient)
                content = json.loads(packet["messages"][-1]["content"])
                if condition in ("reported_reading", "both"):
                    for q in content["requests"]:
                        if q["requester"] == sender["agent"] and tuple(q["pair"]) in ratings:
                            q["sender_reported_reading"] = ratings[tuple(q["pair"])]
                if condition in ("reply_mechanics", "both"):
                    content["request_mechanics"] = (
                        "The requests array contains incoming requests addressed to you. "
                        "To help, use accept_compare with an existing request ID. "
                        "To decline, use decline with that ID. To initiate a new request_compare, "
                        "supply your own held source, target and neighbour. You may take a different action."
                    )
                if condition != "original":
                    packet["messages"][-1]["content"] = json.dumps(content, separators=(",", ":"))
                reply = request_action(host, packet, 45)
                valid_accept = reply.get("action") == "accept_compare" and any(
                    q["request"] == reply.get("request") for q in content["requests"]
                )
                print(
                    json.dumps(
                        {
                            "condition": condition,
                            "repeat": repeat + 1,
                            "valid_accept": valid_accept,
                            "reply": reply,
                        }
                    ),
                    file=f,
                    flush=True,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt_file", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11435")
    args = parser.parse_args()
    run(args.prompt_file, args.output, args.host)
