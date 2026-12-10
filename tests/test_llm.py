"""Thinking accounting (swarm/llm.py): usage parsing, cognition log records, per-agent totals,
and that accounting never touches the game state or replay."""
import networkx as nx
import pytest

from swarm.analysis import timeline
from swarm.baselines import GreedyAgent, run
from swarm.engine import EngineConfig, World
from swarm.llm import usage_from_ollama
from swarm.runlog import RunLogger, replay


def test_usage_from_ollama_estimates_thinking_share():
    resp = {"message": {"thinking": "t" * 800, "content": "x" * 50, "tool_calls": []},
            "eval_count": 394, "prompt_eval_count": 1800, "prompt_eval_cached_count": 1200,
            "total_duration": 2_500_000_000, "load_duration": 100_000_000}
    u = usage_from_ollama(resp, 2.7)
    answer = 50 + len("[]")
    assert u["output_tokens"] == 394 and u["prompt_tokens"] == 1800 and u["prompt_cached_tokens"] == 1200
    assert u["thinking_tokens_est"] == round(394 * 800 / (800 + answer))
    assert u["server_s"] == 2.5 and u["load_s"] == 0.1 and u["wall_s"] == 2.7
    none = usage_from_ollama({"message": {"content": "hi"}, "eval_count": 3}, 0.1)
    assert none["thinking_tokens_est"] == 0


class Thinker(GreedyAgent):
    """Greedy agent that pretends to call a model before each decision."""

    def act(self, w, me):
        w.record_cognition(me, wall_s=1.5, prompt_tokens=100, output_tokens=40, thinking_tokens_est=30)
        return super().act(w, me)


def test_cognition_logged_summed_and_ignored_by_replay(pz30, tmp_path):
    def go(agent_cls, name):
        w = World(pz30, nx.cycle_graph(3), EngineConfig(seed=4, noise_sigma=0.1))
        path = tmp_path / f"{name}.jsonl"
        lg = RunLogger(path, w, {})
        run(w, {a: agent_cls(seed=a) for a in range(3)}, 40, lg)
        lg.close()
        return w, path
    w1, p1 = go(Thinker, "think")
    w0, _ = go(GreedyAgent, "plain")
    assert w1.state_digest() == w0.state_digest()          # accounting changes nothing
    tl = timeline(p1)
    tot = tl["cognition"]["total"]["round"]
    n = tot["calls"]
    assert n > 0 and tot["wall_s"] == pytest.approx(1.5 * n) and tot["thinking_tokens_est"] == 30 * n
    assert sum(tl["cognition"][a]["round"]["calls"] for a in range(3)) == n
    _, ok, notes = replay(p1, pz30)
    assert ok, notes
    with pytest.raises(ValueError):
        w1.record_cognition(99, wall_s=1)
