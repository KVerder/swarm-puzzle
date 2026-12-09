import networkx as nx
import numpy as np

from swarm.analysis import timeline
from swarm.baselines import GreedyAgent, OracleAgent, RandomAgent, run
from swarm.engine import EngineConfig, World
from swarm.runlog import RunLogger, read_log


def _run(tmp_path, pz, agent, name, noise=0.0, ticks=600):
    w = World(pz, nx.cycle_graph(4), EngineConfig(seed=1, noise_sigma=noise))
    lg = RunLogger(tmp_path / f"{name}.jsonl", w)
    sc = run(w, agent, ticks, lg)
    lg.close()
    return w, sc, tmp_path / f"{name}.jsonl"


def test_timeline_oracle(tmp_path, pz16):
    w, sc, path = _run(tmp_path, pz16, OracleAgent(pz16), "o")
    tl = timeline(path)
    assert tl["final_correct"] == sc["n_correct"] == tl["n_free"]
    assert tl["final_wrong"] == 0 and tl["t100"] is not None and tl["t50"] <= tl["t90"] <= tl["t100"]
    assert np.all(np.diff(tl["correct"]) >= 0)  # oracle never loses progress


def test_timeline_matches_scores_for_noisy_runs(tmp_path, pz16):
    for name, agent, noise in [("r", RandomAgent(2), 0.0), ("g", GreedyAgent(0.5, seed=1), 0.3)]:
        w, sc, path = _run(tmp_path, pz16, agent, name, noise)
        tl = timeline(path)
        assert tl["final_correct"] == sc["n_correct"]
        assert tl["final_wrong"] == sc["n_wrong"]


def test_eval_lines_never_reach_agents(tmp_path, pz16):
    """eval lines are written by the logger only; the engine's history (what agents could be
    shown) has no correctness field."""
    w, sc, path = _run(tmp_path, pz16, RandomAgent(0), "x")
    assert any(r["type"] == "eval" for r in read_log(path))
    assert all("correct" not in h["result"] for h in w.history)


def test_timeline_counts_removals(tmp_path, pz16):
    w = World(pz16, nx.complete_graph(1), EngineConfig(seed=0))
    lg = RunLogger(tmp_path / "rm.jsonl", w)
    part = pz16.true_partner()
    sid = next(s for s in w.held(0) for fi in range(w.n_faces(s)) if w.is_placed(part[(s, fi)][0]))
    fi = next(f for f in range(w.n_faces(sid)) if w.is_placed(part[(sid, f)][0]))
    for act in [("snap", sid, fi) + part[(sid, fi)], ("remove", sid)]:
        while not w.is_idle(0):
            w.step(); lg.after_step()
        w.submit(0, act); w.step(); lg.after_step()
    lg.final({}); lg.close()
    tl = timeline(tmp_path / "rm.jsonl")
    assert tl["placements"] == 1 and tl["removals"] == 1 and tl["final_correct"] == 0
    assert tl["correct"].max() == 1
