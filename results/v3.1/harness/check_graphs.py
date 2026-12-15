"""Exercise the real block assignment path on a public development stream."""

import json
from collections import Counter
from itertools import combinations
from statistics import mean

import networkx as nx

from swarm.v3.analysis import CELLS
from swarm.v3.keys import digest
from swarm.v3.register import assignments


def halves(graph):
    # Recover the unordered partition from edges alone. Removing the two
    # bridges between dense groups must leave two components of order seven.
    cuts = []
    for group in combinations(range(1, 14), 6):
        left = {0, *group}
        if sum(1 for v in left for u in graph[v] if u not in left) == 2:
            cuts.append(left)
    if len(cuts) != 1:
        raise ValueError("missing or ambiguous modular partition")
    return cuts[0]


def check(blocks=1000):
    orders = Counter()
    graphs = []
    lengths = {c: [] for c in CELLS}
    for i in range(blocks):
        assigned = assignments("graph-audit-31", "demo", f"{i:06d}", 45)
        games = assigned["games"]
        order = [g["cell"] for g in games]
        if sorted(order) != sorted(CELLS):
            raise ValueError("incomplete or duplicate cells")
        orders[" ".join(order)] += 1
        graphs.append(digest(assigned))
        modular = []
        for game in games:
            cell = game["cell"]
            k = int(cell[-1])
            g = nx.Graph(game["edges"])
            if (
                len(game["edges"]) != g.number_of_edges()
                or 7 * k != g.number_of_edges()
                or nx.number_of_selfloops(g)
                or set(g) != set(range(14))
                or not nx.is_connected(g)
                or set(dict(g.degree).values()) != {k}
            ):
                raise ValueError("invalid draw")
            if cell.startswith("modular"):
                modular.append(halves(g))
            lengths[cell].append(nx.average_shortest_path_length(g))
        if modular[0] != modular[1]:
            raise ValueError("unpaired partition")
    return {
        "blocks": blocks,
        "assignments_sha256": digest(graphs),
        "orders": orders,
        "mean_path_length": {key: mean(x) for key, x in lengths.items()},
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, sort_keys=True))
