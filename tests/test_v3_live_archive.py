"""Replay the actual two-actor llama.cpp development calls without inference."""

import hashlib
import json
from pathlib import Path

import networkx as nx
import pytest

from swarm.v3.audit import audit
from swarm.v3.engine import Game
from swarm.v3.journal import Journal
from swarm.v3.register import assignments, draw
from swarm.v3.run import play


@pytest.mark.parametrize("release", ["harness", "review"])
def test_local_transcript_reproduces(tmp_path, release):
    folder = Path(__file__).resolve().parents[1] / "results/v3.1" / release
    raw = (folder / "local.json").read_bytes()
    data = json.loads(raw)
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
        assert j.semantic_digest() == data["semantic"]
        if release == "harness":
            # The previous controller is intentionally ineligible for a new
            # study. Pin its entire published transcript and replay the game.
            # Revalidate that adapter's grammar with the code at ab93db8.
            assert hashlib.sha256(raw).hexdigest() == (
                "0b691f45f583c0e5c7e78e9d2e8ba7b73347ff1efabba9abc918147e035f87c1"
            )
            for a, r in stored.items():
                assert json.loads(r["raw"]) == r["reply"]
                assert json.dumps(views[a], separators=(",", ":")) in r["rendered"]
            audit(puzzle, graph, header["rules"], j.frames(), game.summary(), j)
            return
    assert hashlib.sha256(raw).hexdigest() == (
        "a8945df5edac5fb82d55a2ccc0fb9d9b48105ff04a09da959c6e4f2c07a610d5"
    )
    outcome = play(db, header, puzzle, graph, verify=True)
    assert outcome["semantic"] == data["semantic"]
    assert outcome["invalid"] == 0 and outcome["parallel"] == 2
    assert outcome["placed"] == 0 and outcome["packets"] == 2
