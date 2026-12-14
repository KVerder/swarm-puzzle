"""Compare two real Mistral decisions on the same open request, then play short matched games."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np

from scripts import logical_pilot as pilot, paired_trials
from scripts.check_paired_trials import audit_full_events, rows, verify_choice
from scripts.network_study import PLAN, trial_manifest
from swarm import model_calls
from swarm.study import draws


def run(bundle, out, host, decisions):
    out.mkdir(parents=True, exist_ok=False)
    paired_trials.check_private_directory(bundle / "private")
    paired_trials.record_model(host, out)
    entry = rows(bundle / "public/fractures.jsonl")[0]
    public = json.loads((bundle / "public/observations-01.json").read_bytes())
    asset = bundle / "private/fracture-01"
    with np.load(asset / "puzzle.npz") as z:
        geometry = {k: z[k] for k in z if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
    args = SimpleNamespace(policy="model", assistance="optional", proposals=decisions, seconds=600, noise=.1)
    cell = dict(agents=2, block=52001, family="pair", graph_edges=[[0, 1]],
                communication="full", **draws(2, 52001))
    from swarm.team import matched_profile
    args.protocol = matched_profile(args.assistance, 3)
    args.protocol.pop("brief_revision")
    manifest = trial_manifest(args, cell, entry, "messaging-smoke")

    # Isolate the original messaging intervention from later interface changes.
    manifest.pop("interface_revision", None)
    manifest.pop("handoff_revision", None)
    manifest.pop("decision_revision", None)

    def play(version, phase, policy, limit):
        config = dict(manifest, proposal_limit=limit)
        if version == "legacy":
            del config["messaging_revision"]
        path = out / f"{version}-{phase}.jsonl"
        with (path.open("x") as stream, ThreadPoolExecutor(2) as pool, subprocess.Popen(
                [sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as verifier):
            try:
                score = pilot.trial(public, geometry, verifier, host, 0, 2, None, pool, stream,
                                    time.monotonic() + args.seconds, manifest=config, strategies=[PLAN]*2,
                                    sample_turns=limit, policy=policy,
                                    call_log=out / f"calls-{version}-{phase}.jsonl")
            finally:
                verifier.stdin.close()
        events = rows(path)
        audit_full_events(events[0], events)
        return score, events

    views = {}
    for version in ("legacy", "threaded"):
        def setup(_, obs, timeout):
            if obs["agent"] == 0:
                if not obs["action_history"]["turns"]:
                    return dict(action="request_compare", neighbour=1, source=obs["held"][0][0])
                if obs["outgoing_requests"]:
                    views.setdefault(version, obs)
            return dict(action="browse", source="all", search_location="vase first",
                        worksheet_order="inventory order", offset=0)
        play(version, "setup", setup, 6)

    if views["legacy"]["outgoing_requests"] != views["threaded"]["outgoing_requests"]:
        raise ValueError("frozen observations differ on the request being tested")
    (out / "observations.json").write_text(json.dumps(views))
    results = {}
    for version, obs in views.items():
        reply = model_calls.traced(out / "frozen-calls.jsonl", "frozen", version, pilot.ask, host, obs, 180)
        verify_choice(dict(observation=obs, reply=reply))
        results[version] = {"frozen_choice": {k:v for k,v in reply.items() if k != "_audit"}}

    # Reverse the order on the second task. Startup and cache effects still preclude a speed benchmark.
    for version in ("threaded", "legacy"):
        score, events = play(version, "live", lambda h, o, _: pilot.ask(h, o, 180), decisions)
        for event in events:
            if event["type"] == "decision":
                verify_choice(event)
        results[version].update(score=score, actions=[r["kind"] for r in events if r["type"] == "completed"],
                                model_errors=sum(r["type"] == "model_error" for r in events))
    (out / "results.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--host", required=True)
    parser.add_argument("--decisions", type=int, default=6)
    args = parser.parse_args()
    if args.decisions < 1:
        parser.error("decisions must be positive")
    run(args.bundle, args.output, args.host, args.decisions)
