"""Replay the actual two-actor llama.cpp development calls without inference."""

import json
from pathlib import Path

import networkx as nx

from swarm.v3.engine import Game
from swarm.v3.journal import Journal
from swarm.v3.register import assignments, draw
from swarm.v3.run import play


def test_local_transcript_reproduces(tmp_path):
    folder = Path(__file__).resolve().parents[1] / "results/v3.1/harness"
    data = json.loads((folder / "local.json").read_bytes())
    header = data["header"]
    puzzle, _ = draw(data["register_seed"], "demo", header["block"], 9)
    assignment = assignments(data["register_seed"], "demo", header["block"], 9)
    assert puzzle.to_dict()["digest"] == header["puzzle"]
    assert header["rules"]["seed"] == assignment["game_seed"]
    assert puzzle.seed == data["puzzle_seed"]
    graph = nx.complete_graph(2)
    game = Game(puzzle, graph, header["rules"])
    views = game.views()
    db = tmp_path / "replay.sqlite"
    # Ingest the retained replies as a local fixture. play(verify=True) checks
    # the exact prompt, grammar, actor-specific seed, raw response and audit.
    with Journal(db, header) as j:
        stored = j.collect(1, views, lambda a, v: data["responses"][a])
        j.commit(1, game.advance({a: result["reply"] for a, result in stored.items()}))
        assert game.summary() == data["summary"]
        j.seal(game.summary())
    outcome = play(db, header, puzzle, graph, verify=True)
    assert outcome["semantic"] == data["semantic"]
    assert outcome["invalid"] == 0 and outcome["parallel"] == 2
    assert outcome["placed"] == 0 and outcome["packets"] == 2
