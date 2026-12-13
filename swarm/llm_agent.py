"""LLM agent harness (first version; protocol: docs/PROTOCOL.md).

One `LLMAgent` per agent. Whenever the agent is idle the runner calls `act()`: it builds one
observation from the engine, sends it with the tool list to the model, and turns the reply's
tool calls into at most one physical action plus at most one message (and an optional note).
Every model call is logged as a `cognition` record (time and tokens, separate from game time).

Design rules:
- No strategy hints. The system prompt states the mechanics, the tools and the goal only, and
  is identical for every graph.
- Single-turn calls with bounded context: memory within a try is the agent's own note
  (`write_note`), its recent results and its inbox; across tries, its strategy log.
- The engine validates everything; an invalid call costs no game time and is reported back in
  the next observation.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .engine import World

SYSTEM = """You are one of several agents rebuilding a broken ceramic vase on a table. Each agent sits at its own place at the table and can talk only to its neighbours in a fixed network.

Mechanics:
- Some shards are in your hands or on your bench; some are already attached to the vase. Every shard has break faces. Two shards belong together when a face of one fits a face of the other.
- Face sizes you see are rough estimates (each agent sees them slightly differently). Comparing two faces (fit) gives a noisy reading from 0 (no fit) to 1. Repeating the same comparison yourself gives the same reading; another agent's reading has its own independent noise.
- check inspects a seam between two pieces that are attached (on the vase, or joined on your bench). It is almost noise-free.
- snap attaches your piece (and anything joined to it) to the vase, face against face. Any agent may remove any attached piece (anchors excepted); it then goes into the remover's hands.
- join attaches two of your own pieces to each other on your bench; split detaches one.
- You can see which shards your neighbours hold. You can ask a neighbour to compare one of your pieces with one of theirs, with one of your own, or with a piece on the vase (request_compare); they decide whether to accept. You can give a piece (with anything joined to it) to a neighbour.
- Every action takes physical time (your hand moves pieces). Thinking takes no game time. Messages cost tokens; a message reaches neighbours on the next tick.
- Goal: as many shards correctly attached to the vase as possible before time runs out.

