"""Development comparison on identical 24-round openings, with scripted routing.

Use the first game in each independently shuffled public demo block. The
measurement policy takes the same player projection as the model. No game
outputs are eligible for qualification or network inference.
"""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import mean

import networkx as nx

from swarm.v3.controllers import scripted
from swarm.v3.engine import Game, settings
from swarm.v3.keys import derive
from swarm.v3.presentation import chart
from swarm.v3.register import assignments, draw, require

POLICIES = ("uniform", "first", "any", "center", "unique", "relay")
DEVELOPMENT = (137, 513, 644, 316, 561, 732, 123, 984, 591, 124, 1248, 2452)


def _pairs(view, centres=False):
    return list(dict.fromkeys(
        (x, y) for xs, ys in chart(view, centres=centres) for x in xs for y in ys
    ))


def choose(view, seed, policy):
    """Scripted work control. Never call this from the inference adapter."""
    require(policy in POLICIES, "unknown control")
    reply = scripted("relay", view, seed)
    if policy == "relay" or reply["work"]["kind"] != "snap":
        return reply
    if policy == "uniform":
        reply["work"] = scripted("uniform_snap", view, seed)["work"]
        return reply
    options = _pairs(view)
    if not options:
        return reply
    if policy == "first":
        pair = options[0]
    elif policy == "unique":
        n = Counter(z for pair in options for z in pair)
        pair = min(options, key=lambda pair: n[pair[0]] + n[pair[1]])
    else:
        available = _pairs(view, centres=True) if policy == "center" else []
        pair = Random(seed).choice(available or options)
    reply["work"] = {"kind": "snap", "target": pair[0], "source": pair[1]}
    return reply


def block(seed):
    puzzle, _ = draw(str(seed), "demo", "000000", 45)
    assignment = assignments(str(seed), "demo", "000000", 45)
    cell = assignment["games"][0]
    graph = nx.empty_graph(puzzle.players)
    graph.add_edges_from(cell["edges"])
    outcomes = {}
    route = {}
    for policy in POLICIES:
        env = Game(puzzle, graph, settings(assignment["game_seed"]))
        while not env.stop:
            actions = {
                u: choose(v, derive(env.seed, "strategy", u, env.step), policy)
                for u, v in env.views().items()
            }
            packets = {u: x["packet"] for u, x in actions.items() if x["packet"]["kind"] != "none"}
            require(route.setdefault(env.step, packets) == packets, "different routing on common round")
            env.advance(actions)
        require(not env.count["invalid"], "invalid control")
        outcomes[policy] = env.summary()
    return {"seed": seed, "grid": puzzle.grid_digest, "cell": cell["cell"], "results": outcomes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    with args.output.open("x") as f, ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(block, DEVELOPMENT))
        require(len({r["grid"] for r in rows}) == len(rows), "repeated fracture")
        json.dump(rows, f, sort_keys=True, indent=2)
        f.write("\n")
    for name in POLICIES:
        games = [r["results"][name] for r in rows]
        print(name, "solved", sum(r["solved"] for r in games), "mean placed", mean(r["placed"] for r in games))


if __name__ == "__main__":
    main()
