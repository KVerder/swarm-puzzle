"""Developer tokenizer measurements on one busy workbench and admission views."""

import argparse
import json
from pathlib import Path
from statistics import median

import networkx as nx

from swarm.v3.engine import Game, settings
from swarm.v3.model import InputTooLong, LocalModel
from swarm.v3.model_benchmark import capacity, fixtures
from swarm.v3.model_stations import schedule
from swarm.v3.puzzle import generate


def traffic(puzzle):
    graph = nx.random_regular_graph(6, 14, seed=1)
    game = Game(puzzle, graph, settings(7, clock="seconds", horizon=10))
    peers = sorted(graph[0])
    piece = game.views()[0]["groups"][0][0]
    while not game.step or 0 not in game.views():
        orders = {}
        for actor in game.views():
            if actor == 0:
                orders[actor] = {"work": {"kind": "give", "piece": piece, "to": peers[0]}}
            elif actor in peers:
                # The message fits the wire contract and changes on every send.
                text = f"{actor}-{game.step}".ljust(200, "\U0010fffd")
                orders[actor] = {
                    "work": {"kind": "idle"},
                    "packet": {"kind": "text", "text": text, "to": 0},
                }
            else:
                orders[actor] = {"work": {"kind": "standby"}}
        game.advance(orders)
    if game.count["invalid"]:
        raise ValueError("invalid test setup")
    paged = game.views()[0]
    full = dict(paged, inbox=game.news[0], pages=0)
    index = full.pop("inbox_archive")
    if index["count"] + len(paged["inbox"]) != len(full["inbox"]):
        raise ValueError("unaccounted arrivals")
    return paged, full


def count(model, view, seed):
    try:
        return model.prepare(view, seed)["input_tokens"]
    except InputTooLong as error:
        return error.count


def measure(model):
    puzzle = generate(7, 45)
    paged, full = traffic(puzzle)
    profile = capacity(model)
    _, views = fixtures(puzzle, 991)
    panels = {
        "workbench": [count(model, view, i) for i, view in enumerate(views)],
        "stations": [count(model, trial.view, trial.seed) for trial in schedule(991)],
    }
    return {
        "identity": model.identity,
        "stress": profile,
        "traffic": {
            "now": paged["now"],
            "arrivals": len(full["inbox"]),
            "on_screen": len(paged["inbox"]),
            "archived": paged["inbox_archive"]["count"],
            "full_input_tokens": count(model, full, 0),
            "paged_input_tokens": count(model, paged, 0),
        },
        "panels": {k: {"cases": len(v), "median": median(v), "max": max(v)} for k, v in panels.items()},
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--server", type=Path, required=True)
    cli.add_argument("--weights", type=Path, required=True)
    cli.add_argument("--url", required=True)
    args = cli.parse_args()
    print(json.dumps(measure(LocalModel(args.url, args.weights, args.server)), indent=2))
