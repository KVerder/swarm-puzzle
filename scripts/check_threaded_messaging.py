"""Check pending-request legality and lossless history on an archived team trial."""

import argparse
from collections import Counter
import json
from pathlib import Path

from swarm.action_contract import valid_command
from swarm.assembly_protocol import message_tokens, reply_schema
from swarm.messaging import HISTORY_KEY, compact_history, expand_history


def check(log):
    counts = Counter()
    expected_reminders = {}
    for line in log:
        row = json.loads(line)
        if row["type"] == "completed" and row["kind"] == "request_compare":
            if expected_reminders.pop(row["decision_id"]) != bool(row.get("reminder")):
                raise ValueError("public request state disagrees with delivery")
            continue
        if row["type"] != "decision":
            continue
        obs = row["observation"]
        history = obs["action_history"]
        packed = compact_history(history)
        if expand_history(packed) != history:
            raise ValueError("action history lost information")
        counts["verified_histories"] += 1
        body = row["reply"]["_audit"]["request"]
        system = body["messages"][0]["content"]
        counts["original_message_tokens"] += message_tokens(system) + message_tokens(body["messages"][1]["content"])
        view = dict(obs, action_history=packed)
        counts["history_only_test_tokens"] += (
            message_tokens(system + " " + HISTORY_KEY) + message_tokens(json.dumps(view, separators=(",", ":")))
        )
        command = {k:v for k,v in row["reply"].items() if k != "_audit"}
        if command["action"] != "request_compare":
            continue
        pair = [command["source"]] + ([command["target"]] if "target" in command else [])
        pending = any(q["kind"] == "request_compare" and q["recipient"] == command["neighbour"]
                      and q["pair"] == pair for q in obs["outgoing_requests"])
        allowed = valid_command(command, reply_schema(dict(obs, messaging_revision=2)))
        if allowed == pending:
            raise ValueError("new request grammar differs from actor's pending threads")
        expected_reminders[row["decision_id"]] = pending
        counts["pending_requests_masked" if pending else "new_requests_available"] += 1
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    with parser.parse_args().trial.open() as stream:
        print(json.dumps(check(stream), indent=2))
