"""Matched fresh-fracture study. Scripted controls run entirely offline."""

import argparse
import json
import random
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from scripts import logical_pilot as pilot
from scripts import paired_trials
from scripts.check_paired_trials import audit_full_events, audit_opportunities, rows
from swarm import model_calls, team
from swarm.search_workspace import worksheet, worksheet_page
from swarm.study import cells, digest, outcomes, pin

PLAN = 'Next search settings {"worksheet_order":"nearest public dimensions","search_location":"vase first","test_at_or_above":0.8}'


def selector(name, seed):
    """Same page policies as the review, with deterministic fallback for an empty menu."""

    def choose(host, obs, timeout):
        view = obs
        if name == "dimensions":
            view = dict(obs, strategy=PLAN)
            view["worksheet"] = worksheet(view)
        page = worksheet_page(view)
        if page:
            rng = random.Random(str((seed, obs["agent"], obs["action_history"]["turns"])))
            op, pair = rng.choice(page) if name == "uniform" else page[0]
            a, b = pair.split(">")
            return dict(action=op, source=a, target=b)
        from swarm.assembly_protocol import reply_schema

        for item in reply_schema(obs)["anyOf"]:
            props = item["properties"]
            if props["action"]["const"] in ("inspect_edges", "check", "split"):
                return {k: v["const"] if "const" in v else v["enum"][0] for k, v in props.items()}
        raise ValueError("no physical control action")

    return choose


