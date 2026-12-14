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
from itertools import product

import numpy as np

from scripts import logical_pilot as pilot
from scripts import paired_trials
from scripts.check_paired_trials import audit_full_events, audit_opportunities, replay, rows
from swarm import model_calls, qualification, team, team_brief
from swarm.fitcache import BoundaryCache
from swarm.assembly_protocol import reply_schema
from swarm.search_workspace import worksheet, worksheet_page
from swarm.study import cells, digest, outcomes, pin

CONTROLS = ("first", "uniform", "dimensions", "uniform-physical", "broadcast", "local")
PLAN = 'Next search settings {"worksheet_order":"nearest public dimensions","search_location":"vase first","test_at_or_above":0.8}'


def control_plan(manifest):
    # Historical "first" and "dimensions" used the same ordering.
    if manifest.get("interface_revision") == 3 and manifest.get("policy") == "first":
        return PLAN.replace("nearest public dimensions", "inventory order")
    return PLAN


def navigate(obs):
    props = next(item["properties"] for item in reply_schema(obs)["anyOf"]
                 if item["properties"]["action"]["const"] == "browse")
    return {k: v["const"] if "const" in v else v["minimum"] if k == "offset" else v["enum"][0]
            for k, v in props.items()}


def selector(name, seed):
    """Same page policies as the review, with deterministic fallback for an empty menu."""

    def choose(host, obs, timeout):
        if obs.get("handoff_revision") == 1 and not obs["held"] and "standby" in obs["actions"]:
            # Keep the communicating control active on an empty bench.
            if not (name == "broadcast" and obs["agent"] == 0 and "message" in obs["actions"]):
                return dict(action="standby")
        if name in ("broadcast", "local") and obs["agent"] == 0:
            if name == "broadcast" and "message" in obs["actions"]:
                return dict(action="message", to="all", message="hello")
            if "browse" in obs["actions"]:
                if obs.get("interface_revision") == 3:
                    # Match message duration using a legal local navigation.
                    return navigate(obs)
                return dict(
                    action="browse",
                    source="all",
                    search_location="vase first",
                    worksheet_order="nearest public dimensions",
                    offset=0,
                )
        if name == "uniform-physical":
            choices = []
            for item in reply_schema(obs)["anyOf"]:
                props = item["properties"]
                if props["action"]["const"] in ("snap", "join", "inspect_edges", "split", "check"):
                    values = [p["enum"] if "enum" in p else [p["const"]] for p in props.values()]
                    choices.extend(dict(zip(props, v, strict=True)) for v in product(*values))
            if not choices:
                raise ValueError("no physical control action")
            rng = random.Random(str((seed, obs["agent"], obs["action_history"]["turns"])))
            return rng.choice(choices)
        view = obs
        if name == "dimensions" and ("worksheet" not in obs or obs.get("interface_revision") != 3):
            view = dict(obs, strategy=PLAN)
            view["worksheet"] = worksheet(view)
        page = worksheet_page(view)
        if page:
            rng = random.Random(str((seed, obs["agent"], obs["action_history"]["turns"])))
            op, pair = rng.choice(page) if name == "uniform" else page[0]
            a, b = pair.split(">")
            return dict(action=op, source=a, target=b)
        for item in reply_schema(obs)["anyOf"]:
            props = item["properties"]
            if props["action"]["const"] in ("inspect_edges", "check", "split"):
                return {k: v["const"] if "const" in v else v["enum"][0] for k, v in props.items()}
        raise ValueError("no physical control action")

    return choose


def trial_manifest(args, cell, entry, study_hash):
    policy = args.policy
    live = policy == "model"
    each = getattr(args, "per_agent", None)
    horizon = getattr(args, "horizon", None)
    profile = getattr(args, "protocol", None)
    if profile is None:
        profile = team.matched_profile(args.assistance, getattr(args, "notebook_revision", 3))
    objective = (
        "Maximize the number of correctly attached loose pieces by the end of the team's "
        f"{args.proposals} decision budget."
        if args.proposals
        else "Finish the vase in the least simulated time within the wall budget."
    )
    if each:
        objective = f"Maximize correct attachments within {each} proposals per player."
    if horizon:
        objective = f"Finish as quickly as possible within {horizon} simulated seconds."
    manifest = dict(
        **entry,
        **cell,
        **profile,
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
        decision_budget=each,
        show_budget=bool(each),
        blind_silent=getattr(args, "blind_silent", False),
        hide_reservations=getattr(args, "hide_reservations", False),
        **({"horizon_s": horizon} if horizon else {}),
        single_attempt=True,
        decision_window_s=args.seconds,
        objective=objective,
        study_hash=study_hash,
        proposal_limit=args.proposals,
        policy=None if live else policy,
        fit_noise=args.noise,
    )
    if "brief_revision" in manifest:
        manifest["objective"] = team_brief.objective(manifest)
    return manifest


