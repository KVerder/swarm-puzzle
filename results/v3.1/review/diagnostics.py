"""Run the same view-only shortcuts and menu-order audit against either release."""

import json
from collections import Counter

import networkx as nx

from swarm.v3 import model, model_stations
from swarm.v3.engine import Game, settings
from swarm.v3.puzzle import generate
from swarm.v3.register import assignments
from swarm.v3.run import decision_seed
from tests.test_v3_station_admission import shortcut_report


def menus():
    # Hold the board and seat fixed. Redraw only the assignment and the shared
    # decoding + display seed per block. No language model is queried.
    base = Game(generate(7, 45), nx.complete_graph(14), settings(0)).views()
    changed = Counter()
    for i in range(100):
        block = assignments("menus-31", "demo", f"{i:06d}", 45)
        graphs = [nx.Graph(g["edges"]) for g in block["games"]]
        for actor, v in base.items():
            seed = decision_seed(block["game_seed"], actor, v)
            orders = []
            for g in graphs:
                view = dict(v, neighbours=sorted(g[actor]))
                grammar = model.schema(view, seed)["properties"]
                orders.append(
                    tuple(
                        tuple(c["properties"]["kind"]["const"] for c in grammar[slot]["anyOf"])
                        for slot in ("work", "packet")
                    )
                )
            if len({tuple(map(sorted_tuple, o)) for o in orders}) != 1:
                raise ValueError("different command sets")
            changed["panels"] += 1
            changed["order_changed"] += len(set(orders)) > 1
            changed["first_changed"] += len({(w[0], p[0]) for w, p in orders}) > 1
    return dict(changed)


def sorted_tuple(items):
    return tuple(sorted(items))


def shortcuts(seed):
    reports = shortcut_report(model_stations.schedule(seed))
    return {
        "hits": sum(r["hits"] for r in reports.values()),
        "passed_stations": sum(r["passed"] for r in reports.values()),
        "complete_cases": {s: r["complete_cases"] for s, r in reports.items()},
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {"menus": menus(), "shortcut": {seed: shortcuts(seed) for seed in (42, 100, 991)}},
            sort_keys=True,
            indent=2,
        )
    )
