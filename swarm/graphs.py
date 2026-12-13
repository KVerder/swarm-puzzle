"""Communication graphs for agent groups. Nodes are agents 0..n-1; every graph except "empty"
is connected (random models are resampled with seed, seed+1, ... until connected).

Name             Model (networkx)                                    Default parameters
empty            no edges                                            -
ring             cycle                                               degree 2
lattice4         ring lattice                                        degree 4
smallworld       Watts-Strogatz from a degree-2 ring                 k = 2, p = 0.3 (same edges as ring)
watts_strogatz   Watts-Strogatz small world                          k = 4, p = 0.1
barabasi_albert  Barabasi-Albert preferential attachment             m = 2 (mean degree ~4)
scale_free       Bollobas et al. directed scale-free, undirected     networkx defaults, self-loops and
                                                                     duplicate edges removed
erdos_renyi      Erdos-Renyi G(n, p)                                 p = 4 / (n - 1) (mean degree 4)
random           random regular                                      degree 4
star             one hub                                             -
complete         everyone linked                                     degree n - 1
Mean degree is about 4 for the random models, so they differ in structure (degree spread,
clustering, path length), not in how many links there are [design choice].
"""
from __future__ import annotations

import networkx as nx

GRAPHS = ["empty", "ring", "lattice4", "smallworld", "watts_strogatz", "barabasi_albert", "scale_free",
          "erdos_renyi", "random", "star", "complete"]


def _connected(make, seed, tries=200):
    for k in range(tries):
        g = make(seed + k)
        if g.number_of_nodes() <= 1 or nx.is_connected(g):
            return g
    raise RuntimeError("could not draw a connected graph; change the parameters")


def make_graph(name: str, n: int, seed: int = 0) -> nx.Graph:
    if name == "empty":
        return nx.empty_graph(n)
    if name == "ring":
        return nx.cycle_graph(n)
    if name == "lattice4":
        return nx.watts_strogatz_graph(n, 4, 0.0)
    if name == "smallworld":   # ring (degree 2) plus rewired shortcuts, same edge count as ring
        return nx.connected_watts_strogatz_graph(n, 2, 0.3, seed=seed) if n > 3 else nx.cycle_graph(n)
    if name == "watts_strogatz":
        return nx.connected_watts_strogatz_graph(n, 4, 0.1, seed=seed)
    if name == "barabasi_albert":
        return nx.barabasi_albert_graph(n, 2, seed=seed)
    if name == "scale_free":
        def sf(s):
            g = nx.Graph(nx.scale_free_graph(n, seed=s).to_undirected())
            g.remove_edges_from(nx.selfloop_edges(g))
            return g
        return _connected(sf, seed)
    if name == "erdos_renyi":
        return _connected(lambda s: nx.gnp_random_graph(n, min(1.0, 4 / max(n - 1, 1)), seed=s), seed)
    if name == "random":
        return _connected(lambda s: nx.random_regular_graph(4, n, seed=s), seed)
    if name == "star":
        return nx.star_graph(n - 1)
    if name == "complete":
        return nx.complete_graph(n)
    raise ValueError(f"unknown graph {name!r}; options: {GRAPHS}")


def prescribed_graph(count, edges):
    """Build the exact experimental network, retaining isolated agents."""
    graph = nx.empty_graph(count)
    for edge in edges:
        if (not isinstance(edge, (list, tuple)) or len(edge) != 2
                or any(type(a) is not int or a not in graph for a in edge)):
            raise ValueError("edge endpoints must be existing integer agent IDs")
        a, b = edge
        if a == b or graph.has_edge(a, b):
            raise ValueError("self-loops and duplicate edges are not communication links")
        graph.add_edge(a, b)
    return graph
