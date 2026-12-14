import json

import networkx as nx
import numpy as np
import pytest

from swarm import geometry as G
from swarm.baselines import GreedyAgent, OracleAgent, RandomAgent, run
from swarm.engine import EngineConfig, World
from swarm.runlog import RunLogger, read_log, replay
from swarm.scoring import (VisualScorer, adjacency_accuracy, placement_counts, pose_ok, score_state,
                           ssim)


@pytest.fixture(scope="module")
def vis16(pz16):
    return VisualScorer(pz16, size=96)


# ------------------------------------------------------------------ scoring


def test_complete_assembly_scores_perfect(pz16, vis16):
    poses = {s.id: s.true_pose for s in pz16.shards}
    sc = score_state(pz16, poses, vis16)
    assert sc["adjacency_accuracy"] == 1.0 and sc["placed_correct"] == 1.0 and sc["n_wrong"] == 0
    assert sc["silhouette_iou"] == pytest.approx(1.0) and sc["ssim"] == pytest.approx(1.0)


def test_anchors_only_scores_low(pz16, vis16):
    poses = {a: pz16.shards[a].true_pose for a in pz16.anchors}
    sc = score_state(pz16, poses, vis16)
    assert sc["placed_correct"] == 0.0 and sc["adjacency_accuracy"] == 0.0
    assert sc["silhouette_iou"] < 0.6


def test_rigidly_moved_assembly_is_wrong_in_world_but_pairs_ok(pz16):
    """Shift every non-anchor shard by 5 mm: world placement wrong, relative pairs among
    them still correct (adjacency is relative), anchor-to-shard pairs wrong."""
    T = G.make_pose(np.eye(3), np.array([0.005, 0, 0]))
    poses = {s.id: (s.true_pose if s.id in pz16.anchors else T @ s.true_pose) for s in pz16.shards}
    c, w, n = placement_counts(pz16, poses)
    assert c == 0 and w == n
    acc = adjacency_accuracy(pz16, poses)
    anchors = set(pz16.anchors)
    pairs = {(a, b) for a, _, b, _ in pz16.adjacency if not (a in anchors and b in anchors)}
    expect = sum(1 for a, b in pairs if a not in anchors and b not in anchors) / len(pairs)
    assert acc == pytest.approx(expect)


def test_pose_tolerance():
    I = np.eye(4)
    assert pose_ok(I, G.make_pose(np.eye(3), np.array([0.0009, 0, 0])))
    assert not pose_ok(I, G.make_pose(np.eye(3), np.array([0.0011, 0, 0])))
    c, s = np.cos(np.radians(3)), np.sin(np.radians(3))
    assert not pose_ok(I, G.make_pose(np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]), np.zeros(3)))


def test_ssim_basic():
    rng = np.random.default_rng(0)
    x = rng.uniform(0, 255, (64, 64))
    assert ssim(x, x) == pytest.approx(1.0)
    assert ssim(x, 255 - x) < 0.1


# ------------------------------------------------------------------ baselines


@pytest.mark.parametrize("graph", [nx.complete_graph(4), nx.cycle_graph(4), nx.empty_graph(4), nx.complete_graph(1)])
def test_oracle_solves_everything(pz16, graph):
    w = World(pz16, graph, EngineConfig(seed=0))
    sc = run(w, OracleAgent(pz16), 2000)
    assert sc["placed_correct"] == 1.0 and sc["adjacency_accuracy"] == 1.0 and sc["n_wrong"] == 0


def test_random_is_floor(pz30):
    w = World(pz30, nx.complete_graph(4), EngineConfig(seed=0))
    sc = run(w, RandomAgent(0), 2000)
    assert sc["placed_correct"] < 0.1


def test_greedy_noise_free_solves(pz16):
    w = World(pz16, nx.complete_graph(4), EngineConfig(seed=0))
    sc = run(w, GreedyAgent(0.5), 4000)
    assert sc["placed_correct"] == 1.0


# ------------------------------------------------------------------ logs + replay


def _logged_run(tmp_path, pz, agent, cfg, graph, name):
    w = World(pz, graph, cfg)
    lg = RunLogger(tmp_path / f"{name}.jsonl", w, {"agent": name})
    sc = run(w, agent, 600, lg, score_every=10)
    lg.close()
    return w, sc, tmp_path / f"{name}.jsonl"


@pytest.mark.parametrize("name,agent_fn,noise", [
    ("oracle", lambda pz: OracleAgent(pz), 0.0),
    ("random", lambda pz: RandomAgent(1), 0.0),
    ("greedy_noisy", lambda pz: GreedyAgent(0.5, seed=2), 0.15),
])
def test_replay_reproduces_run(tmp_path, pz16, name, agent_fn, noise):
    w, sc, path = _logged_run(tmp_path, pz16, agent_fn(pz16), EngineConfig(seed=5, noise_sigma=noise),
                              nx.cycle_graph(3), name)
    recs = read_log(path)
    assert recs[0]["type"] == "header" and recs[-1]["type"] == "final"
    assert recs[-1]["scores"]["placed_correct"] == sc["placed_correct"]
    w2, ok, problems = replay(path, pz16)
    assert ok, problems
    assert w2.state_digest() == w.state_digest()


def test_replay_detects_tampering(tmp_path, pz16):
    w, sc, path = _logged_run(tmp_path, pz16, RandomAgent(3), EngineConfig(seed=1), nx.cycle_graph(3), "t")
    lines = path.read_text().splitlines()
    for k, line in enumerate(lines):
        r = json.loads(line)
        if r["type"] == "action" and r["action"][0] == "snap":
            r["action"][4] = (r["action"][4] + 1) % 3
            lines[k] = json.dumps(r)
            break
    path.write_text("\n".join(lines) + "\n")
    _, ok, problems = replay(path, pz16)
    assert not ok and problems


def test_log_has_every_action(tmp_path, pz16):
    w, sc, path = _logged_run(tmp_path, pz16, GreedyAgent(0.5), EngineConfig(seed=0), nx.complete_graph(2), "g")
    recs = read_log(path)
    acts = [r for r in recs if r["type"] == "action"]
    assert len(acts) == len(w.history)
    ticks = [r for r in recs if r["type"] == "tick"]
    assert len(ticks) == w.tick
    assert any("scores" in r for r in ticks)


def test_header_only_is_incomplete(tmp_path,pz16):
    w=World(pz16,nx.path_graph(2),EngineConfig())
    path=tmp_path/"header.jsonl"
    RunLogger(path,w,{}).close()
    assert not replay(path,pz16)[1]
