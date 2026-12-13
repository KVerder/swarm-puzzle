"""Run paired fresh-fracture trials with stateless model calls and explicit strategy memory."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import Request, urlopen

import numpy as np

from swarm.full_actions import RULES
from scripts import logical_pilot as pilot
from scripts.audit_logical_trials import audit
from scripts.render_logical_trial import render


def reflect(host, agent, previous, score, events, show_budget=False, phase="after", full=False):
    outcomes = Counter(
        (r["kind"], str(r.get("result", "")))
        for r in events
        if r["type"] == "completed" and r["agent"] == agent and r["kind"] != "message"
    )
    feedback = {
        "previous_strategy": previous,
        "team_score": score,
        "outcomes": [[kind, result, n] for (kind, result), n in outcomes.items()],
    }
    if show_budget:
        feedback["scoring"] = (
            "The team earns one point per correct placement. Each new trial resets the fixed "
            "turn budget. Waiting consumes a turn and never replenishes that budget."
        )
    request = {
        "model": pilot.MODEL,
        "stream": False,
        "options": {"temperature": 0, "num_predict": 100},
        "messages": [
            {
                "role": "system",
                "content": "Write a short general strategy for the next fresh fracture. "
                "Use your feedback. Omit piece IDs, face IDs, and specific placements.",
            },
            {"role": "user", "content": json.dumps(feedback)},
        ],
    }
    if full:
        feedback["mechanics"] = RULES
        feedback["your_prior_summary"] = previous
        feedback["phase"] = phase
        feedback["your_observed_outcomes"] = [
            {k: row[k] for k in ("type", "kind", "result", "reason", "text", "recipients") if k in row}
            for row in events
            if row.get("agent") == agent and row["type"] in ("completed", "rejected")
        ]
        system = (
            "Summarise your intended strategy for this run, including how you intend to communicate."
            if phase == "before"
            else "Summarise what you actually did, the outcome and what you would do on the next fresh fracture."
        )
        request["messages"] = [
            {"role": "system", "content": system + " Use a few sentences. Omit shard and face IDs."},
            {"role": "user", "content": json.dumps(feedback)},
        ]
        request["options"].update(seed=42, num_predict=140)
    with urlopen(
        Request(host + "/api/chat", json.dumps(request).encode(), {"Content-Type": "application/json"}),
        timeout=60,
    ) as response:
        packet = json.load(response)
    note = re.sub(r"\b\d+\.\d+\b", "[number]", packet["message"]["content"])[:600]
    return {"agent": agent, "phase": phase, "request": request, "response": packet, "strategy": note}


def check_private_directory(private):
    workspace = Path(__file__).resolve().parents[1]
    if private.resolve().is_relative_to(workspace):
        raise ValueError("choose a private asset directory outside the workspace")
    if private.stat().st_uid != os.getuid() or private.stat().st_mode & 0o077:
        raise ValueError("private asset directory must be owned by you and restricted to you")


def record_model(host, root):
    with urlopen(host + "/api/tags", timeout=15) as response:
        installed = json.load(response)["models"]
    model = next((m for m in installed if m["name"] == pilot.MODEL), None)
    if not model or model["digest"] != pilot.MODEL_ID:
        raise ValueError("installed model differs from the build recorded in trial headers")
    with urlopen(
        Request(
            host + "/api/show",
            json.dumps({"model": pilot.MODEL}).encode(),
            {"Content-Type": "application/json"},
        ),
        timeout=15,
    ) as response:
        info = json.load(response)["model_info"]
    metadata = {k: model[k] for k in ("name", "digest", "size", "details")}
    metadata["parameter_count"] = info["general.parameter_count"]
    (root / "model.json").write_text(json.dumps(metadata, indent=2))


def prepare_fractures(root, private, seed_base):
    import networkx as nx
    from swarm.asset import build_puzzle, load_vase, save_puzzle

    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    check_private_directory(private)
    root.mkdir(parents=True, exist_ok=True)
    vase = load_vase("polyhaven-antique-ceramic-vase-01.glb")
    with (root / "fractures.jsonl").open("x") as manifest:
        for iteration in range(1, 11):
            # Separate seed sequences keep regeneration independent across trials.
            for attempt in range(100):
                seed = seed_base + iteration + 10 * attempt
                puzzle = build_puzzle(vase, 30, 0.0, seed)
                graph = nx.Graph()
                graph.add_nodes_from(s.id for s in puzzle.shards)
                graph.add_edges_from((a, b) for a, fa, b, fb in puzzle.adjacency)
                if (
                    len(graph) == 30
                    and nx.is_connected(graph)
                    and len(puzzle.true_partner()) == sum(len(s.faces) for s in puzzle.shards)
                ):
                    break
            else:
                raise ValueError(f"no eligible fracture found for iteration {iteration}")
            asset = private / f"fracture-{iteration:02}"
            asset.mkdir()
            save_puzzle(puzzle, asset)
            public = root / f"observations-{iteration:02}.json"
            pilot.prepare(asset, asset / "siblings.json", public)
            print(
                json.dumps(
                    {
                        "iteration": iteration,
                        "seed": seed,
                        "digest": hashlib.sha256(public.read_bytes()).hexdigest(),
                    }
                ),
                file=manifest,
                flush=True,
            )


def run(root, private, host, decisions, show_budget=False, full=True):
    manifest = [json.loads(l) for l in (root / "fractures.jsonl").read_text().splitlines()]
    if len(manifest) != 10 or len({r["digest"] for r in manifest}) != 10:
        raise ValueError("ten unique validated fractures required")
    check_private_directory(private)
    record_model(host, root)
    start = time.monotonic()
    for condition in ("strategy", "no-memory"):
        out = root / condition
        out.mkdir()
        notes = [""] * 3
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i, entry in enumerate(manifest):
                asset = private / f"fracture-{i + 1:02}"
                public_file = root / f"observations-{i + 1:02}.json"
                if hashlib.sha256(public_file.read_bytes()).hexdigest() != entry["digest"]:
                    raise ValueError("fracture digest mismatch")
                public = json.loads(public_file.read_text())
                with np.load(asset / "puzzle.npz") as geometry_file:
                    geom = {k: geometry_file[k] for k in geometry_file.files if k.endswith(("_pose", "_V"))}
                current = notes
                if full:
                    pre = list(
                        pool.map(
                            lambda a: reflect(
                                host, a, notes[a], {"turns": decisions}, [], True, "before", True
                            ),
                            range(3),
                        )
                    )
                    (out / f"before-{i + 1:02}.json").write_text(json.dumps(pre, indent=1))
                    current = [r["strategy"] for r in pre]
                log = out / f"trial-{i + 1:02}.jsonl"
                with subprocess.Popen(
                    [sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
                    text=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                ) as verifier:
                    try:
                        with log.open("x") as stream:
                            score = pilot.trial(
                                public,
                                geom,
                                verifier,
                                host,
                                i,
                                3,
                                decisions,
                                pool,
                                stream,
                                start + 1750,
                                strategies=current,
                                manifest={
                                    **entry,
                                    "condition": condition,
                                    "decision_budget": decisions,
                                    "show_budget": show_budget or full,
                                    "full_actions": full,
                                    "motion_revision": 2,
                                },
                            )
                    finally:
                        verifier.stdin.close()
                events = [json.loads(l) for l in log.read_text().splitlines()]
                reflections = list(
                    pool.map(
                        lambda a: reflect(
                            host, a, current[a], score, events, show_budget or full, "after", full
                        ),
                        range(3),
                    )
                )
                (out / f"strategy-{i + 1:02}.json").write_text(json.dumps(reflections, indent=1))
                if condition == "strategy":
                    notes = [r["strategy"] for r in reflections]
                with (out / "scores.jsonl").open("a") as stream:
                    print(json.dumps(score), file=stream)
                print(condition, score, flush=True)
        (out / "audit.json").write_text(json.dumps(audit(out), indent=2))
        render(out, private / "fracture-10", 4)
    (root / "wall-seconds.txt").write_text(str(time.monotonic() - start))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11435")
    parser.add_argument("--decisions", type=int, default=16)
    parser.add_argument("--prepare", action="store_true", help="generate 10 assets and exit")
    parser.add_argument("--seed-base", type=int, default=60000)
    parser.add_argument(
        "--show-budget", action="store_true", help="include scoring and remaining turns in observations"
    )
    parser.add_argument(
        "--limited-interface", action="store_true", help="reproduce the historical independent pilot"
    )
    args = parser.parse_args()
    if args.prepare:
        prepare_fractures(args.root, args.private, args.seed_base)
    else:
        run(args.root, args.private, args.host, args.decisions, args.show_budget, not args.limited_interface)
