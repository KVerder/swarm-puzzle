"""V3.1 feasibility graph treatments and a game-independent structural check.

Run the diagnostic with `python -m feasibility.networks`. All graphs are labelled,
simple, undirected, connected and regular. The graph sampler uses integer counts
of labelled completions. Its state space is intentionally limited to small graphs.
"""

from collections import Counter
from collections.abc import Iterator
import csv
from functools import cache
from hashlib import sha256
from itertools import combinations, islice
from math import comb
from pathlib import Path
from random import Random

import networkx as nx


def _selections(sizes: tuple[int, ...], needed: int) -> Iterator[tuple[int, ...]]:
    """Possible numbers of neighbours in each residual-degree class."""
    if not needed:
        yield (0,) * len(sizes)
    elif sizes:
        for take in range(min(sizes[0], needed) + 1):
            for rest in _selections(sizes[1:], needed - take):
                yield (take, *rest)


def _branches(sizes: tuple[int, ...]) -> Iterator[tuple[tuple[int, ...], int, int]]:
    # sizes[i] counts vertices of residual degree i+1. Drop the chosen pivot,
    # then decrement its neighbours. Remove all vertices reaching degree zero.
    degree = len(sizes)
    if degree >= sum(sizes):
        return
    others = (*sizes[:-1], sizes[-1] - 1)
    for selection in _selections(others, degree):
        after = list(others)
        multiplicity = 1
        for i, take in enumerate(selection):
            multiplicity *= comb(others[i], take)
            after[i] -= take
            if i:
                after[i - 1] += take
        while after and not after[-1]:
            after.pop()
        children = _count(tuple(after))
        if children:
            yield selection, multiplicity * children, children


@cache
def _count(sizes: tuple[int, ...]) -> int:
    """Number of simple labelled completions of a residual-degree histogram."""
    if not sizes:
        return 1
    return sum(weight for _, weight, _ in _branches(sizes))


@cache
def _choices(sizes: tuple[int, ...]) -> tuple[tuple[tuple[int, ...], int, int], ...]:
    # Cache the full tables only for states reached when drawing graphs.
    return tuple(_branches(sizes))


def _unrank(n: int, k: int, rank: int) -> nx.Graph:
    """Bijection from the integers [0, count) to labelled k-regular graphs."""
    remaining = [k] * n
    result = nx.empty_graph(n)
    while degree := max(remaining):
        classes = Counter(remaining)
        sizes = tuple(classes[d] for d in range(1, degree + 1))
        pivot = remaining.index(degree)
        remaining[pivot] = 0
        for selection, weight, children in _choices(sizes):
            if rank < weight:
                break
            rank -= weight
        else:
            raise ValueError("rank outside completion table")
        subset_rank, rank = divmod(rank, children)
        # Ascending degree prevents reusing any vertex just decremented.
        for d, take in enumerate(selection, start=1):
            if take:
                pool = [v for v, r in enumerate(remaining) if r == d]
                subset_rank, index = divmod(subset_rank, comb(len(pool), take))
                neighbours = next(islice(combinations(pool, take), index, None))
                for v in neighbours:
                    remaining[v] -= 1
                    result.add_edge(pivot, v)
    return result


def _regular(n: int, k: int, rng: Random) -> nx.Graph:
    count = _count((0,) * (k - 1) + (n,))
    for _ in range(1024):
        candidate = _unrank(n, k, rng.randrange(count))
        if nx.is_connected(candidate):
            return candidate
    raise RuntimeError("connected graph proposal limit reached")


def _stream(n: int, seed: int, purpose: str) -> Random:
    key = f"v3.1/networks/{n}/{seed}/{purpose}".encode("ascii")
    return Random(sha256(key).digest())


def _seats(n: int, seed: int) -> list[int]:
    seats = list(range(n))
    _stream(n, seed, "seats").shuffle(seats)
    return seats


def _modular(n: int, k: int, rng: Random) -> nx.Graph:
    half = n // 2
    left, right = _regular(half, k, rng), _regular(half, k, rng)
    a, b = rng.choice(sorted(left.edges()))
    c, d = rng.choice(sorted(right.edges()))
    if rng.randrange(2):
        c, d = d, c
    # Connected even-regular graphs have no bridges, so both halves stay connected.
    left.remove_edge(a, b)
    right.remove_edge(c, d)
    result = nx.disjoint_union(left, right)
    result.add_edges_from([(a, c + half), (b, d + half)])
    return result


def graph(n: int, k: int, family: str, seed: int) -> nx.Graph:
    """Draw a treatment on range(n). Reuse a block's seed across all treatments.

    The modular partition and ring order share one shuffled seating at both
    degrees. Each other graph draw uses a fresh family- and degree-specific stream.
    """
    if n not in (14, 28) or k not in (4, 6):
        raise ValueError("expected n in {14, 28} and k in {4, 6}")
    rng = _stream(n, seed, f"{family}/{k}")
    if family == "random":
        raw = _regular(n, k, rng)
    elif family == "modular":
        raw = _modular(n, k, rng)
    elif family == "ring":
        raw = nx.circulant_graph(n, range(1, k // 2 + 1))
    else:
        raise ValueError(f"unknown graph family {family!r}")
    seats = _seats(n, seed)
    # Prevent node/adjacency iteration order from revealing the latent partition.
    result = nx.empty_graph(n)
    result.add_edges_from(sorted(tuple(sorted((seats[i], seats[j]))) for i, j in raw.edges()))
    return result


def _measure(g: nx.Graph, seed: int) -> dict[str, float]:
    """Graph-only manipulation checks. No puzzle or observed traffic enters."""
    import numpy as np

    n = len(g)
    d = [dist for v, row in nx.all_pairs_shortest_path_length(g)
         for u, dist in row.items() if u > v]
    centrality = nx.betweenness_centrality(g, normalized=False)
    laplacian = nx.normalized_laplacian_matrix(g).toarray()
    return {
        "mean_path": sum(d) / len(d),
        "ge3_fraction": sum(x >= 3 for x in d) / len(d),
        "diameter": max(d),
        "clustering": nx.average_clustering(g),
        "lambda2": np.linalg.eigvalsh(laplacian)[1],
        "edge_cut": nx.edge_connectivity(g),
        "half_cut": nx.cut_size(g, _seats(n, seed)[:n // 2]),
        "peak_load": 1 + 2 * max(centrality.values()) / (n - 1),
    }


def _rows() -> Iterator[dict]:
    for n in (14, 28):
        for k in (4, 6):
            for family in ("ring", "random", "modular"):
                for seed in range(91000, 91256):
                    g = graph(n, k, family, seed)
                    if not (set(g) == set(range(n)) and nx.is_connected(g)
                            and not nx.number_of_selfloops(g)
                            and all(d == k for _, d in g.degree)):
                        raise ValueError(f"invalid graph at {n=} {k=} {family=} {seed=}")
                    encoded = nx.to_graph6_bytes(g, header=False).decode("ascii").strip()
                    metrics = {col: round(float(x), 8) for col, x in _measure(g, seed).items()}
                    yield {"n": n, "k": k, "family": family, "seed": seed,
                           "graph6": encoded, **metrics}


if __name__ == "__main__":
    destination = Path("results/v3.1/networks/graphs.csv")
    destination.parent.mkdir(parents=True, exist_ok=True)
    rows = list(_rows())
    with destination.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
