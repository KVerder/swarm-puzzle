"""Audit choices and sender occupancy in archived team decision streams, without a model or answer map."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median


def audit(stream):
    busy = set()
    counts = Counter()
    requester_windows = Counter()
    ranks = Counter()
    pool_sizes = []
    prompt_tokens = []
    for line in stream:
        event = json.loads(line)
        phase = event["type"]
        if phase == "scheduled":
            busy.update(event.get("participants", []))
        elif phase == "completed":
            busy.difference_update(event.get("participants", []))
        elif phase == "decision":
            packet = event["reply"].get("_audit")
            if packet:
                view = json.loads(packet["request"]["messages"][-1]["content"])
                wire = json.loads(packet["response"]["message"]["content"])
                if packet["response"].get("prompt_eval_count") is not None:
                    prompt_tokens.append(packet["response"]["prompt_eval_count"])
            else:
                view, wire = event["observation"], event["reply"]
            modern = view.get("capability_revision") == 2
            counts["decisions"] += 1
            if not modern:
                counts["worksheet_decisions"] += wire.get("route") == "worksheet"
            elif wire["action"] == "inspect_edges" and "worksheet" not in view:
                counts["worksheet_disabled"] += 1
            if wire["action"] == "inspect_edges" and "worksheet" in view:
                sheet = view["worksheet"]
                rows = sheet["unmeasured_rows"]
                pool_sizes.append(sheet["unmeasured_count"])
                counts["inspection_turns_with_bench_row"] += any(r["target_location"] == "bench" for r in rows)
                row_numbers = {r["pair"]: i for i, r in enumerate(rows, 1)}
                pair = f"{wire['source']}>{wire['target']}" if modern else wire.get("pair")
                if pair in row_numbers:
                    ranks[row_numbers[pair]] += 1
                elif modern:
                    counts["pair_off_page" if rows else "empty_page"] += 1
            for request in view["requests"]:
                if request["kind"] != "request_compare":
                    continue
                requester_windows["pending_in_prompt"] += 1
                routes = set()
                from swarm.assembly_protocol import reply_schema
                schema = packet["request"]["format"] if packet else reply_schema(view)
                for branch in schema["anyOf"]:
                    fields = branch["properties"]
                    if fields["action"]["const"] == "accept_compare" and request["request"] in fields["request"]["enum"]:
                        if "route" in fields:
                            routes.add(fields["route"]["const"])
                        else:
                            requester_windows["accept_offered"] += 1
                requester_windows["both_routes_offer_accept"] += routes == {"direct", "worksheet"}
                requester_windows["sender_busy_at_admission"] += request["requester"] in busy
    return counts, requester_windows, ranks, pool_sizes, prompt_tokens


def bounds(values):
    if values:
        return dict(min=min(values), median=median(values), max=max(values))


def main(paths):
    totals, ranks, windows = Counter(), Counter(), {}
    pool_sizes, tokens = [], []
    for path in paths:
        with path.open() as stream:
            counts, requests, positions, sizes, usage = audit(stream)
        totals.update(counts)
        ranks.update(positions)
        windows[path.stem] = dict(requests)
        pool_sizes.extend(sizes)
        tokens.extend(usage)
    return dict(totals=totals, comparison_request_turns=windows, selected_inspection_row=ranks,
                unmeasured_pairs_per_inspection_turn=bounds(pool_sizes), decision_prompt_tokens=bounds(tokens))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", nargs="+", type=Path)
    print(json.dumps(main(parser.parse_args().trials), indent=2, sort_keys=True))
