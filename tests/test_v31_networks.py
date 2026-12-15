"""Independent finite checks of graph drawing, labeling and routing diagnostics."""

from collections import Counter
import csv
from itertools import combinations
from pathlib import Path
from random import getstate

import networkx as nx
import pytest

from feasibility import networks


def edges(graph):
    return frozenset(tuple(sorted(pair)) for pair in graph.edges())


@pytest.mark.parametrize(
    "n,k,count", [(4, 2, 3), (5, 2, 12), (6, 2, 70), (6, 3, 70), (7, 4, 465)]
)
def test_each_labelled_regular_graph_has_exactly_one_rank(n, k, count):
    # Exhaust all labelled edge subsets without the sampler's recursion.
    expected = set()
    for chosen in combinations(combinations(range(n), 2), k * n // 2):
        degrees = [0] * n
        for u, v in chosen:
            degrees[u] += 1
            degrees[v] += 1
        if degrees == [k] * n:
            expected.add(frozenset(chosen))
    assert len(expected) == count == networks._count((0,) * (k - 1) + (n,))
    assert expected == {edges(networks._unrank(n, k, i)) for i in range(count)}


def test_disconnected_proposals_rejected_after_full_draw():
    # Six labelled vertices of degree two yield 60 cycles and 10 triangle pairs.
    candidates = [networks._unrank(6, 2, i) for i in range(70)]
    rejected = [i for i, g in enumerate(candidates) if not nx.is_connected(g)]
    assert len(rejected) == 10
    accepted = next(i for i in range(70) if i not in rejected)
    ranks = iter([rejected[0], accepted])

    class ForcedRanks:
        def randrange(self, count):
            assert count == 70
            return next(ranks)

    assert edges(networks._regular(6, 2, ForcedRanks())) == edges(candidates[accepted])


@pytest.mark.parametrize("n", [14, 28])
@pytest.mark.parametrize("k", [4, 6])
@pytest.mark.parametrize("family", ["modular", "ring", "random"])
def test_graph_contract(n, k, family):
    initial_state = getstate()
    g = networks.graph(n, k, family, 161)
    assert initial_state == getstate()
    assert edges(g) == edges(networks.graph(n, k, family, 161))
    assert edges(g) != edges(networks.graph(n, k, family, 162))
    assert nx.is_connected(g)
    assert not g.is_multigraph() and not g.is_directed() and not nx.number_of_selfloops(g)
    assert list(g) == list(range(n))
    assert Counter(dict(g.degree).values()) == {k: n}
    assert g.number_of_edges() == n * k // 2
    assert all(list(g[v]) == sorted(g[v]) for v in g)
    seats = networks._seats(n, 161)
    if family == "modular":
        left = set(seats[:n // 2])
        assert nx.cut_size(g, left) == nx.edge_connectivity(g) == 2
        assert len(set(u for pair in nx.edge_boundary(g, left) for u in pair)) == 4
        assert nx.is_connected(g.subgraph(left))
        assert nx.is_connected(g.subgraph(set(g) - left))
    elif family == "ring":
        expected = {tuple(sorted([u, v])) for u, v in combinations(g.nodes(), 2)
                    if min((seats.index(u) - seats.index(v)) % n,
                           (seats.index(v) - seats.index(u)) % n) <= k // 2}
        assert edges(g) == expected


def test_uniform_demand_load_and_original_ring_distance():
    g = networks.graph(14, 6, "ring", 51)
    metrics = networks._measure(g, 51)
    assert metrics["mean_path"] == pytest.approx(21 / 13)
    assert metrics["ge3_fraction"] == pytest.approx(1 / 13)
    assert metrics["peak_load"] == pytest.approx(metrics["mean_path"])

    g = networks.graph(14, 4, "modular", 52)
    outgoing = Counter()
    for u, v in combinations(g, 2):
        paths = list(nx.all_shortest_paths(g, u, v))
        for path in paths:
            for source in path[:-1] + path[1:]:
                outgoing[source] += 1 / (13 * len(paths))
    assert networks._measure(g, 52)["peak_load"] == pytest.approx(max(outgoing.values()))


@pytest.mark.parametrize("args", [(12, 4, "random"), (14, 5, "random"), (14, 4, "other")])
def test_unregistered_treatments_rejected(args):
    with pytest.raises(ValueError):
        networks.graph(*args, seed=0)


def test_archive_contains_all_graphs_and_replays_first_seed():
    path = Path(__file__).resolve().parents[1] / "results/v3.1/networks/graphs.csv"
    expected = {(n, k, family, seed)
                for n in (14, 28) for k in (4, 6)
                for family in ("modular", "random", "ring")
                for seed in range(91000, 91256)}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = int(row["n"]), int(row["k"]), row["family"], int(row["seed"])
            expected.remove(key)
            n, k, family, seed = key
            g = nx.from_graph6_bytes(row["graph6"].encode("ascii"))
            assert len(g) == n and nx.is_connected(g)
            assert all(d == k for _, d in g.degree)
            if seed == 91000:
                assert edges(g) == edges(networks.graph(*key))
                for column, value in networks._measure(g, seed).items():
                    assert float(row[column]) == pytest.approx(value, abs=1e-8)
    assert not expected
