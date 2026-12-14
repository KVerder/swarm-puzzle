"""Process metrics from a run log alone (no replay needed): accuracy over time, time to
50 % / 90 % correct, wrong placements, removals, gives, joint compares, per-agent activity.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from .runlog import read_log


def placement_events(recs):
    """Select the physical clock when present. Older physical logs lack a pickup timestamp."""
    physical = bool(recs[0].get("meta", {}).get("physics")) or any(
        r.get("event") == "landed" or "physical_correct" in r.get("scores", {}) for r in recs)
    add = "landed" if physical else "placed"
    remove = "lifted" if recs[-1].get("physical_events")==2 else "removed"
    for event in sorted((r for r in recs if r["type"]=="eval"),key=lambda r:r["tick"]):
        if event["event"] in (add,remove):
            yield dict(event,event="placed" if event["event"]==add else "removed")


def timeline(path) -> dict:
    recs = read_log(path)
    hdr = recs[0]
    n_free = hdr["puzzle_params"]["n_shards"] - len(hdr["anchors"])
    end = max((r.get("tick", 0) for r in recs if r["type"] in ("tick", "final")), default=0)
    correct = np.zeros(end + 1, int)
    wrong = np.zeros(end + 1, int)
    state: dict[int, bool] = {}   # placed shard -> correct?
    events = list(placement_events(recs))
    k = 0
    c = w = 0
    for t in range(end + 1):
        while k < len(events) and events[k]["tick"] <= t:
            e = events[k]
            if e["event"] == "placed":
                state[e["shard"]] = e["correct"]
                c += e["correct"]
                w += not e["correct"]
            elif e["event"] == "removed" and e["shard"] in state:
                was = state.pop(e["shard"])
                c -= was
                w -= not was
            k += 1
        correct[t], wrong[t] = c, w
    frac = correct / n_free if n_free else np.ones_like(correct, float)

    def first(th):
        idx = np.where(frac >= th)[0]
        return int(idx[0]) if len(idx) else None

    # thinking, accounted separately from physical time (swarm/llm.py)
    cog_keys = ("wall_s", "server_s", "prompt_tokens", "prompt_cached_tokens", "output_tokens",
                "thinking_tokens_est")
    cognition: dict = {}
    for r in recs:
        if r["type"] != "cognition":
            continue
        cg = r["cognition"]
        for who in ("total", r["agent"]):
            d = cognition.setdefault(who, {}).setdefault(cg.get("phase", "round"),
                                                         {"calls": 0, **{k: 0 for k in cog_keys}})
            d["calls"] += 1
            for k in cog_keys:
                d[k] += cg.get(k, 0) or 0
    msgs = [r for r in recs if r["type"] == "action" and "message" in r]
    acts = [r for r in recs if r["type"] == "action" and "action" in r]
    kinds = Counter((r["action"][0], r["result"]["ok"]) for r in acts)
    per_agent = Counter(r["agent"] for r in acts)
    removed_wrong = sum(1 for e in events if e["event"] == "removed")
    return {
        "n_free": n_free, "ticks": end, "correct": correct, "wrong": wrong, "frac_correct": frac,
        "t50": first(0.5), "t90": first(0.9), "t100": first(1.0),
        "final_correct": int(c), "final_wrong": int(w),
        "placements": sum(1 for e in events if e["event"] == "placed"),
        "wrong_placements_total": sum(1 for e in events if e["event"] == "placed" and not e["correct"]),
        "removals": removed_wrong,
        "gives": kinds[("give", True)], "joint_compares": kinds[("accept_compare", True)],
        "fits": kinds[("fit", True)], "failed_actions": sum(v for (k_, ok), v in kinds.items() if not ok),
        "actions_per_agent": dict(per_agent),
        "messages_sent": sum(1 for m in msgs if m["result"]["ok"]),
        "messages_failed": sum(1 for m in msgs if not m["result"]["ok"]),
        "message_tokens": sum(m["result"].get("cost", 0) for m in msgs if m["result"]["ok"]),
        "messages_per_edge": dict(Counter((m["agent"], r) for m in msgs if m["result"]["ok"]
                                          for r in m["result"]["recipients"])),
        "cognition": cognition,   # {"total"|agent: {phase: {calls, wall_s, ..., thinking_tokens_est}}}
    }