def play(args, folder, cell, entry, study_hash):
    iteration = entry["iteration"]
    data = (args.root / f"observations-{iteration:02}.json").read_bytes()
    if digest(data) != entry["digest"]:
        raise ValueError("fixture hash mismatch")
    public = json.loads(data)
    asset = args.private / f"fracture-{iteration:02}"
    n = cell["agents"]
    folder.mkdir()
    policy = args.policy
    live = policy == "model"
    profile = team.protocol(communication=cell["communication"], assistance=args.assistance)
    objective = (
        "Maximize the number of correctly attached loose pieces by the end of the team's "
        f"{args.proposals} decision budget."
        if args.proposals
        else "Finish the vase in the least simulated time within the wall budget."
    )
    manifest = dict(
        **entry,
        **cell,
        **{k: v for k, v in profile.items() if k != "communication"},
        graph="prescribed",
        full_actions=True,
        motion_revision=3,
        assembly_revision=2,
        request_revision=2,
        inventory_visibility="communicated",
        action_contract_revision=1,
        action_history_revision=1,
        inspection_action="inspect_edges",
        verified_memory=9,
        decision_budget=None,
        single_attempt=True,
        decision_window_s=args.seconds,
        objective=objective,
        study_hash=study_hash,
        proposal_limit=args.proposals,
        policy=None if live else policy,
        fit_noise=args.noise,
    )
    graph = pilot.trial_graph(n, manifest)
    plans = [PLAN] * n
    planning = []
    start = time.monotonic()
    with np.load(asset / "puzzle.npz") as z:
        geo = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
    log = folder / "trial.jsonl"
    with ThreadPoolExecutor(n) as pool:
        if live:

            def plan(a):
                goal = dict(
                    profile,
                    action_history_revision=1,
                    action_contract_revision=1,
                    verified_memory=9,
                    single_attempt=True,
                    group_size=n,
                    scoring=objective,
                    neighbours=sorted(graph[a]),
                    fit_noise=args.noise,
                    inspection_action="inspect_edges",
                )
                return model_calls.traced(
                    folder / "calls.jsonl",
                    "planning",
                    a,
                    paired_trials.reflect,
                    args.host,
                    a,
                    "",
                    goal,
                    [],
                    "before",
                    True,
                    True,
                    True,
                )

            planning = list(pool.map(plan, range(n)))
            plans = [p["strategy"] for p in planning]
        (folder / "plans.json").write_text(json.dumps(planning or plans))
        with (
            log.open("x") as stream,
            subprocess.Popen(
                [sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            ) as verifier,
        ):
            try:
                score = pilot.trial(
                    public,
                    geo,
                    verifier,
                    args.host,
                    iteration - 1,
                    n,
                    None,
                    pool,
                    stream,
                    time.monotonic() + args.seconds,
                    strategies=plans,
                    manifest=manifest,
                    sample_turns=args.proposals,
                    call_log=folder / "calls.jsonl",
                    policy=None if live else selector(policy, cell["model_seed"]),
                )
            finally:
                verifier.stdin.close()
    records = rows(log)
    header = records[0]
    counts, state = audit_full_events(header, records)
    audit_opportunities(header, records, asset, public)
    attempts = (
        [
            r["reply"]["_audit"] if r["type"] == "decision" else r.get("attempt", {})
            for r in records
            if r["type"] in ("decision", "model_error")
        ]
        if live
        else []
    )
    usage, unknown = model_calls.usage(dict(planning=planning, decision=attempts))
    return dict(
        **cell,
        **score,
        **outcomes(records),
        usage=usage,
        unknown=unknown,
        policy=policy,
        fixture=entry["digest"],
        model_errors=sum(e["type"] == "model_error" for e in records),
        additions_per_1000_tokens=1000 * score["correct"] / sum(usage.values())
        if sum(usage.values()) and not unknown
        else None,
        progress=score["correct"] / score["total"],
        counts=counts,
        state=state,
        complete=score["solve_seconds"] is not None,
        exposure_ok=not args.proposals or score["stop"] in ("sample_complete", "solved"),
        compute_seconds=time.monotonic() - start,
        opportunities=Counter(r["agent"] for r in records if r["type"] in ("decision", "model_error")),
        request_states=Counter(r["status"] for r in records if r["type"] == "request_status"),
        rejections=Counter(r["code"] for r in records if r["type"] == "rejected"),
        messages=sum(r["type"] == "completed" and r["kind"] == "message" for r in records),
    )


def contrasts(results):
    """Paired block contrasts. Never silently drop truncated arms."""
    groups = defaultdict(dict)
    for r in results:
        if not r["exposure_ok"]:
            raise ValueError("incomplete exposure, inspect failed block before comparing")
        key = (r["family"], r["degree"], r["communication"])
        block = groups[r["block"]]
        if key in block:
            raise ValueError("duplicate cell")
        block[key] = r["progress"]
    effects = defaultdict(list)
    for b in groups.values():
        for c in ("silent", "messages", "full"):
            shifts = []
            for d in (4, 6):
                diff = b["random_regular", d, c] - b["lattice", d, c]
                effects[f"{c} regular minus lattice k{d}"].append(diff)
                shifts.append(diff)
                if c != "silent":
                    for f in ("random_regular", "lattice"):
                        effects[f"{c} minus silent {f} k{d}"].append(b[f, d, c] - b[f, d, "silent"])
            for f in ("random_regular", "lattice"):
                effects[f"{c} k6 minus k4 {f}"].append(b[f, 6, c] - b[f, 4, c])
            effects[f"{c} interaction"].append(shifts[1] - shifts[0])
    rng = np.random.default_rng(173)
    report = {}
    for name, x in effects.items():
        interval = None
        if len(x) > 1:
            draws = rng.choice(x, size=(5000, len(x))).mean(axis=1)
            interval = np.quantile(draws, [0.025, 0.975]).tolist()
        report[name] = dict(blocks=len(x), mean=statistics.mean(x), bootstrap95=interval)
    return report


def run(args):
    paired_trials.check_private_directory(args.private)
    fixtures = rows(args.root / "fractures.jsonl")
    if (
        not 1 <= args.blocks <= len(fixtures)
        or args.seconds <= 0
        or (args.proposals is not None and args.proposals <= 0)
    ):
        raise ValueError("invalid fixture count or budget")
    if len({e["digest"] for e in fixtures[: args.blocks]}) != args.blocks:
        raise ValueError("use distinct fractures for independent blocks")
    if args.assistance == "off" and args.policy in ("first", "uniform"):
        raise ValueError("row selectors require an enabled worksheet")
    if not 0 <= args.noise <= 1 or args.seconds > 480:
        raise ValueError("invalid noise or admission window")
    design = [cell for i in range(args.blocks) for cell in cells(args.agents, args.seed + i)]
    for fixture in fixtures[: args.blocks]:
        label = f"{fixture['iteration']:02}"
        public = (args.root / f"observations-{label}.json").read_bytes()
        if digest(public) != fixture["digest"]:
            raise ValueError("public digest mismatch before study")
        if len(json.loads(public)["anchors"]) != 3:
            raise ValueError("expected exactly three anchors")
    args.out.mkdir(parents=True)
    model = paired_trials.record_model(args.host, args.out) if args.policy == "model" else None
    key = pin(
        args.out / "study.json",
        dict(
            model=model,
            cells=design,
            fixtures=fixtures[: args.blocks],
            policy=args.policy,
            assistance=args.assistance,
            proposals=args.proposals,
            seconds=args.seconds,
            noise=args.noise,
        ),
    )
    with (args.out / "scores.jsonl").open("x") as ledger:
        for i, cell in enumerate(design):
            result = play(args, args.out / f"cell-{i:04}", cell, fixtures[cell["block"] - args.seed], key)
            print(json.dumps(result), file=ledger, flush=True)
    (args.out / "contrasts.json").write_text(json.dumps(contrasts(rows(args.out / "scores.jsonl")), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "private", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--agents", type=int, default=14)
    parser.add_argument("--blocks", type=int, default=1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--policy", choices=("model", "first", "uniform", "dimensions"), default="first")
    parser.add_argument("--assistance", choices=("optional", "off"), default="optional")
    parser.add_argument("--proposals", type=int, help="exact global cap. Omit for wall admission")
    parser.add_argument("--seconds", type=int, default=260)
    parser.add_argument("--host", default="http://127.0.0.1:11443")
    parser.add_argument("--noise", type=float, default=0.1)
    run(parser.parse_args())
