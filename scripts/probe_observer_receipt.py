"""Ask the observer's question on a frozen historical repeat, varying only its receipt."""
import argparse
import gzip
import json
from pathlib import Path

from scripts.probe_observer import interview


def run(log, out, host, turn):
    with log.open() as stream:
        for event in map(json.loads, stream):
            if event.get("decision_id") != turn:
                continue
            if event["type"] == "decision":
                wire = event["reply"]["_audit"]
            if event["type"] == "completed":
                break
        else:
            raise ValueError("No completed action with that ID")
    if event["kind"] != "fit":
        raise ValueError("The receipt probe requires a completed inspection")
    receipt = {k: event[k] for k in ("kind", "decision_id", "pair", "duration", "result")}
    variants = {
        "ordinary": receipt,
        "withhold_latest_reading": {k: v for k, v in receipt.items() if k != "result"},
        "explicit_physical_effect": {**receipt, "meaning_of_result": "visual similarity of complementary edges; 0 poor, 1 good",
                                     "piece_returned_to_start": True, "pieces_attached_by_this_action": 0},
    }
    with gzip.open(out, "xt") as f:
        for name, variant in variants.items():
            reply = interview(host, wire, variant)
            f.write(json.dumps({"condition": name, "decision_id": turn, "receipt": variant, "reply": reply}) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--turn", default="4.0.2")
    parser.add_argument("--host", required=True)
    args = parser.parse_args()
    run(args.log, args.out, args.host, args.turn)
