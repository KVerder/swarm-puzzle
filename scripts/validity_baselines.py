"""Paired competence pilots on the current team interface, including its one-player limit."""

import argparse
import json
import random
from pathlib import Path
from types import SimpleNamespace

import networkx as nx

from scripts import network_study as study
from scripts import paired_trials
from scripts.check_paired_trials import replay, rows
from swarm import model_calls
from swarm.fixtures import load_entry
from swarm.study import draws, metrics, pin

COHORTS = ((1, 10), (2, 20), (1, 20), (1, 45), (5, 30))
POLICIES = ("model", "first", "dimensions", "uniform-physical")


def play_cell(
    bundle,
    out,
    agents,
    number,
    policy,
    host,
    proposals,
    *,
    graph=None,
    block=None,
    channel="full",
    assistance="optional",
    **overrides,
):
    public, private = bundle / "public", bundle / "private"
    ledger = rows(public / "fractures.jsonl")
    entry = load_entry(public, private, ledger[number - 1], number)
    graph = nx.path_graph(agents) if graph is None else graph
    block = 51000 + number if block is None else block
    cell = dict(
        block=block,
        agents=agents,
        family="pilot",
        graph_edges=sorted(sorted(e) for e in graph.edges),
        metrics=metrics(graph),
        communication=channel,
        **draws(agents, block),
    )
    args = SimpleNamespace(
        root=public,
        private=private,
        policy=policy,
        host=host,
        assistance=assistance,
        **{
            "proposals": proposals,
            "seconds": 480,
            "noise": 0.1,
            "notebook_revision": 3,
            **overrides,
        },
    )
    settings = {
        k: v for k, v in vars(args).items() if k not in ("root", "private", "host")
    }
    out.mkdir(parents=True)
    model = paired_trials.record_model(host, out) if policy == "model" else None
    fixtures = [*ledger]
    fixtures[number - 1] = entry
    key = pin(
        out / "study.json",
        dict(**settings, cells=[cell], model=model, fixtures=fixtures),
    )
    game = out / "game"
    result = study.play(args, game, cell, entry, key)
    plans = json.loads((game / "plans.json").read_bytes())
    notes = [p["strategy"] for p in plans] if policy == "model" else plans
    replay(
        game / "trial.jsonl",
        private / f"fracture-{number:02}",
        json.loads((public / f"observations-{number:02}.json").read_bytes()),
        notes,
        None,
    )
    (out / "score.json").write_text(json.dumps(result, indent=2))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument(
        "fixtures",
        type=Path,
        help="owner-only directory outside checkout for held-out puzzles",
    )
    cli.add_argument("--host", default="http://127.0.0.1:11443")
    cli.add_argument("--prepare", action="store_true")
    cli.add_argument("--controls", action="store_true")
    cli.add_argument("--cohort", choices=[f"{a}x{s}" for a, s in COHORTS])
    args = cli.parse_args()
    if args.prepare:
        args.fixtures.mkdir(mode=0o700, parents=True, exist_ok=True)
        paired_trials.check_private_directory(args.fixtures)
        for shards in sorted({s for _, s in COHORTS}):
            bundle = args.fixtures / str(shards)
            if bundle.exists():
                raise FileExistsError(bundle)
            paired_trials.prepare_fractures(
                bundle / "public",
                bundle / "private",
                620000 + shards * 1000,
                count=10,
                shard_count=shards,
            )
        return
    for agents, shards in COHORTS:
        name = f"{agents}x{shards}"
        if args.cohort and name != args.cohort:
            continue
        policies = POLICIES[1:] if args.controls else ("model",)
        for n in range(1, 11):
            order = list(policies)
            random.Random(n).shuffle(order)
            for policy in order:
                folder = args.out / name / f"{n:02}" / policy
                if any((folder / f).exists() for f in ("score.json", "failure.json")):
                    continue
                try:
                    result = play_cell(
                        args.fixtures / str(shards),
                        folder,
                        agents,
                        n,
                        policy,
                        args.host,
                        proposals=6 * (shards - 3),
                    )
                except model_calls.CallError as error:
                    (folder / "failure.json").write_text(
                        json.dumps(
                            {"error": str(error), "phase": error.attempt["phase"]}
                        )
                    )
                    print(name, n, policy, "failed", str(error), flush=True)
                    continue
                print(
                    name,
                    n,
                    policy,
                    result["correct"],
                    result["total"],
                    result["stop"],
                    flush=True,
                )


if __name__ == "__main__":
    main()