def play(args, folder, cell, entry, study_hash, *, boundary_cache=None):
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
    from swarm.fixtures import bind

    entry = bind(entry, asset, data)
    manifest = trial_manifest(args, cell, entry, study_hash)
    graph = pilot.trial_graph(n, manifest)
    plans = [control_plan(manifest)] * n
    planning = []
    start = time.monotonic()
    with np.load(asset / "puzzle.npz") as z:
        geo = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
    log = folder / "trial.jsonl"
    with ThreadPoolExecutor(n) as pool:
        if live:

            def plan(a):
                goal = team.planning_goal(manifest, n, graph[a])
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
            if "brief_revision" in manifest:
                from swarm.skill_notes import record_guide
                for agent, plan_record in enumerate(planning):
                    feedback = json.loads(plan_record["request"]["messages"][1]["content"])
                    record_guide(folder, agent, iteration, feedback["mechanics"])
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
                pilot.trial(
                    public,
                    geo,
                    verifier,
                    args.host,
                    iteration - 1,
                    n,
                    manifest["decision_budget"],
                    pool,
                    stream,
                    time.monotonic() + args.seconds,
                    strategies=plans,
                    boundary_cache=boundary_cache,
                    manifest=manifest,
                    sample_turns=args.proposals,
                    call_log=folder / "calls.jsonl",
                    policy=None if live else selector(policy, cell["model_seed"]),
                )
            finally:
                verifier.stdin.close()
    return summarize(rows(log), planning, cell, asset, public, time.monotonic() - start)


def summarize(records, planning, cell, asset, public, elapsed):
    from swarm.study import exposure
    from swarm.verified_memory import verify_terminal

    meta = records[0]["manifest"]
    score = {k: v for k, v in records[-1].items() if k != "type"}
    verify_terminal(records, score)
    policy = meta["policy"] or "model"
    live = policy == "model"
    horizon = meta.get("horizon_s")
    restricted = None
    endpoint = score["correct"]
    if horizon:
        endpoint = sum(
            1 + len(e.get("followers", {}))
            for e in records
            if e["type"] == "completed" and e["kind"] == "snap" and e["result"] and e["end"] <= horizon
        )
        restricted = min(horizon, score["solve_seconds"] if score["solve_seconds"] is not None else horizon)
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
    discarded = [a for e in records if e["type"] == "admission_closed" for a in e.get("unadmitted", [])]
    attempts.extend(discarded)
    usage, unknown = model_calls.usage(dict(planning=planning, decision=attempts))
    strategies = [p["strategy"] for p in planning] if live else [control_plan(meta)] * header["agents"]
    labels = team_brief.labels(meta, strategies) or {"policy": policy}
    return dict(
        **cell,
        **score,
        **outcomes(records),
        usage=usage,
        unknown=unknown,
        **labels,
        fixture=meta["digest"],
        study_hash=meta["study_hash"],
        horizon=horizon,
        restricted_seconds=restricted,
        **exposure(records),
        **({"calls_after_deadline": len(discarded)} if meta.get("admission_revision") == 2 else {}),
        additions_per_1000_tokens=1000 * endpoint / sum(usage.values())
        if sum(usage.values()) and not unknown
        else None,
        endpoint_correct=endpoint,
        progress=endpoint / score["total"],
        counts=counts,
        state=state,
        complete=endpoint == score["total"],
        compute_seconds=elapsed,
        request_states=Counter(r["status"] for r in records if r["type"] == "request_status"),
        rejections=Counter(r["code"] for r in records if r["type"] == "rejected"),
        messages=sum(r["type"] == "completed" and r["kind"] == "message" for r in records),
    )


def contrasts(results):
    """Validate design and pair on block. Refuse partial or contaminated comparisons."""
    if not results or any(
        not r["exposure_ok"] or r.get("model_errors") or r.get("suspended") for r in results
    ):
        raise ValueError("incomplete exposure or model failure, inspect the full block")
    cohort = results[0]
    fixtures = {}
    seen = set()
    designs = {}
    for row in results:
        if any(row.get(k) != cohort.get(k) for k in ("agents", "policy", "study_hash", "horizon")):
            raise ValueError("mixed study configurations")
        block = row["block"]
        if block not in designs:
            designs[block] = cells(row["agents"], block)
        if not any(all(row.get(k) == v for k, v in cell.items()) for cell in designs[block]):
            raise ValueError("cell differs from design")
        key = block, row["degree"], row["family"], row["communication"]
        if key in seen or fixtures.setdefault(block, row.get("fixture")) != row.get("fixture"):
            raise ValueError("duplicate cell or mismatched fixture")
        seen.add(key)
    if len(seen) != 12 * len(designs):
        raise ValueError("incomplete block")
    if cohort.get("fixture") and len(set(fixtures.values())) != len(fixtures):
        raise ValueError("reused fracture")
    report = paired_effects(results, "progress")
    if "complete" in cohort:
        report["completion_probability"] = paired_effects(results, "complete")
        if cohort.get("horizon"):
            report["restricted_solve_seconds"] = paired_effects(results, "restricted_seconds")
        elif all(row["complete"] for row in results):
            report["solve_seconds"] = paired_effects(results, "solve_seconds")
        else:
            report["solve_seconds"] = None
    return report


