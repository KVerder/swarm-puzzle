import networkx as nx
import numpy as np

from swarm.asset import save_puzzle, load_puzzle
from swarm.baselines import GreedyAgent, run
from swarm.engine import EngineConfig, World
from swarm.fitcache import FitCache, puzzle_fingerprint


def _run(pz, cache=None, seed=3):
    w = World(pz, nx.cycle_graph(4), EngineConfig(seed=seed, noise_sigma=0.15), fit_cache=cache)
    sc = run(w, {a: GreedyAgent(seed=a, max_candidates=80) for a in range(4)}, 200)
    return w, sc


def test_cached_runs_are_identical_and_hit(tmp_path, pz16):
    save_puzzle(pz16, tmp_path / "p")
    pz = load_puzzle(tmp_path / "p")
    w0, sc0 = _run(pz)                          # no cache
    c1 = FitCache.for_puzzle_dir(tmp_path / "p")
    w1, sc1 = _run(pz, c1)                      # cold cache
    c1.close()
    c2 = FitCache.for_puzzle_dir(tmp_path / "p")
    w2, sc2 = _run(pz, c2)                      # warm cache
    assert c2.misses == 0 and c2.hits > 50
    c2.close()
    assert w0.state_digest() == w1.state_digest() == w2.state_digest()
    assert w0.history == w1.history == w2.history
    assert sc0 == sc1 == sc2


def test_cache_roundtrip_exact(tmp_path, pz16):
    save_puzzle(pz16, tmp_path / "p")
    pz = load_puzzle(tmp_path / "p")
    w = World(pz, nx.complete_graph(1))
    a, i, b, j = pz.adjacency[0]
    m = w.match(a, i, b, j)
    c = FitCache.for_puzzle_dir(tmp_path / "p")
    c.put((a, i, b, j), m)
    c.flush()
    m2 = c.get((a, i, b, j))
    assert np.array_equal(m.rel_pose, m2.rel_pose) and m.geo_rms == m2.geo_rms
    assert m.tex_diff == m2.tex_diff and m.area_ratio == m2.area_ratio
    c.close()


def test_cache_wiped_when_puzzle_changes(tmp_path, pz16, pz30):
    save_puzzle(pz16, tmp_path / "p")
    c = FitCache.for_puzzle_dir(tmp_path / "p")
    w = World(load_puzzle(tmp_path / "p"), nx.complete_graph(1), fit_cache=c)
    a, i, b, j = pz16.adjacency[0]
    w.match(a, i, b, j)
    c.close()
    assert FitCache.for_puzzle_dir(tmp_path / "p").size() == 1
    save_puzzle(pz30, tmp_path / "p")           # different puzzle, same directory
    c = FitCache.for_puzzle_dir(tmp_path / "p")
    assert c.wiped and c.size() == 0
    c.close()
    assert puzzle_fingerprint(tmp_path / "p")


def test_boundary_cache_cold_replay_and_fixture_isolation():
    from swarm.fitcache import BoundaryCache

    manifest = {"digest": "public", "private_hashes": {"puzzle.json": "a", "puzzle.npz": "b"}}
    live, replay = BoundaryCache(capacity=1), BoundaryCache()
    pair = ("1.0", "2.1")

    def measure(cache, value, key=pair):
        cache.bind(manifest)
        return cache.get(key, lambda *args: value, {}, {})

    assert measure(live, 0.25) == measure(live, 0.5) == 0.25
    assert measure(replay, 0.5) == 0.5
    manifest["digest"] = "other"
    assert measure(live, 0.8) == 0.8
    manifest["private_hashes"]["puzzle.npz"] = "changed geometry"
    assert measure(live, 0.6) == 0.6
    assert measure(live, 0.1, ("1.0", "3.0")) == 0.1
    assert measure(live, 0.4) == 0.4
    assert len(live.scores) == 1 and live.hits == 1 and live.misses == 5
