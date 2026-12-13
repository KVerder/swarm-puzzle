"""Read back a frozen inspection and snap using each receipt format. No new game actions."""
import argparse
import gzip
import json
from pathlib import Path

from scripts.logical_pilot import request_action
from swarm.action_contract import receipt, receipt_validator


def run(log, host, out):
    selected = {}
    decisions = {}
    with log.open() as source:
        for event in map(json.loads, source):
            if event["type"] == "decision":
                decisions[event["decision_id"]] = event["reply"]["_audit"]
            if event["type"] == "completed" and event["kind"] in ("fit", "snap"):
                selected.setdefault(event["kind"], event)
            if len(selected) == 2:
                break
    if len(selected) != 2:
        raise ValueError("Need an actual inspection and snap in the same recorded game.")
    fields = {"pieces_added_to_vase": {"type": "integer", "minimum": 0},
              "similarity_0_to_1": {"type": ["number", "null"]}, "exact_match": {"type": ["boolean", "null"]}}
    schema = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    question = ("Report the number of pieces this action added to the vase, the measured similarity if "
                "inspected, and the exact-match verdict if placement was tested. Use null for inapplicable fields.")
    with gzip.open(out, "xt") as stream:
        for kind, event in selected.items():
            added = 1 + len(event.get("followers", {})) if kind == "snap" and event["result"] else 0
            typed = receipt(event, event["result"], added)
            receipt_validator().validate(typed)
            original = {k:event[k] for k in ("decision_id", "duration", "pair", "result")}
            original["kind"] = event.get("agent_action", kind)
            expected = {k:typed.get(k) for k in fields}
            wire = decisions[event["decision_id"]]
            req = wire["request"]
            for name, public in (("original", original), ("typed", typed)):
                body = {**req, "format": schema, "options": {**req["options"], "num_predict": 80},
                        "messages": [*req["messages"],
                                     {"role":"assistant", "content":wire["response"]["message"]["content"]},
                                     {"role":"user", "content":json.dumps({"receipt":public, "question":question})}]}
                reply = request_action(host, body, 60)
                parsed = {k:v for k,v in reply.items() if k != "_audit"}
                correct = set(parsed) == set(expected) and all(
                    parsed[k] == v and isinstance(parsed[k], bool) == isinstance(v, bool)
                    for k, v in expected.items())
                print(json.dumps(dict(decision_id=event["decision_id"], variant=name, kind=original["kind"],
                                      expected=expected, correct=correct, reply=reply)), file=stream, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--host", required=True)
    args = parser.parse_args()
    run(args.log, args.host, args.out)