def paired_effects(results, metric):
    groups = defaultdict(dict)
    for r in results:
        if not r["exposure_ok"]:
            raise ValueError("incomplete exposure, inspect failed block before comparing")
        key = (r["family"], r["degree"], r["communication"])
        block = groups[r["block"]]
        if key in block:
            raise ValueError("duplicate cell")
        block[key] = float(r[metric])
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
                        if c == "full":
                            effects[f"full minus messages {f} k{d}"].append(b[f, d, c] - b[f, d, "messages"])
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


def qualify(args, fixtures, model):
    """Play and replay the solo limit of the same team harness before any live cell."""
    from tempfile import TemporaryDirectory
    from scripts.validity_baselines import play_cell

    folder = args.out / "solo"
    excluded = {entry["digest"] for entry in fixtures}
    with TemporaryDirectory() as directory:
        bundle = Path(directory)
        paired_trials.prepare_fractures(bundle / "public", bundle / "private", qualification.SEED_BASE,
                                       count=qualification.GAMES, shard_count=qualification.SHARDS)
        entries = rows(bundle / "public/fractures.jsonl")
        if any(entry["digest"] in excluded for entry in entries):
            raise ValueError("network fixture overlaps the solo qualification set")
        for i in range(1, qualification.GAMES + 1):
            for policy in qualification.policies(args.assistance):
                path = folder / f"{i:02}" / policy
                # play_cell validates the full observation, commands and terminal
                # score by replay before writing score.json.
                result = play_cell(bundle, path, 1, i, policy, args.host, qualification.PROPOSALS,
                                   assistance=args.assistance, noise=args.noise)
                if policy == "model" and json.loads((path / "model.json").read_bytes()) != model:
                    raise ValueError("model changed during solo qualification")
                print(f"Solo {i}/{qualification.GAMES} {policy} {result['correct']}/{result['total']}", flush=True)
    report = qualification.evidence(folder, args.assistance, excluded)
    (args.out / "qualification.json").write_text(json.dumps(report, indent=2))
    if not report["passed"]:
        raise ValueError("solo qualification failed, network cells withheld. See qualification.json")
    return report


def run(args):
    paired_trials.check_private_directory(args.private)
    from swarm.fixtures import load_entry

    fixtures = rows(args.root / "fractures.jsonl")
    if sum(getattr(args, k, None) is not None for k in ("proposals", "per_agent", "horizon")) > 1:
        raise ValueError("choose one budget mode")
    if getattr(args, "per_agent", None) is not None and args.per_agent <= 0:
        raise ValueError("positive per-agent cap required")
    if getattr(args, "horizon", None) is not None and not 0 < args.horizon < float("inf"):
        raise ValueError("positive finite horizon required")
    if (
        not 1 <= args.blocks <= len(fixtures)
        or args.seconds <= 0
        or (args.proposals is not None and args.proposals <= 0)
    ):
        raise ValueError("invalid fixture count or budget")
    if len({e["digest"] for e in fixtures[: args.blocks]}) != args.blocks:
        raise ValueError("use distinct fractures for independent blocks")
    if args.assistance == "off" and args.policy in ("first", "uniform", "broadcast", "local"):
        raise ValueError("row selectors require an enabled worksheet")
    if not 0 <= args.noise <= 1 or args.seconds > 480:
        raise ValueError("invalid noise or admission window")
    design = [cell for i in range(args.blocks) for cell in cells(args.agents, args.seed + i)]
    fixtures = [load_entry(args.root, args.private, e, i) for i, e in enumerate(fixtures[: args.blocks], 1)]
    for fixture in fixtures:
        label = f"{fixture['iteration']:02}"
        public = (args.root / f"observations-{label}.json").read_bytes()
        if digest(public) != fixture["digest"]:
            raise ValueError("public digest mismatch before study")
        if len(json.loads(public)["anchors"]) != 3:
            raise ValueError("expected exactly three anchors")
    args.out.mkdir(parents=True)
    model = paired_trials.record_model(args.host, args.out) if args.policy == "model" else None
    qualification_result = None
    if args.policy == "model":
        try:
            qualification_result = qualify(args, fixtures, model)
        except Exception as error:
            (args.out / "failure.json").write_text(json.dumps(dict(phase="solo", error=str(error))))
            raise
    key = pin(
        args.out / "study.json",
        dict(
            model=model,
            **({"qualification": qualification_result} if qualification_result else {}),
            cells=design,
            fixtures=fixtures[: args.blocks],
            policy=args.policy,
            notebook_revision=getattr(args, "notebook_revision", 3),
            assistance=args.assistance,
            proposals=args.proposals,
            per_agent=getattr(args, "per_agent", None),
            horizon=getattr(args, "horizon", None),
            blind_silent=getattr(args, "blind_silent", False),
            hide_reservations=getattr(args, "hide_reservations", False),
            seconds=args.seconds,
            noise=args.noise,
        ),
    )
    try:
        collect(args, design, fixtures, key)
        report = analyze(args.out, args.root, args.private)
    except Exception as error:
        (args.out / "failure.json").write_text(
            json.dumps({"error": str(error), "type": type(error).__name__})
        )
        raise
    (args.out / "contrasts.json").write_text(json.dumps(report, indent=2))


