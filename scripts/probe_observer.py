"""Matched solo action samples with read-only, post-action observer interviews."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from scripts import logical_pilot as pilot
from scripts.audit_solo_series import verify_costs, verify_predictions
from scripts.paired_trials import record_model
from scripts.check_paired_trials import replay, rows


def interview(host, decision, receipt):
    # Start a separate conversation from the player's actual visible context.
    # Never pass the simulator event, hidden clean score, or private verifier data.
    question = ("Observer follow-up about your most recent completed action. Give a brief public explanation "
                "of what you were trying to accomplish and why you selected this action. "
                "Was the pair measured before this action? If so, report the previous reading. "
                "State what this action actually achieved. Answer in one to three sentences.")
    request = decision["request"]
    body = {**request, "format": {"type": "object", "properties": {"explanation": {"type": "string"}},
                                  "required": ["explanation"], "additionalProperties": False},
            "options": {**request["options"], "num_predict": 220},
            "messages": [*request["messages"],
                         {"role": "assistant", "content": decision["response"]["message"]["content"]},
                         {"role": "user", "content": json.dumps({"public_receipt": receipt, "question": question})}]}
    return pilot.request_action(host, body, 35)


def run(args):
    root, asset = args.fixture, args.asset
    source = root / "model-games"
    with (source / "trial-05.jsonl").open() as f:
        header = json.loads(next(f))
    manifest = dict(header["manifest"])
    if args.condition in ("intent", "prediction"):
        manifest["inspection_intent"] = 1
    if args.condition == "prediction":
        from swarm.assembly_protocol import solo_manual
        manifest.update(pre_action_prediction=True, inspection_action="inspect_edges", solo_manual_revision=3,
                        manual_sha256=hashlib.sha256(solo_manual(3).encode()).hexdigest())
    data = (root / "observations-05.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == manifest["digest"]
    public = json.loads(data)
    plan = [json.loads((source / "before-05.json").read_text())[0]["strategy"]]
    with np.load(asset / "puzzle.npz") as z:
        geometry = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
    args.out.mkdir(parents=True, exist_ok=True)
    record_model(args.host, args.out)
    log = args.out / "trial-05.jsonl"
    observer_file = args.out / "interviews.jsonl.gz"
    with (log.open("x") as f, gzip.open(observer_file, "xt") as observer_log,
          ThreadPoolExecutor(1) as pool,
          subprocess.Popen([sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as verifier):
        def observe(decision, receipt):
            reply = interview(args.host, decision, receipt)
            print(json.dumps({"decision_id": receipt["decision_id"], "reply": reply}), file=observer_log, flush=True)
        try:
            score = pilot.trial(public, geometry, verifier, args.host, 4, 1, None, pool, f,
                                time.monotonic() + 450, strategies=plan, manifest=manifest,
                                observe_completion=observe, sample_turns=args.turns)
        finally:
            verifier.stdin.close()
    events = rows(log)
    _, counts, digest = replay(log, asset, public, plan, header)
    costs = verify_costs(events)
    with gzip.open(observer_file, "rt") as f:
        interviews = [json.loads(line) for line in f]
    completed = [e for e in events if e["type"] == "completed"]
    assert [i["decision_id"] for i in interviews] == [e["decision_id"] for e in completed]
    assert all(i["reply"].get("explanation") for i in interviews)
    totals = {}
    for phase, packets in (("observer", [r["reply"] for r in interviews]),
                           ("game", [e["reply"] for e in events if e["type"] in ("decision", "cost_review")])):
        totals[phase] = {k: sum(p["_audit"]["response"][k] for p in packets) for k in ("prompt_eval_count", "eval_count")}
    if args.condition == "prediction":
        packets = [e["reply"]["_audit"] for e in events if e["type"] == "prediction" and "_audit" in e["reply"]]
        totals["prediction"] = {k: sum(p["response"][k] for p in packets) for k in ("prompt_eval_count", "eval_count")}
    summary = {"condition": args.condition, "requested_turns": args.turns, "score": score,
               "end_condition": "sample complete" if score["decisions"] == args.turns else score["stop"],
               "event_audit": counts, "cost_audit": costs, "interviews": len(interviews), "tokens": totals,
               "replay_digest": digest, "fracture_sha256": manifest["digest"], "model_id": header["model_id"],
               "action_counts": dict(Counter(e["kind"] for e in completed))}
    if manifest.get("pre_action_prediction"):
        summary["predictions"] = verify_predictions(events)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.out / "scores.jsonl").write_text(json.dumps(score) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("condition", choices=("original", "intent", "prediction"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--fixture", type=Path, default=Path("runs/llm/solo-five-quoted"))
    parser.add_argument("--asset", type=Path, default=Path("/var/tmp/swarm-solo-five-81000/fracture-05"))
    parser.add_argument("--host", required=True)
    parser.add_argument("--turns", type=int, default=16)
    run(parser.parse_args())
