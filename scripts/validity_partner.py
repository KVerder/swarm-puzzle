"""Matched helper opportunities with a scripted requester and one live recipient choice."""

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from scripts import logical_pilot as pilot
from scripts import network_study as study
from scripts import paired_trials
from scripts.check_paired_trials import audit_full_events, rows
from swarm import model_calls, team
from swarm.fixtures import load_entry


def browse():
    return {
        "action": "browse",
        "source": "all",
        "search_location": "vase first",
        "worksheet_order": "nearest public dimensions",
        "offset": 0,
    }


def run(bundle, out, host, count=5):
    public, private = bundle / "public", bundle / "private"
    paired_trials.check_private_directory(private)
    out.mkdir(parents=True)
    paired_trials.record_model(host, out)
    for n, entry in enumerate(rows(public / "fractures.jsonl")[:count], 1):
        entry = load_entry(public, private, entry, n)
        asset = private / f"fracture-{n:02}"
        data = json.loads((public / f"observations-{n:02}.json").read_bytes())
        with np.load(asset / "puzzle.npz") as saved:
            geo = {
                k: saved[k]
                for k in saved.files
                if k.endswith(("_pose", "_V", "_seg0", "_seg1"))
            }
        for busy in (False, True) if n % 2 else (True, False):
            log = out / f"{n:02}-{'busy' if busy else 'free'}.jsonl"

            def choose(_, obs, timeout, *, busy=busy, log=log):
                turn, actor = obs["action_history"]["turns"], obs["agent"]
                if actor == 0 and turn == 0:
                    return {
                        "action": "request_compare",
                        "neighbour": 1,
                        "source": obs["held"][0][0],
                        "target": obs["on_vase"][0][0],
                    }
                if actor == 0 and turn == 1 and busy:
                    return {
                        "action": "inspect_edges",
                        "source": obs["held"][0][0],
                        "target": obs["on_vase"][0][0],
                    }
                if actor == 1 and turn == 2:
                    assert len(obs["requests"]) == 1
                    return model_calls.traced(
                        out / "calls.jsonl",
                        "helper",
                        log.stem,
                        pilot.ask,
                        host,
                        obs,
                        timeout,
                    )
                return browse()

            manifest = dict(
                **entry,
                **team.protocol(),
                single_attempt=True,
                graph_edges=[[0, 1]],
                full_actions=True,
                motion_revision=3,
                assembly_revision=2,
                request_revision=2,
                action_history_revision=1,
                inventory_visibility="communicated",
                inspection_action="inspect_edges",
                action_contract_revision=1,
                verified_memory=9,
            )
            with (
                log.open("x") as stream,
                ThreadPoolExecutor(2) as pool,
                subprocess.Popen(
                    [
                        sys.executable,
                        pilot.__file__,
                        "verify",
                        str(asset / "siblings.json"),
                    ],
                    text=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                ) as verifier,
            ):
                try:
                    pilot.trial(
                        data,
                        geo,
                        verifier,
                        host,
                        n - 1,
                        2,
                        3,
                        pool,
                        stream,
                        time.monotonic() + 100,
                        strategies=[study.PLAN] * 2,
                        manifest=manifest,
                        policy=choose,
                    )
                finally:
                    verifier.stdin.close()
            records = rows(log)
            audit_full_events(records[0], records)
            choices = [
                e for e in records if e["type"] == "decision" and "_audit" in e["reply"]
            ]
            if len(choices) != 1:
                raise ValueError("missing recipient choice")
            choice = choices[0]
            occupied = any(
                e["type"] == "scheduled"
                and 0 in e["participants"]
                and e["start"] < choice["time"] < e["end"]
                for e in records
            )
            assert occupied == busy
            with (out / "summary.jsonl").open("a") as stream:
                print(
                    json.dumps(
                        {
                            "game": n,
                            "busy": busy,
                            "time": choice["time"],
                            "choice": choice["reply"]["action"],
                            "statuses": [
                                e["status"]
                                for e in records
                                if e["type"] == "request_status"
                            ],
                        }
                    ),
                    file=stream,
                )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--host", default="http://127.0.0.1:11443")
    args = cli.parse_args()
    run(args.bundle, args.out, args.host)
