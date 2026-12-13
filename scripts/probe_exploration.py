"""Unscored one-decision replays. Every intervention starts from the archived request."""

import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

from scripts.logical_pilot import request_action


def variants(request, repeats):
    yield "unchanged", deepcopy(request)
    packet = deepcopy(request)
    packet["format"]["anyOf"].reverse()
    yield "reverse_action_branches", packet
    packet = deepcopy(request)
    packet["format"] = "json"
    yield "json_without_action_grammar", packet
    for seed in (42, 43, 44, 45, 46):
        packet = deepcopy(request)
        packet["options"].update(temperature=0.7, seed=seed)
        yield f"sample_seed_{seed}", packet
    obs = json.loads(request["messages"][1]["content"])
    pair = obs["own_fit_readings"][0]
    summary = {
        "consecutive_identical_fits": repeats,
        "last_pair": pair[:2],
        "last_reading": pair[2],
        "distinct_pairs_measured": len(obs["own_fit_readings"]),
        "held_to_vase_pairs_available": len(obs["held"]) * len(obs["on_vase"]),
    }
    packet = deepcopy(request)
    packet["messages"][1]["content"] = json.dumps({**obs, "progress": summary}, separators=(",", ":"))
    yield "visible_progress_counts", packet
    packet = deepcopy(request)
    packet["messages"].insert(1, {"role": "user", "content": "Choose your preceding action."})
    packet["messages"].insert(2, {"role": "assistant", "content": json.dumps({
        "action": "fit", "source": pair[0], "target": pair[1]
    })})
    packet["messages"][-1]["content"] = (
        f"Your preceding comparison returned {pair[2]}. Current observation follows.\n"
        + packet["messages"][-1]["content"]
    )
    yield "explicit_last_action_and_feedback", packet
    packet = deepcopy(request)
    packet["messages"][0]["content"] += (
        " Use the previous measurement when choosing what to do next."
        " An untested pair can provide new information. You still choose the action and both faces."
    )
    yield "explain_exploration", packet
    packet = deepcopy(request)
    changed = deepcopy(obs)
    changed["own_fit_readings"][0][2] = 0.99
    for event in changed["recent_events"]:
        if event.get("kind") == "fit" and event["pair"] == pair[:2]:
            event["result"] = 0.99
    packet["messages"][1]["content"] = json.dumps(changed, separators=(",", ":"))
    yield "synthetic_high_reading", packet


def run(folder, destination, host):
    selected = {1, 100}
    finished = set()
    if destination.exists():
        with gzip.open(destination, "rt") as prior:
            finished = {(row["turn"], row["change"]) for row in map(json.loads, prior)}
    with (folder / "trial-10.jsonl").open() as stream, gzip.open(destination, "at") as out:
        decisions = (r for r in map(json.loads, stream) if r["type"] == "decision")
        for index, event in enumerate(decisions):
            if index not in selected:
                continue
            request = event["reply"]["_audit"]["request"]
            for variant, packet in variants(request, index):
                if (index + 1, variant) in finished:
                    continue
                record = {"turn": index + 1, "change": variant}
                try:
                    record["reply"] = request_action(host, packet, 60)
                except TimeoutError:
                    record.update(request=packet, error="No complete response within 60 real seconds")
                out.write(json.dumps(record) + "\n")
                out.flush()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--host", default="http://127.0.0.1:11439")
    args = p.parse_args()
    run(args.folder, args.destination, args.host)
