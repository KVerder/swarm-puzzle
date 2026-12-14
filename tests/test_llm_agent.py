"""LLM agent harness with a scripted backend (no model needed): observation content, tool calls
to engine actions, messages and notes, cognition records, invalid calls."""
import networkx as nx

from swarm.baselines import run
from swarm.engine import EngineConfig, World
from swarm.llm_agent import TOOLS, LLMAgent


class Scripted:
    """Backend returning queued replies; records the observations it was shown."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def chat(self, messages, tools=None, think=False):
        self.seen.append(messages[-1]["content"])
        msg = self.replies.pop(0) if self.replies else {"content": "", "tool_calls": []}
        return msg, {"wall_s": 0.5, "prompt_tokens": 100, "output_tokens": 20, "thinking_tokens_est": 5}


def call(name, **args):
    return {"function": {"name": name, "arguments": args}}


def test_tools_cover_actions():
    names = {t["function"]["name"] for t in TOOLS}
    assert {"fit", "snap", "check", "join", "split", "remove", "give", "request_compare", "accept_compare",
            "decline_compare", "wait", "send_message", "write_note"} == names


def test_observation_and_tool_calls(pz30):
    w = World(pz30, nx.path_graph(2), EngineConfig(seed=1, noise_sigma=0.1))
    a = w.held(0)[0]
    anc = pz30.anchors[0]
    be = Scripted([
        {"tool_calls": [call("fit", my_shard=a, my_face=0, target_shard=anc, target_face=0),
                        call("send_message", to="1", text="hello"), call("write_note", text="try anchors first")]},
        {"tool_calls": [call("snap", my_shard=a, my_face=0)]},          # missing arguments
        {"content": "thinking aloud, no tool"},
    ])
    ag = LLMAgent(backend=be, strategy_log="be careful", cap_s=60)
    run(w, {0: ag, 1: LLMAgent(backend=Scripted([]), cap_s=60)}, 12)
    obs = be.seen[0]
    for part in ("You are agent 0", "Shards you hold", "Neighbours' shards", "agent 1:", "Open faces on the vase",
                 "Compare requests open to you: none",
                 "strategy log", "be careful"):
        assert part in obs, part
    assert str(a) in obs and f"{anc}.f0" in obs
    assert "Your note: try anchors first" in be.seen[1]
    assert f'["fit", {a}, 0, {anc}, 0] -> {{"score"' in be.seen[1]           # last result shown
    assert ag.invalid_calls == 1 and "missing arguments" in be.seen[2]
    hist = [h for h in w.history if "message" in h]
    assert hist and hist[0]["message"] == {"to": 1, "text": "hello"} and hist[0]["result"]["ok"]
    fits = [h for h in w.history if "action" in h and h["action"][0] == "fit" and h["agent"] == 0]
    assert fits and fits[0]["result"]["ok"]
    cog = [h for h in w.history if "cognition" in h and h["agent"] == 0]
    assert len(cog) == ag.calls >= 3 and cog[0]["cognition"]["phase"] == "round"
    waits = [h for h in w.history if "action" in h and h["action"] == ["wait"] and h["agent"] == 0]
    assert waits                                     # no tool call -> wait


def test_malformed_destination_cannot_broadcast_or_change_note(pz16):
    w = World(pz16, nx.complete_graph(3))
    for address in ("--1", "agent 1", None, 10):
        ag = LLMAgent(backend=Scripted([]),cap_s=60)
        reply = {"tool_calls":[call("write_note",text="unsafe"),call("send_message",to=address,text="hello")]}
        ag.apply_reply(w,0,(reply,{}))
        assert not w._pending_msgs and ag.note != "unsafe" and ag.invalid_calls==1


def test_expired_inbox_request_is_not_presented_as_new(pz16):
    w = World(pz16, nx.path_graph(2), EngineConfig(request_ttl=2))
    w.submit(0, ("request_compare",w.held(0)[0],0,1,w.held(1)[0],0))
    w.step()
    agent = LLMAgent(backend=Scripted([]),cap_s=60)
    agent.before_tick(w,1)
    assert "remaining_seconds" in agent.observation(w,1)
    w.step()
    assert "compare_request" not in agent.observation(w,1)
