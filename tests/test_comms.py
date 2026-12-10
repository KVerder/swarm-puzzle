import networkx as nx
import pytest

from swarm.analysis import timeline
from swarm.engine import EngineConfig, World, count_tokens
from swarm.runlog import RunLogger, replay


def w_(pz, g, **kw):
    return World(pz, g, EngineConfig(**kw))


def msgs(w, a):
    return [m for m in w.read_inbox(a) if m["type"] == "message"]


def test_token_counter():
    assert count_tokens("") == 0
    assert count_tokens("abcd") == 1 and count_tokens("abcde") == 2
    assert count_tokens("é" * 4) == 2          # bytes, not characters
    assert count_tokens("a b  c", "words") == 3
    with pytest.raises(ValueError):
        count_tokens("x", "nope")


def test_neighbours_only_and_delivery(pz16, path3):
    w = w_(pz16, path3)                          # 0 - 1 - 2
    w.submit_message(0, 1, "hello")
    w.submit_message(0, 2, "secret")             # not a neighbour
    w.step()
    hist = [h for h in w.history if "message" in h]
    assert hist[0]["result"]["ok"] and not hist[1]["result"]["ok"]
    m = msgs(w, 1)
    assert len(m) == 1 and m[0]["from"] == 0 and m[0]["text"] == "hello" and m[0]["tick"] == 0
    assert msgs(w, 2) == []


def test_broadcast_and_cost(pz16):
    g = nx.star_graph(3)                         # 0 is the hub
    w = w_(pz16, g, broadcast_charges_per_recipient=False)
    w.submit_message(0, "all", "x" * 40)         # 10 tokens
    w.step()
    assert all(len(msgs(w, a)) == 1 for a in (1, 2, 3))
    assert w.tokens_used == 10
    w2 = w_(pz16, g, broadcast_charges_per_recipient=True)
    w2.submit_message(0, "all", "x" * 40)
    w2.step()
    assert w2.tokens_used == 30


def test_cap_budget_and_rate(pz16, ring4):
    w = w_(pz16, ring4, msg_cap_tokens=5, token_budget=12, max_msgs_per_tick=1)
    w.submit_message(0, 1, "x" * 24)             # 6 tokens > cap
    w.step()
    assert not w.history[-1]["result"]["ok"] and "cap" in w.history[-1]["result"]["error"]
    assert w.tokens_used == 0
    w.submit_message(0, 1, "x" * 20)             # 5
    w.submit_message(0, 3, "x" * 20)             # 2nd message this tick -> rejected
    w.submit_message(1, 2, "x" * 20)             # 5 (another agent, same shared budget)
    w.step()
    res = [h["result"]["ok"] for h in w.history if "message" in h][-3:]
    assert sorted(res) == [False, True, True]
    assert w.tokens_used == 10 and w.budget_left() == 2
    w.submit_message(2, 3, "x" * 12)             # 3 > 2 left
    w.step()
    assert "budget" in w.history[-1]["result"]["error"]
    w.submit_message(2, 3, "x" * 8)              # 2: exactly fits
    w.step()
    assert w.history[-1]["result"]["ok"] and w.budget_left() == 0


def test_messages_do_not_block_actions(pz16, ring4):
    w = w_(pz16, ring4)
    h = w.held(0)[0]
    w.submit_message(0, 1, "trying a fit")
    w.submit(0, ("fit", h, 0, pz16.anchors[0], 0))
    res = w.step()
    assert res[0]["ok"] and "score" in res[0]
    assert len(msgs(w, 1)) == 1


@pytest.mark.parametrize("bad_to", [5, "1", 1.0, None, True])
def test_bad_recipients(pz16, ring4, bad_to):
    w = w_(pz16, ring4)
    w.submit_message(0, bad_to, "hi")
    w.step()
    assert not w.history[-1]["result"]["ok"]


def test_bad_text(pz16, ring4):
    w = w_(pz16, ring4)
    w.submit_message(0, 1, 123)
    w.step()
    assert not w.history[-1]["result"]["ok"]
    with pytest.raises(ValueError):
        w.submit_message(9, 1, "x")


def test_messages_replay_and_analysis(tmp_path, pz16, ring4):
    w = w_(pz16, ring4, token_budget=60, seed=2)
    lg = RunLogger(tmp_path / "m.jsonl", w)
    for t in range(12):
        for a in range(4):
            w.submit_message(a, "all" if t % 3 == 0 else (a + 1) % 4, f"agent {a} tick {t} says hi")
            if w.is_idle(a) and w.held(a):
                w.submit(a, ("fit", w.held(a)[0], 0, pz16.anchors[t % 3], 0))
        w.step()
        lg.after_step()
    lg.final({})
    lg.close()
    w2, ok, problems = replay(tmp_path / "m.jsonl", pz16)
    assert ok, problems
    assert w2.tokens_used == w.tokens_used and w2.msgs_by_edge == w.msgs_by_edge
    tl = timeline(tmp_path / "m.jsonl")
    assert tl["message_tokens"] == w.tokens_used
    assert tl["messages_failed"] > 0                     # budget ran out
    assert sum(tl["messages_per_edge"].values()) == sum(w.msgs_by_edge.values())