Each turn: call at most one action tool and optionally send_message and write_note. Use only ids that appear in the observation."""


def _fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": required}}}


_I = {"type": "integer"}
PAIR = {"my_shard": _I, "my_face": _I, "target_shard": _I, "target_face": _I}
TOOLS = [
    _fn("fit", "Hold a face of a shard you hold against a face of another shard you hold or one on the vase; returns a noisy fit reading 0..1.", PAIR, list(PAIR)),
    _fn("snap", "Attach your shard (and anything joined to it) to the vase, face against face.", PAIR, list(PAIR)),
    _fn("check", "Inspect the seam between two attached faces (both on the vase, or joined on your bench); almost noise-free reading 0..1.",
        {"shard_a": _I, "face_a": _I, "shard_b": _I, "face_b": _I}, ["shard_a", "face_a", "shard_b", "face_b"]),
    _fn("join", "Attach your shard other_shard (with anything joined to it) to your shard my_shard on your bench, face against face.",
        {"my_shard": _I, "my_face": _I, "other_shard": _I, "other_face": _I}, ["my_shard", "my_face", "other_shard", "other_face"]),
    _fn("split", "Detach one shard from what it is joined to on your bench.", {"shard": _I}, ["shard"]),
    _fn("remove", "Take an attached shard off the vase into your hands (not anchors).", {"shard": _I}, ["shard"]),
    _fn("give", "Give a shard you hold (with anything joined to it) to a neighbour.", {"shard": _I, "neighbour": _I}, ["shard", "neighbour"]),
    _fn("request_compare", "Ask a neighbour to compare your shard's face with a face of: a shard they hold, another shard of yours, or a shard on the vase.",
        {"my_shard": _I, "my_face": _I, "neighbour": _I, "target_shard": _I, "target_face": _I},
        ["my_shard", "my_face", "neighbour", "target_shard", "target_face"]),
    _fn("accept_compare", "Accept a neighbour's compare request (you both take time for it).", {"request_id": _I}, ["request_id"]),
    _fn("decline_compare", "Decline a neighbour's compare request.", {"request_id": _I}, ["request_id"]),
    _fn("wait", "Do nothing for a moment.", {}, []),
    _fn("send_message", "Send a short text message to one neighbour (its id) or to all neighbours ('all').",
        {"to": {"type": "string"}, "text": {"type": "string"}}, ["to", "text"]),
    _fn("write_note", "Replace your private note for this try (kept between your turns).", {"text": {"type": "string"}}, ["text"]),
]
ARGS = {"fit": ["my_shard", "my_face", "target_shard", "target_face"],
        "snap": ["my_shard", "my_face", "target_shard", "target_face"],
        "check": ["shard_a", "face_a", "shard_b", "face_b"],
        "join": ["my_shard", "my_face", "other_shard", "other_face"],
        "split": ["shard"], "remove": ["shard"], "give": ["shard", "neighbour"],
        "request_compare": ["my_shard", "my_face", "neighbour", "target_shard", "target_face"],
        "accept_compare": ["request_id"], "decline_compare": ["request_id"], "wait": []}


@dataclass
class LLMAgent:
    backend: object                      # .chat(messages, tools, think) -> (message, usage)
    strategy_log: str = ""
    think: bool | str = False
    try_index: int = 1
    n_tries: int = 10
    cap_s: float = 600.0
    tick_s: float = 0.1
    recent: int = 10
    note_cap: int = 1200                 # characters
    msg_cap_chars: int = 600
    inbox: list = field(default_factory=list)
    results: list = field(default_factory=list)
    note: str = ""
    _last: tuple | None = None
    calls: int = 0
    invalid_calls: int = 0

    # ------------------------------------------------------------ hooks
    def before_tick(self, w: World, me: int):
        for m in w.read_inbox(me):
            self.inbox.append(m)

    def observe(self, me: int, r: dict):
        if self._last is not None:
            self.results.append({"action": list(self._last), "result": r})
            self.results = self.results[-self.recent:]
            self._last = None

    # ------------------------------------------------------------ observation
    def observation(self, w: World, me: int) -> str:
        t = w.tick * self.tick_s
        L = [f"You are agent {me}. Try {self.try_index} of {self.n_tries}. Time {t:.1f} s of {self.cap_s:.0f} s "
             f"({max(self.cap_s - t, 0):.0f} s left).",
             f"Your neighbours: {w.neighbours(me)}."]
        left = w.budget_left()
        if left is not None:
            L.append(f"Shared token budget left: {left}.")
        L.append("Shards you hold (perceived face sizes: area cm2 / perimeter cm):")
        for sid in w.held(me):
            d = w.describe_shard(sid, me)
            faces = ", ".join(f"f{f['face']} {f['area_cm2']}/{f['perimeter_cm']}" for f in d["faces"])
            grp = w.group_members(sid)
            joined = f"; joined with {[x for x in grp if x != sid]}" if len(grp) > 1 else ""
            L.append(f"- shard {sid}: glaze {d['mean_glaze_rgb']}; {faces}{joined}")
        L.append("Neighbours' shards:")
        for b, ss in w.neighbour_holdings(me).items():
            L.append(f"- agent {b}: {ss if ss else 'none'}")
        L.append("Open faces on the vase (shard, face, perceived area/perimeter):")
        L.append(", ".join(f"{s}.f{f} {a}/{p}" for s, f in w.open_faces() for a, p in [w.perceived_face_size(me, s, f)])
                 or "none")
        reqs = w.open_requests(me)
        L.append("Compare requests open to you: " + (json.dumps(reqs) if reqs else "none"))
        if self.results:
            L.append("Your recent actions and results (oldest first):")
            for x in self.results:
                L.append(f"- {json.dumps(x['action'])} -> {json.dumps(x['result'])}")
        msgs = [m for m in self.inbox if m["type"] != "compare_result"] + [m for m in self.inbox if m["type"] == "compare_result"]
        if msgs:
            L.append("New since your last turn:")
            for m in msgs:
                m = {k: v for k, v in m.items() if k not in ("tick",)}
                L.append(f"- {json.dumps(m)}")
        if self.note:
            L.append(f"Your note: {self.note}")
        if self.strategy_log:
            L.append(f"Your strategy log from earlier tries:\n{self.strategy_log}")
        return "\n".join(L)

    # ------------------------------------------------------------ decision
    def act(self, w: World, me: int):
        reply = self.query(self.observation(w, me))
        return self.apply_reply(w, me, reply)

    def query(self, obs: str):
        return self.backend.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": obs}],
                                 tools=TOOLS, think=self.think)

    def apply_reply(self, w: World, me: int, reply):
        self.inbox = []
        msg, usage = reply
        self.calls += 1
        w.record_cognition(me, phase="round", **usage)
        action = None
        sent = False
        for call in msg.get("tool_calls") or []:
            fn = call.get("function", {})
            name, args = fn.get("name"), fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = None
            if not isinstance(args, dict):
                self.invalid_calls += 1
                self.results.append({"action": [name], "result": {"ok": False, "error": "arguments must be an object"}})
                continue
            if name == "send_message" and not sent:
                to = str(args.get("to", "all")).strip()
                to = int(to) if to.lstrip("-").isdigit() else "all"
                w.submit_message(me, to, str(args.get("text", ""))[: self.msg_cap_chars])
                sent = True
            elif name == "write_note":
                self.note = str(args.get("text", ""))[: self.note_cap]
            elif name in ARGS and action is None:
                try:
                    action = (name, *[args[k] for k in ARGS[name]])
                except KeyError:
                    self.invalid_calls += 1
                    self.results.append({"action": [name, args], "result": {"ok": False, "error": "missing arguments"}})
        if action is None:
            action = ("wait",)
        self._last = action
        return action
