"""Graph models for agent groups (swarm/graphs.py)."""
import networkx as nx
import pytest

from swarm.graphs import GRAPHS, make_graph


@pytest.mark.parametrize("name", GRAPHS)
@pytest.mark.parametrize("n", [6, 10, 30])
def test_graph_models(name, n):
    g = make_graph(name, n, seed=3)
    assert sorted(g.nodes) == list(range(n))
    assert not any(u == v for u, v in g.edges)                      # no self-loops
    if name != "empty":
        assert nx.is_connected(g)
    assert nx.utils.graphs_equal(g, make_graph(name, n, seed=3))   # deterministic per seed


def test_random_models_have_mean_degree_about_four():
    for name in ("barabasi_albert", "erdos_renyi", "random", "watts_strogatz"):
        degs = [2 * make_graph(name, 30, s).number_of_edges() / 30 for s in range(10)]
        assert 3.0 <= sum(degs) / len(degs) <= 5.0, name
    with pytest.raises(ValueError):
        make_graph("hypercube", 8)


def test_prescribed_graph_preserves_density_and_isolates():
    import pytest
    from swarm.graphs import prescribed_graph
    g=prescribed_graph(5,[[1,0],[1,2],[2,3],[3,0]])
    assert set(g[0])=={1,3} and not g[4] and g.number_of_edges()==4
    for bad in ([[0,0]],[[0,1],[1,0]],[[1,5]],[[True,0]]):
        with pytest.raises(ValueError): prescribed_graph(5,bad)
