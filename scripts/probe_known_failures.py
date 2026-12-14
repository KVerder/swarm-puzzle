"""Repeat decisions to try an already failed pair, with and without its receipt on the target."""

import argparse
import gzip
import json
from pathlib import Path

from scripts.check_paired_trials import rows
from scripts.logical_pilot import ask


def run(log, dest, host):
    dest.mkdir(parents=True, exist_ok=True)
    cases = []
    with gzip.open(dest / "packets.jsonl.gz", "xt") as stream:
        for event in rows(log):
            if event["type"] != "decision":
                continue
            obs, original = event["observation"], event["reply"]
            failures = {frozenset(pair) for pair in obs["worksheet"]["exact_failures"]}

            def repeats(command):
                return (
                    command.get("execute") is True
                    and command["action"] in ("snap", "join")
                    and frozenset((command["source"], command["target"])) in failures
                )

            if not repeats(original):
                continue
            result = {
                "decision_id": event["decision_id"],
                "original": {k: v for k, v in original.items() if k != "_audit"},
            }
            # Stateless model calls. Alternate condition order between contexts.
            for version in (3, 5) if len(cases) % 2 == 0 else (5, 3):
                selected = ask(host, {**obs, "verified_memory": version}, 60)
                packet = selected.pop("_audit")
                condition = (
                    "receipt_on_target" if version == 5 else "original_interface"
                )
                stream.write(
                    json.dumps(
                        dict(
                            decision_id=event["decision_id"],
                            condition=condition,
                            request=packet["request"],
                            response=packet["response"],
                        )
                    )
                    + "\n"
                )
                result[condition] = dict(
                    command=selected, approves_known_failure=repeats(selected)
                )
            cases.append(result)
    (dest / "decisions.json").write_text(json.dumps(cases, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--host", required=True)
    args = parser.parse_args()
    run(args.log, args.dest, args.host)
