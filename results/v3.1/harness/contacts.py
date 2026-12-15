"""Sensitivity of connectivity to a minimum interface area on dev fixtures."""

import argparse
import json
from pathlib import Path

import networkx as nx

from swarm.v3.certify import COUNT, _checkpoint
from swarm.v3.keys import digest


def study(directory):
    summaries = {}
    ids = []
    for i in range(COUNT):
        p, _ = _checkpoint(directory, 45, i)
        ids.append(p.identity)
        edges = [(p.shard[x], p.shard[y], p.dimensions[x][0]) for x, y in enumerate(p.mate) if x < y]
        for minimum in (0, 1, 10, 100):
            g = nx.empty_graph(p.n)
            g.add_edges_from((a, b) for a, b, area in edges if area >= minimum)
            row = summaries.setdefault(
                minimum,
                {"contacts": 0, "boards_changed": 0, "connected": 0, "all_components_anchored": 0},
            )
            row["contacts"] += g.number_of_edges()
            row["boards_changed"] += g.number_of_edges() < len(edges)
            row["connected"] += nx.is_connected(g)
            row["all_components_anchored"] += all(
                component.intersection(p.anchors) for component in nx.connected_components(g)
            )
    return {"boards": len(ids), "identity_digest": digest(ids), "minimum_area_mm2": summaries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(study(parser.parse_args().directory), indent=2))
