"""Privileged geometry QA, never a player or study controller.

This is an existence proof for a legal solution. It says nothing about whether
a controller can discover the required contacts from its observations.
"""

from collections import defaultdict
from itertools import combinations

import networkx as nx

from .audit import audit
from .engine import Game, settings
from .geometry import NORMALIZED_SHA256
from .keys import digest
from .puzzle import Puzzle, _central


def _inspection_digest(puzzle):
    # Canonical side-index triangular table. Group lookalikes by A,P,Q only,
    # never by partner status. No actor-specific noise in the central table.
    return digest([_central(min(a, b), max(a, b)) for a, b in combinations(puzzle.dimensions, 2)])


def witness(puzzle: Puzzle):
    """Construct, execute and independently audit a layered silent schedule.

    The histogram counts pieces by anchor distance, starting with anchors.
    Each schedule entry lists the non-idle moves in a single round.
    The horizon is set to the loose count to avoid conditioning generation
    on a short schedule. The caller can separately compare to its deadline.
    """
    puzzle.validate()
    graph = nx.Graph()
    sides = {}
    for x, y in enumerate(puzzle.mate):
        i, j = puzzle.shard[x], puzzle.shard[y]
        graph.add_edge(i, j)
        sides[i, j] = x, y
    distance = nx.multi_source_dijkstra_path_length(graph, puzzle.anchors, weight=None)
    social = nx.empty_graph(puzzle.players)
    config = settings(0, horizon=puzzle.n - 3, channel="silent")
    game = Game(puzzle, social, config)
    frames, schedule = [], []
    histogram = [len(puzzle.anchors)]
    for depth in range(1, max(distance.values()) + 1):
        hands = defaultdict(list)
        for i in range(puzzle.n):
            if distance[i] == depth:
                j = min(q for q in graph[i] if distance[q] == depth - 1)
                hands[puzzle.owner[i]].append(sides[i, j])
        histogram.append(sum(map(len, hands.values())))
        for k in range(max(map(len, hands.values()))):
            replies = {a: {"work": {"kind": "idle"}, "packet": {"kind": "none"}} for a in game.seats}
            moves = []
            for a, options in sorted(hands.items()):
                if k < len(options):
                    x, y = options[k]
                    moves.append({"actor": a, "source": x, "target": y})
                    replies[a]["work"] = {"kind": "snap", "source": x, "target": y}
            schedule.append(moves)
            frames.append(game.advance(replies))
    summary = game.summary()
    audit(puzzle, social, config, frames, summary)
    if not summary["solved"] or summary["invalid"] or summary["conflicts"]:
        raise RuntimeError("invalid constructive assembly certificate")
    return {
        "rounds": len(schedule),
        "histogram": histogram,
        "schedule": schedule,
        "normalized_sha256": NORMALIZED_SHA256,
        "inspection_digest": _inspection_digest(puzzle),
    }