def collect(args, design, fixtures, key):
    # Warm geometry must not buy extra decisions in a timed or live arm.
    fixed = args.proposals or getattr(args, "per_agent", None) or getattr(args, "horizon", None)
    cache = BoundaryCache() if fixed and args.policy != "model" else None
    with (args.out / "scores.jsonl").open("x") as ledger:
        for i, cell in enumerate(design):
            result = play(args, args.out / f"cell-{i:04}", cell, fixtures[cell["block"] - args.seed],
                          key, boundary_cache=cache)
            print(json.dumps(result), file=ledger, flush=True)


def analyze(out, root, private):
    """Replay every planned cell before aggregating. Compare reconstructed rows to the ledger."""
    settings = json.loads((out / "study.json").read_bytes())["settings"]
    if settings["policy"] == "model" and settings.get("protocol", {}).get("decision_revision") == 2:
        report = qualification.evidence(out / "solo", settings["assistance"],
                                        {entry["digest"] for entry in settings["fixtures"]})
        if (not report["passed"] or report != settings.get("qualification")
                or report != json.loads((out / "qualification.json").read_bytes())):
            raise ValueError("solo qualification failed or evidence changed")
    observed = rows(out / "scores.jsonl")
    design = settings["cells"]
    if len(observed) != len(design) or not design:
        raise ValueError("incomplete study")
    results = []
    # Independent cold cache. Never trust measurements from the generation pass.
    cache = BoundaryCache()
    first = min(cell["block"] for cell in design)
    for i, (cell, row) in enumerate(zip(design, observed, strict=True)):
        entry = settings["fixtures"][cell["block"] - first]
        folder = out / f"cell-{i:04}"
        label = f"{entry['iteration']:02}"
        public = json.loads((root / f"observations-{label}.json").read_bytes())
        asset = private / f"fracture-{label}"
        plans = json.loads((folder / "plans.json").read_bytes())
        live = settings["policy"] == "model"
        notes = [p["strategy"] for p in plans] if live else plans
        log = folder / "trial.jsonl"
        header, _, _ = replay(log, asset, public, notes, None, boundary_cache=cache)
        if (
            any(header["manifest"].get(k) != v for k, v in cell.items())
            or header["manifest"]["digest"] != entry["digest"]
        ):
            raise ValueError("cell or fixture out of order")
        actual = summarize(rows(log), plans if live else [], cell, asset, public, row["compute_seconds"])
        if json.loads(json.dumps(actual)) != row:
            raise ValueError("score ledger differs from replayed outcome")
        results.append(actual)
    return contrasts(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "private", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--agents", type=int, default=14)
    parser.add_argument("--blocks", type=int, default=1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--policy", choices=("model", *CONTROLS), default="first")
    parser.add_argument("--assistance", choices=("optional", "off"), default="optional")
    budget = parser.add_mutually_exclusive_group()
    budget.add_argument("--proposals", type=int, help="exact global proposal cap")
    budget.add_argument("--per-agent", type=int, help="equal proposal cap per player")
    budget.add_argument("--horizon", type=float, help="common simulated time endpoint in seconds")
    parser.add_argument("--blind-silent", action="store_true")
    parser.add_argument("--hide-reservations", action="store_true")
    parser.add_argument("--seconds", type=int, default=260)
    parser.add_argument("--host", default="http://127.0.0.1:11443")
    parser.add_argument("--noise", type=float, default=0.1)
    parser.add_argument("--verify", action="store_true", help="verify existing results without inference")
    parser.set_defaults(notebook_revision=3)
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(analyze(args.out, args.root, args.private), indent=2))
    else:
        run(args)
