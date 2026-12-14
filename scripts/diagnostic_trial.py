"""Execute a workbench configuration through the same observation and action interface as the study."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

from scripts import logical_pilot as pilot, paired_trials
from scripts.check_paired_trials import rows
from scripts.render_logical_trial import render
from swarm.assembly_protocol import SOLO_GOAL, SINGLE_GOAL, team_goal
from swarm.experiment import Experiment
from swarm import team, team_brief, model_calls
from scripts.workbench_live import LiveGame
from swarm.study import pin
from swarm.skill_notes import record_game_reference, record_skill


def run(root, private, out, host, config, *, solo_series=False, team_series=False, combined=False, grounded=None, render_last=True, game=None):
    start = time.monotonic()
    paired_trials.check_private_directory(private)
    if config.puzzle_seed is not None and (solo_series or team_series):
        raise ValueError("a custom puzzle seed selects one workbench trial")
    if game is not None and (team_series or solo_series or not 1 <= game <= config.iterations):
        raise ValueError("invalid workbench game number or series mode")
    if config.iterations > 1 and game is None:
        raise ValueError("a multi-game workbench run needs a game number")
    length = config.iterations if game is not None else 5
    shared_series = team_series or game is not None
    memory = config.strategy_memory if game is not None else True
    n = game or (config.fracture if config.uses_fixture_selector else 1)
    label = f"{n:02}"
    asset = private / f"fracture-{label}"
    ledger = rows(root / "fractures.jsonl")
    entry = ledger[n - 1]
    if config.puzzle_seed is not None and entry["seed"] != config.puzzle_seed + n - 1:
        raise ValueError("prepared fracture differs from the requested puzzle seed")
    data = (root / f"observations-{label}.json").read_bytes()
    if entry["iteration"] != n or hashlib.sha256(data).hexdigest() != entry["digest"]:
        raise ValueError("fracture digest mismatch")
    if team_series and (solo_series or config.agents < 2 or not 1 <= n <= 5):
        raise ValueError("team series requires multiple agents and fractures 1 through 5")
    series = solo_series or shared_series
    out.mkdir(parents=True, exist_ok=series and n > 1)
    preview = config.preview()
    resume = series and n > 1
    with np.load(asset / "puzzle.npz") as z:
        geometry = {
            k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))
        }
    solo = config.agents == 1
    network = config.network()
    goal = dict(
        single_attempt=True,
        solo_diagnostic=solo,
        group_size=config.agents,
        scoring=SOLO_GOAL if solo else SINGLE_GOAL,
        fit_noise=config.fit_noise,
    )
    # Pin the interface across all five games, including a series started on an earlier revision.
    contract = {"action_contract_revision": 1, "inspection_action": "inspect_edges"}
    if game is not None:
        contract["workbench_memory"] = memory
    series_manual = 4
    if series and n > 1:
        with (out / "trial-01.jsonl").open() as first:
            first_manifest = json.loads(first.readline())["manifest"]
            if shared_series and (first_manifest.get("team_series_length") != length or
                                first_manifest.get("condition") != ("strategy" if memory else "no-memory")):
                raise ValueError("cannot continue a different series")
            if solo_series:
                series_manual = first_manifest["solo_manual_revision"]
            if not first_manifest.get("action_contract_revision"):
                contract = {}
            previous_revision = first_manifest.get("verified_memory", 0)
            if grounded is not None and previous_revision != grounded:
                raise ValueError("cannot change memory revisions mid-series")
            grounded = previous_revision
            combined = bool(first_manifest.get("combined_solo_turn"))
    modern = not solo and (grounded is None or grounded == 9)
    if resume:
        modern = first_manifest.get("scheduler_revision") == 2
    if grounded is None:
        grounded = 3 if solo else 9
    if modern:
        contract.update(team.current_protocol(assistance=config.search_assistance, communication=config.communication))
        if resume and "brief_revision" not in first_manifest:
            contract.pop("brief_revision")
        if "brief_revision" in contract:
            goal["decision_window_s"] = config.decision_seconds
            if shared_series:
                goal["condition"] = "strategy" if memory else "no-memory"
        if resume and "handoff_revision" not in first_manifest:
            contract.pop("handoff_revision")
        if game is not None:
            contract["notebook_revision"] = first_manifest["notebook_revision"] if resume else 3
    if solo and contract and grounded:
        contract["decision_revision"] = 2
    if resume and "decision_revision" not in first_manifest:
        contract.pop("decision_revision", None)
    combined = combined or (solo and grounded >= 3)
    if solo and not solo_series:
        contract["solo_guidance_revision"] = 4
    if grounded:
        contract["verified_memory"] = int(grounded)
    if combined:
        if not solo or (not solo_series and not grounded):
            raise ValueError("Combined decisions require the solo series")
        public = json.loads(data)
        contract.update(combined_solo_turn=1, loose_count=public["shards"] - len(public["anchors"]),
                        anchor_count=len(public["anchors"]), decision_window_s=config.decision_seconds)
    if config.simulated_seconds is not None:
        contract["workbench_horizon_s"] = config.simulated_seconds
    goal.update(contract)
    from swarm.fixtures import load_entry
    if resume:
        # Each invocation runs one game. The first invocation validated every
        # asset. Re-bind the active game against those immutable hashes.
        fixtures = json.loads((out / "study.json").read_bytes())["settings"]["fractures"]
        if len(ledger) != len(fixtures) or any(
            any(pinned.get(k) != v for k, v in raw.items())
            for pinned, raw in zip(fixtures, ledger, strict=True)
        ):
            raise ValueError("fixture list changed during series")
        if load_entry(root, private, fixtures[n-1], n) != fixtures[n-1]:
            raise ValueError("active fixture differs from series")
    else:
        fixtures = [load_entry(root, private, e, i) for i, e in enumerate(ledger, 1)]
    entry = fixtures[n-1]
    metadata = paired_trials.record_model(host, out, resume=resume)
    settings = {k:v for k,v in preview["config"].items() if k != "fracture"}
    study_hash = pin(out / "study.json", dict(config=settings, model=metadata, contract=contract,
                     edges=preview["edges"], series=series, manual=series_manual,
                     fractures=fixtures), resume=resume)
    if not resume:
        (out / "config.json").write_text(json.dumps(preview, indent=2))
    goal["action_history_revision"] = 1
    if solo:
        goal.update(cost_quote_revision=1, inspection_action="inspect_edges")
    previous = [""] * config.agents
    if solo_series:
        if not solo or config.fit_noise != 0.1 or not 1 <= n <= 5:
            raise ValueError("The five-game manual applies to a single agent with 10% fit noise")
        goal.update(solo_manual_revision=series_manual, iteration=n,
                    scoring="Five solo games. Only game five is scored by time to complete the vase.")
        if n > 1:
            if grounded:
                from swarm.verified_memory import read_verified_skill
                scores = rows(out / "scores.jsonl")
                if len(scores) != n - 1:
                    raise ValueError("prior iterations incomplete")
                previous = [read_verified_skill(out, 0, scores)]
            else:
                previous = [(out / "skills/agent-00/vase-repair-skill.md").read_text()]
    if shared_series:
        if not grounded:
            raise ValueError("team series requires receipt-verified memory")
        goal.update(team_series_length=length, single_attempt=False, iteration=n, scoring=team_goal(length),
                    memory_condition="Carry your private strategy across games." if memory else
                                     "Your notebook starts empty each game.")
        if n > 1:
            from swarm.verified_memory import read_verified_skills
            scores = rows(out / "scores.jsonl")
            if len(scores) != n - 1:
                raise ValueError("prior iterations incomplete")
            if memory:
                previous = read_verified_skills(out, range(config.agents), scores)
    if not modern and config.simulated_seconds is not None:
        goal["scoring"] += team.clock_rule(config.simulated_seconds)
    live = LiveGame(out, n if series else 1, json.loads(data), config, preview["edges"],
                    games=length if series else 1)
    discarded_attempts = []
    with ThreadPoolExecutor(min(10, config.agents)) as pool:

        def summaries(phase, previous, feedback, events):
            def write(a):
                return model_calls.traced(out / "calls.jsonl", "planning" if phase=="before" else "reflection",
                    f"{n-1}.{a}", paired_trials.reflect, host,
                    a,
                    previous[a],
                    {**feedback, **(team.planning_goal(goal, config.agents, network[a]) if modern else
                                    dict(goal, neighbours=sorted(network[a])))},
                    events,
                    phase,
                    True,
                    True,
                    True,
                )

            jobs = [pool.submit(write, a) for a in range(config.agents)]
            records = [None] * config.agents
            timed_out = {}
            for a, job in enumerate(jobs):
                try:
                    records[a] = job.result()
                except model_calls.CallError as err:
                    if phase != "after" or err.attempt.get("failure_kind") != "timeout":
                        raise
                    timed_out[a] = err.attempt
            # The single-slot backend may queue reflections past the socket deadline.
            # Retry only missing replies after all original calls have settled.
            for a, attempt in timed_out.items():
                records[a] = dict(write(a), previous_attempts=[attempt])
            prefix = "before" if phase == "before" else "strategy"
            (out / f"{prefix}-{label}.json").write_text(json.dumps(records, indent=1))
            return records

        planning_start = time.monotonic()
        plans = summaries("before", previous, {}, [])
        planning_end = time.monotonic()
        strategy = [r["strategy"] for r in plans]
        manifest = {
            **entry, "study_hash": study_hash,
            **contract,
            "condition": "diagnostic",
            "graph": "prescribed",
            "graph_edges": preview["edges"],
            "decision_budget": None,
            "action_history_revision": 1,
            "single_attempt": True,
            "solo_diagnostic": solo,
            "inventory_visibility": "communicated",
            "full_actions": True,
            "motion_revision": 3,
            "assembly_revision": 2,
            "request_revision": 2,
            "decision_window_s": config.decision_seconds,
            "fit_noise": config.fit_noise,
        }
        if solo:
            manifest.update(cost_quote_revision=1, inspection_action="inspect_edges", inspection_intent=1, pre_action_prediction=True)
        if solo_series:
            from swarm.assembly_protocol import rules_for
            manual = rules_for(goal)
            manifest.update(solo_manual_revision=series_manual, series_length=5,
                            manual_sha256=hashlib.sha256(manual.encode()).hexdigest())
            if n == 1:
                (out / "agent-README.md").write_text(manual)
        if config.puzzle_seed is not None:
            manifest["world_seed"] = entry["seed"]
        if shared_series:
            manifest.update(team_series_length=length, condition="strategy" if memory else "no-memory", single_attempt=False)
        log = out / f"trial-{label}.jsonl"
        with (
            log.open("x") as stream,
            subprocess.Popen(
                [
                    sys.executable,
                    pilot.__file__,
                    "verify",
                    str(asset / "siblings.json"),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            ) as verifier,
        ):
            try:
                score = pilot.trial(
                    json.loads(data),
                    geometry,
                    verifier,
                    host,
                    n - 1,
                    config.agents,
                    None,
                    pool,
                    stream,
                    (planning_start if config.simulated_seconds is not None else time.monotonic()) + config.decision_seconds,
                    observe_event=live.record, discarded_attempts=discarded_attempts,
                    call_log=out / "calls.jsonl",
                    strategies=strategy,
                    manifest=manifest,
                )
            finally:
                verifier.stdin.close()
        events = rows(log)
        # Preserve the measured endpoint even if a later reflection or render fails.
        (out / f"gameplay-{label}.json").write_text(json.dumps(score, indent=2))
        reflection_start = time.monotonic()
        reflections = summaries("after", strategy, score, events)
        reflection_end = time.monotonic()
    for a, r in enumerate(reflections):
        iteration = n if series else 1
        record_skill(out, a, iteration, strategy[a], r["strategy"])
        record_game_reference(out, a, iteration, json.loads(r["request"]["messages"][1]["content"]))
    usage = {}
    phases = {"planning": plans, "reflection": reflections}
    phases["reflection"] = [audit for r in reflections for audit in [*r.get("previous_attempts", []), r]]
    phases["decision"] = [r["reply"]["_audit"] for r in events
                          if r["type"] in ("decision", "cost_review") and "_audit" in r["reply"]]
    if solo:
        phases["prediction"] = [r["reply"]["_audit"] for r in events
                                if r["type"] == "prediction" and "_audit" in r["reply"]]
    phases["decision"].extend(r.get("attempt", {}) for r in events if r["type"] == "model_error")
    phases["decision"].extend(discarded_attempts)
    if discarded_attempts:
        score["calls_after_deadline"] = len(discarded_attempts)
    usage, unknown = model_calls.usage(phases)
    score["calls_with_unknown_usage"] = unknown
    ledger = out / "scores.jsonl"
    previous_total = rows(ledger)[-1]["cumulative_tokens"] if series and n > 1 else 0
    score.update(
        **team_brief.labels(manifest, strategy),
        tokens=usage,
        total_tokens=sum(usage.values()),
        cumulative_tokens=previous_total + sum(usage.values()),
        preflight_seconds=round(planning_start - start, 3),
        planning_seconds=round(planning_end - planning_start, 3),
        reflection_seconds=round(reflection_end - reflection_start, 3),
        compute_seconds=round(time.monotonic() - start, 3),
        scored=not series or n == length,
    )
    with ledger.open("a") as stream:
        stream.write(json.dumps(score) + "\n")
    if render_last and (not series or n == length):
        render(out, asset, 4)
    if game is None or (render_last and n == length):
        (out / "wall-seconds.txt").write_text(str(time.monotonic() - start))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("root", "private", "out", "config"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--grounded", type=int, choices=range(10), nargs="?", const=3,
                        help="pin a harness revision (default for new runs: solo 3, team 9; 0 selects legacy)")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--combined", action="store_true")
    parser.add_argument("--game", type=int, help="one-based iteration of a GUI series")
    parser.add_argument("--team-series", action="store_true")
    parser.add_argument("--solo-series", action="store_true")
    parser.add_argument("--host", default="http://127.0.0.1:11438")
    args = parser.parse_args()
    run(
        args.root,
        args.private,
        args.out,
        args.host,
        Experiment(**json.loads(args.config.read_text())),
        solo_series=args.solo_series, team_series=args.team_series, combined=args.combined, grounded=args.grounded, game=args.game, render_last=not args.no_render,
    )
