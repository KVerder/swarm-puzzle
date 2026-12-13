"""Audit the actual Ollama messages and raw replies for the full-action cohorts."""

from collections import Counter
import argparse
import json
from pathlib import Path


def audit_prompts(root):
    report = {}
    for condition in ("strategy", "no-memory"):
        counts = Counter()
        actions = Counter()
        recipient_actions = Counter()
        rejections = Counter()
        prompt_lengths = []
        generation_lengths = []
        for log in sorted((root / condition).glob("trial-*.jsonl")):
            delivered = set()
            seen = set()
            last_action = {}
            for line in log.open():
                row = json.loads(line)
                if row["type"] == "completed" and row["kind"] == "request_compare":
                    delivered.add(row["request"])
                if row["type"] == "rejected":
                    rejections[last_action[row["agent"]], row["reason"]] += 1
                if row["type"] != "decision":
                    continue
                packet = row["reply"]["_audit"]
                system, user = packet["request"]["messages"]
                prompt_lengths.append(packet["response"]["prompt_eval_count"])
                generation_lengths.append(packet["response"]["eval_count"])
                observation = json.loads(user["content"])
                if observation != row["observation"]:
                    raise ValueError(f"logged and transmitted observations differ in {log}")
                try:
                    reply = json.loads(packet["response"]["message"]["content"])
                except json.JSONDecodeError:
                    reply = {}
                verb = reply.get("action", "unparsed")
                actions[verb] += 1
                last_action[row["agent"]] = verb
                counts["prompts"] += 1
                counts["with_remaining_turns"] += "turns_including_this_one" in observation
                counts["fixed_turn_system_rule"] += "fixed turns" in system["content"]
                schema = packet["request"]["format"]
                verbs = (
                    [option["properties"]["action"]["const"] for option in schema["anyOf"]]
                    if "anyOf" in schema
                    else schema["properties"]["action"]["enum"]
                )
                counts["prompts_with_snap_schema"] += "snap" in verbs
                owned = {r[0] for r in observation["held"]}
                exposed = {r[0] for r in observation["on_vase"]}
                if verb == "fit" and reply.get("source") in owned and reply.get("target") in exposed:
                    counts["validly_addressed_held_to_vase_fits"] += 1
                    first_three = {r[0] for r in observation["held"][:3]}
                    counts["source_among_first_three_rows"] += reply["source"] in first_three
                    counts["both_first_inventory_rows"] += (
                        reply["source"] == observation["held"][0][0]
                        and reply["target"] == observation["on_vase"][0][0]
                    )
                if any(
                    a in owned and b in exposed and val >= 0.9
                    for a, b, val in observation["own_fit_readings"]
                ):
                    counts["turns_showing_own_high_reading_against_vase"] += 1
                    counts["snaps_on_such_turns"] += verb == "snap"
                incoming = {
                    q["request"]: q for q in observation["requests"] if q["kind"] == "request_compare"
                }
                if not incoming:
                    continue
                seen.update(incoming)
                counts["recipient_turns"] += 1
                recipient_actions[verb] += 1
                if verb == "accept_compare":
                    counts["accept_replies_when_request_visible"] += 1
                    counts["accept_replies_naming_visible_id"] += reply.get("request") in incoming
                counts["with_accept_rule_and_schema"] += (
                    "accept_compare(request)" in system["content"] and "accept_compare" in verbs
                )
                if (
                    verb == "request_compare"
                    and "request" in reply
                    and not (reply.get("source") and reply.get("target"))
                ):
                    counts["outgoing_verb_with_id_and_missing_pair"] += 1
                    counts["such_ids_addressing_a_visible_request"] += reply["request"] in incoming
            if not seen.issubset(delivered):
                raise ValueError(f"recipient saw a request with no delivery in {log}")
            counts["distinct_delivered_requests"] += len(delivered)
            counts["distinct_requests_seen"] += len(seen)
        report[condition] = {
            "counts": dict(counts),
            "raw_actions": dict(actions),
            "total_prompt_tokens": sum(prompt_lengths),
            "largest_decision_prompt_tokens": max(prompt_lengths, default=0),
            "total_reply_tokens": sum(generation_lengths),
            "raw_actions_when_request_visible": dict(recipient_actions),
            "rejections": [
                {"action": v, "reason": why, "count": n} for (v, why), n in rejections.most_common()
            ],
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    print(json.dumps(audit_prompts(parser.parse_args().root), indent=2))
