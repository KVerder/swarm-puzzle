"""Post-game experimental metrics. The private answer key is read only by this offline observer."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def summarize(folder, private):
    result = json.loads((folder / "score.json").read_bytes())
    path = folder / "game/trial.jsonl"
    partners = {
        frozenset((f"{s}.{a}", f"{t}.{b}"))
        for s, a, t, b in json.loads((private / "siblings.json").read_bytes())
    }
    counts = Counter()
    strong = defaultdict(set)
    failed = defaultdict(set)
    measurements = defaultdict(set)
    proposals = set()
    converted = set()
    contributions = Counter({a: 0 for a in range(result["agents"])})
    messages = []
    maximum_context_fraction = 0
    with path.open() as stream:
        for e in map(json.loads, stream):
            kind = e["type"]
            actor = e.get("agent")
            pair = frozenset(e.get("pair", ()))
            if kind == "measurement":
                positive = e["noisy"] >= 0.8
                truth = pair in partners
                counts["readings"] += 1
                counts[
                    "true_positive"
                    if truth and positive
                    else "false_positive"
                    if positive
                    else "false_negative"
                    if truth
                    else "true_negative"
                ] += 1
                measurements[pair].add(actor)
                if positive:
                    strong[actor].add(pair)
            if kind == "decision":
                o = e["observation"]
                cmd = e["reply"]
                proposals.add(
                    (
                        actor,
                        cmd["action"],
                        cmd.get("source"),
                        cmd.get("target"),
                        cmd.get("neighbour"),
                        cmd.get("request"),
                    )
                )
                packet = cmd.get("_audit", {})
                if packet:
                    maximum_context_fraction = max(
                        maximum_context_fraction,
                        packet["response"]["prompt_eval_count"]
                        / packet["request"]["options"]["num_ctx"],
                    )
                if cmd["action"] == "inspect_edges" and "worksheet" in o:
                    p = cmd["source"] + ">" + cmd["target"]
                    options = [row["pair"] for row in o["worksheet"]["unmeasured_rows"]]
                    if options:
                        counts["inspection_with_page"] += 1
                        counts["first_on_page"] += p == options[0]
                        counts["off_page"] += p not in options
            if kind == "completed" and e["kind"] in ("snap", "join"):
                counts["exact_tests"] += 1
                if pair in failed[actor]:
                    counts["known_failed_retests"] += 1
                if not e["result"]:
                    failed[actor].add(pair)
                elif pair in strong[actor]:
                    converted.add((actor, pair))
                if e["kind"] == "snap" and e["result"]:
                    contributions[actor] += 1 + len(e.get("followers", {}))
            if kind == "completed" and e["kind"] == "message":
                messages.append(
                    {
                        k: e[k]
                        for k in (
                            "event_id",
                            "agent",
                            "recipients",
                            "text",
                            "disclose",
                            "relay_of",
                        )
                        if k in e
                    }
                )
    handles = {m["event_id"]: m for m in messages}

    def hops(m):
        depth = 1
        seen = {m["event_id"]}
        while m.get("relay_of") in handles:
            m = handles[m["relay_of"]]
            if m["event_id"] in seen:
                raise ValueError("message relay cycle")
            seen.add(m["event_id"])
            depth += 1
        return depth

    return {
        "inspection_counts": counts,
        "unique_commands": len(proposals),
        "unique_strong_actor_pairs": sum(map(len, strong.values())),
        "converted_strong_actor_pairs": len(converted),
        "distinct_pairs_inspected": len(measurements),
        "pairs_inspected_by_multiple_agents": sum(
            len(actors) > 1 for actors in measurements.values()
        ),
        "correct_attachments_by_actor": contributions,
        "max_decision_context_fraction": maximum_context_fraction or None,
        "messages": messages,
        "longest_explicit_relay_hops": max(map(hops, messages), default=0),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs", type=Path)
    cli.add_argument("fixtures", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    with args.out.open("w") as stream:
        for score in sorted(args.runs.glob("*/*/*/score.json")):
            cohort, number, policy = score.parent.relative_to(args.runs).parts
            shards = cohort.split("x")[1]
            metric = summarize(
                score.parent, args.fixtures / shards / "private" / f"fracture-{number}"
            )
            print(
                json.dumps(dict(cohort=cohort, number=number, policy=policy, **metric)),
                file=stream,
            )


if __name__ == "__main__":
    main()
