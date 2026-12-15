"""One instrumented public game for a frozen-work comparison. Never admission."""

import argparse
import json
import time
from pathlib import Path

import networkx as nx

from scripts.v31_diagnostics import game_counts
from swarm.v3 import register
from swarm.v3.engine import settings
from swarm.v3.journal import Journal
from swarm.v3.model import LocalModel
from swarm.v3.model_stations import DEVELOPMENT_SEEDS
from swarm.v3.run import play


def development_game(path, actor, seed):
    """Use the first shuffled cell of a public demo block. Never replace a game."""
    register.require(type(seed) is int and seed in DEVELOPMENT_SEEDS, "public development only")
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    sources = register.environment()
    register.write_once(path / "sources.json", sources)
    key = "000000"
    spec = register.assignments(str(seed), "demo", key, 45)
    puzzle, _ = register.draw(str(seed), "demo", key, 45)
    cell = spec["games"][0]
    graph = nx.empty_graph(puzzle.players)
    graph.add_edges_from(cell["edges"])
    header = dict(
        register="development only",
        controller="model",
        seed=str(seed),
        block=key,
        cell=cell["cell"],
        model=actor.identity,
        workers=actor.identity["slots"],
        puzzle=puzzle.to_dict()["digest"],
        rules=settings(spec["game_seed"], horizon=24),
    )
    register.write_once(path / "game.json", header)
    db = path / "game.sqlite"
    start = time.monotonic()
    report = play(db, header, puzzle, graph, model=actor)
    elapsed = time.monotonic() - start
    register.require(sources == register.environment(), "source changes during play")
    replay = play(db, header, puzzle, graph, verify=True, expected=report["seal"])
    register.require(report == replay, "development report mismatch")
    with Journal(db, header, read_only=True) as journal:
        journal.verify(report["seal"])
        diagnostic = game_counts(journal, mate=puzzle.mate)
        curve = [frame["placed"] for frame in journal.frames()]
    data = dict(report=report, diagnostic=diagnostic, curve=curve, elapsed=elapsed)
    register.write_once(path / "scores.json", data)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--seed", required=True, type=int)
    cli.add_argument("--server", required=True, type=Path)
    cli.add_argument("--weights", required=True, type=Path)
    cli.add_argument("--url", required=True)
    cli.add_argument("--timeout", type=float, default=300)
    args = cli.parse_args()
    model = LocalModel(args.url, args.weights, args.server, args.timeout)
    print(json.dumps(development_game(args.path, model, args.seed), sort_keys=True, indent=2))
