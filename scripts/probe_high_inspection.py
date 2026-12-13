"""Matched next actions after genuine inspections; change only public evidence in the high condition."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path

from scripts.logical_pilot import request_action
from swarm.action_contract import valid_command
from swarm.assembly_protocol import solo_manual


def replace_reading(obs, pair, previous, new):
    matched = set()
    for row in obs["own_fit_readings"]:
        if set(row[:2]) == set(pair):
            assert row[2] == previous
            row[2] = new
            matched.add("ledger")
    groups = [("recent", obs["recent_events"])]
    groups.extend(("history", r["events"]) for r in obs["action_history"]["records"])
    for name, events in groups:
        for event in events:
            if event.get("kind") == "inspect_edges" and set(event.get("pair", [])) == set(pair):
                assert event["result"] == previous
                event["result"] = new
                matched.add(name)
    assert matched == {"ledger", "recent", "history"}


def run(root, out, host):
    with gzip.open(out / "inspection-evidence.jsonl.gz", "xt") as f:
        for game in range(1, 6):
            with (root / f"trial-{game:02}.jsonl").open() as stream:
                wanted = {"bench","vase"}
                last = None
                for event in map(json.loads, stream):
                    if event["type"] == "completed":
                        last = event if event["kind"] == "fit" else None
                    if not last or event["type"] != "decision":
                        continue
                    a,b = last["pair"]
                    obs = event["observation"]
                    location = "vase" if b in {row[0] for row in obs["on_vase"]} else "bench"
                    if location not in wanted:
                        continue
                    wanted.remove(location)
                    # The archived choice set remains the same. Both conditions use the revised instructions.
                    for high in ((False, True) if game % 2 else (True, False)):
                        req = deepcopy(event["reply"]["_audit"]["request"])
                        view = deepcopy(obs)
                        score = 0.95 if high else last["result"]
                        replace_reading(view, [a,b], last["result"], score)
                        view["solo_manual_revision"] = 4
                        req["messages"][0]["content"] = solo_manual(4)
                        req["messages"][1]["content"] = json.dumps(view, separators=(",", ":"))
                        op = "join" if location == "bench" else "snap"
                        assert valid_command({"action": op, "source": a, "target": b}, req["format"])
                        reply = request_action(host, req, 90)
                        wire = reply.pop("_audit")
                        assert valid_command(reply, req["format"])
                        assert wire["response"]["prompt_eval_count"] < req["options"]["num_ctx"]
                        chosen = [reply.get("source"),reply.get("target")]
                        direct = reply["action"] == op and (chosen == [a,b] or (location == "bench" and chosen == [b,a]))
                        print(json.dumps(dict(game=game, decision_id=event["decision_id"], location=location,
                                              pair=[a,b], synthetic=high, reading=score, selected=reply,
                                              exact_test_of_pair=direct, packet=wire)), file=f, flush=True)
                    if not wanted:
                        break
                assert not wanted


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--host", required=True)
    args = p.parse_args()
    run(args.root, args.out, args.host)
