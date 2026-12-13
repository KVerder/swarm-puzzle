"""Unscored, one-factor probes using a frozen observation from the solo diagnostic."""

import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path
from scripts import logical_pilot as pilot


def probe(folder, host, out):
    with (folder / "trial-10.jsonl").open() as stream:
        repeated = next(
            r
            for r in map(json.loads, stream)
            if r["type"] == "decision" and r["observation"]["own_fit_readings"]
        )
    original = repeated["reply"]["_audit"]["request"]
    results = []
    for label in ("identical", "reverse_inventory_rows", "reverse_face_enums"):
        packet = deepcopy(original)
        obs = json.loads(packet["messages"][1]["content"])
        if label == "reverse_inventory_rows":
            obs["held"].reverse()
            obs["on_vase"].reverse()
            packet["messages"][1]["content"] = json.dumps(obs, separators=(",", ":"))
        if label == "reverse_face_enums":
            for variant in packet["format"]["anyOf"]:
                for operand in ("source", "target"):
                    enums = variant["properties"].get(operand, {}).get("enum", [])
                    enums.reverse()
        results.append(
            dict(
                probe=label,
                saved_decision=repeated["decision_id"],
                reply=pilot.request_action(host, packet, 45),
            )
        )
    with gzip.open(out, "xt") as f:
        json.dump(results, f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--host", default="http://127.0.0.1:11437")
    args = p.parse_args()
    probe(args.folder, args.host, args.out)
