"""Offline feasibility control. Every choice is computed inside the baseline agent from its own prompt."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import math
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

import numpy as np

from scripts import logical_pilot as pilot


def baseline(host, observation, timeout):
    failed = {tuple(pair) for pair in observation["own_failed_snaps"]}
    readings = {(a, b): val for a, b, val in observation["own_fit_readings"]}
    candidates = []
    for a, area, perimeter in observation["held"]:
        for b, other_area, other_perimeter in observation["on_vase"]:
            if (a, b) in failed:
                continue
            mismatch = abs(math.log(max(area, 0.001) / max(other_area, 0.001)))
            mismatch += abs(math.log(max(perimeter, 0.001) / max(other_perimeter, 0.001)))
            candidates.append((mismatch, a, b))
    if not candidates:
        return {"action": "message", "message": "No available held-to-vase pair."}
    measured = [(readings[a, b], a, b) for _, a, b in candidates if (a, b) in readings]
    untested = [(d, a, b) for d, a, b in candidates if (a, b) not in readings]
    if measured and (max(measured)[0] >= 0.8 or not untested):
        _, a, b = max(measured)
        return {"action": "snap", "source": a, "target": b}
    _, a, b = min(untested)
    return {"action": "fit", "source": a, "target": b}


def run(root, private, out, agents=3, motion_revision=2, iteration=None, assembly_revision=2):
    entries = [json.loads(line) for line in (root / "fractures.jsonl").read_text().splitlines()]
    scores = []
    with ThreadPoolExecutor(agents) as pool, patch.object(pilot, "ask", baseline):
        for i, entry in enumerate(entries):
            if iteration is not None and i + 1 != iteration:
                continue
            n = f"{i + 1:02}"
            public = json.loads((root / f"observations-{n}.json").read_text())
            asset = private / f"fracture-{n}"
            with np.load(asset / "puzzle.npz") as z:
                geo = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
            with subprocess.Popen(
                [sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as v:
                try:
                    log = out / f"baseline-{n}.jsonl.gz"
                    with gzip.open(log, "xt", compresslevel=1) as stream:
                        score = pilot.trial(
                            public,
                            geo,
                            v,
                            "",
                            i,
                            agents,
                            None,
                            pool,
                            stream,
                            time.monotonic() + 60,
                            manifest={
                                **entry,
                                "full_actions": True,
                                "motion_revision": motion_revision,
                                "assembly_revision": assembly_revision if motion_revision >= 3 else 1,
                                "request_revision": 2 if motion_revision >= 3 and assembly_revision >= 2 else 1,
                                "policy": "observable baseline",
                            },
                        )
                finally:
                    v.stdin.close()
            with gzip.open(log, "rt") as stream:
                counts = Counter(
                    (r["kind"], str(r.get("result")))
                    for r in map(json.loads, stream)
                    if r["type"] == "completed"
                )
            scores.append(
                {
                    **score,
                    "controller": "scripted observable baseline",
                    "wrong_snaps": counts["snap", "False"],
                    "fits": sum(c for (action, _), c in counts.items() if action == "fit"),
                }
            )
    (out / "baseline-results.json").write_text(json.dumps(scores, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "private", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--agents", type=int, default=3)
    parser.add_argument("--motion-revision", type=int, choices=(2,3), default=2)
    parser.add_argument("--assembly-revision", type=int, choices=(1, 2), default=2)
    parser.add_argument("--iteration", type=int, choices=range(1,11))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True)
    run(args.root, args.private, args.out, args.agents, args.motion_revision, args.iteration, args.assembly_revision)
