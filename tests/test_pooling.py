"""Evidence-pooling agent: message format, pooling arithmetic, second opinions, silent mode,
exact replay."""
import networkx as nx
import numpy as np
import pytest

from swarm.analysis import timeline
from swarm.baselines import run
from swarm.engine import EngineConfig, World
from swarm.pooling import PoolAgent, fmt_item, parse_items
from swarm.runlog import RunLogger, replay


def test_format_roundtrip():
    items = [((3, 1, 40, 2), 0.81234, 7, 1), ((0, 0, 1, 5), 1.0, 0, 3)]
    text = "; ".join(fmt_item(*it) for it in items)
    got = list(parse_items(text + "; junk ev 1.2 x"))
    assert [(p, round(s, 3), a, h) for p, s, a, h in got] == [((3, 1, 40, 2), 0.812, 7, 1), ((0, 0, 1, 5), 1.0, 0, 3)]


def test_pooled_and_bound():
    ag = PoolAgent(sigma_hat=0.2, z=1.0)
    p = (1, 0, 2, 0)
    assert ag.pooled(p) == (0.0, 0) and ag.lcb(p) == -1.0
    ag._store(p, 0.9, 0, 0)
    ag._store(p, 0.9, 0, 1)           # same reader again: still one reading
    ag._store(p, 0.7, 3, 1)
    m, n = ag.pooled(p)
    assert n == 2 and m == pytest.approx(0.8)
    assert ag.lcb(p) == pytest.approx(0.8 - 0.2 / np.sqrt(2))


def _run(pz, g, tmp_path, talk=True, sigma=0.2, ticks=400, name="r"):
    w = World(pz, g, EngineConfig(seed=2, noise_sigma=sigma))
    ag = {a: PoolAgent(sigma_hat=sigma, seed=a, talk=talk) for a in g.nodes}
    path = tmp_path / f"{name}.jsonl"
    lg = RunLogger(path, w, {"agent": "pool"})
    run(w, ag, ticks, lg)
    lg.close()
    return w, ag, path


def test_pooling_run_second_opinions_and_replay(pz30, tmp_path):
    g = nx.cycle_graph(4)
    w, ag, path = _run(pz30, g, tmp_path)
    tl = timeline(path)
    assert tl["messages_sent"] > 0 and tl["joint_compares"] > 0
    # some requester ended up with >= 2 independent readings of one pair
    assert any(n >= 2 for a in ag.values() for p in a.ev for n in [a.pooled(p)[1]])
    # messages stay on graph edges
    assert all(g.has_edge(*e) for e in tl["messages_per_edge"])
    assert tl["final_correct"] >= 20 and tl["final_wrong"] <= 2
    _, ok, notes = replay(path, pz30)
    assert ok, notes


def test_silent_mode_sends_nothing(pz30, tmp_path):
    w, ag, path = _run(pz30, nx.cycle_graph(4), tmp_path, talk=False, ticks=150, name="s")
    tl = timeline(path)
    assert tl["messages_sent"] == 0 and tl["joint_compares"] == 0
    assert all(set(a.ev[p]) == {i} for i, a in ag.items() for p in a.ev)   # only own readings


def test_empty_graph_equals_silent(pz30, tmp_path):
    """With no neighbours, talk=True and talk=False must behave identically."""
    w1, _, _ = _run(pz30, nx.empty_graph(4), tmp_path, talk=True, ticks=150, name="e1")
    w2, _, _ = _run(pz30, nx.empty_graph(4), tmp_path, talk=False, ticks=150, name="e2")
    assert w1.state_digest() == w2.state_digest()
