"""Deterministic controls. Their only puzzle input is a player's public projection."""

from random import Random

import numpy as np

from .keys import derive

SCRIPTS = ("idle", "first", "uniform", "uniform_snap", "silent", "relay", "exchange", "inspect")


def _place(v, policy, rng):
    if not v["held"]:
        return {"kind": "standby"}
    if not v["public"]:
        return {"kind": "idle"}
    x = np.asarray(v["held"])
    y = np.asarray(v["public"])
    excluded = {tuple(pair) for pair in v["failed"]}
    excluded.update((a, b) for a, b, s in v["inspected"] if s < 800)
    pairs = np.ones((len(x), len(y)), dtype=bool)
    row = {f: i for i, f in enumerate(x[:, 0])}
    col = {f: i for i, f in enumerate(y[:, 0])}
    for a, b in excluded:
        if a in col:
            a, b = b, a
        if a in row and b in col:
            pairs[row[a], col[b]] = False
    for face in v.get("reserved", ()):
        if face in col:
            pairs[:, col[face]] = False
    if not pairs.any() and v["clock"] == "seconds":
        return {"kind": "standby", "rounds": 1}
    if not pairs.any():
        return {"kind": "idle"}
    if policy in ("first", "uniform_snap"):
        options = np.flatnonzero(pairs)
        chosen = options[0] if policy == "first" else rng.choice(options)
    else:
        # Prefer candidates consistent with rounding and uncertainty, with fewer rivals.
        low, high = x[:, [2, 4]], x[:, [3, 5]]
        target = y[:, [2, 4]]
        possible = (
            (np.maximum(0, low[:, None] - 0.5) / 1.08 <= (target + 0.5) / 0.92)
            & ((high[:, None] + 0.5) / 0.92 >= (target - 0.5) / 1.08)
        ).all(axis=2) & pairs
        delta = np.abs(((np.log(low) + np.log(high)) / 2)[:, None] - np.log(target))
        scores = delta.sum(axis=2) + 0.035 * np.log1p(
            possible.sum(axis=0) + possible.sum(axis=1)[:, None]
        )
        scores[~possible] += 100
        scores[~pairs] = np.inf
        chosen = scores.argmin()
    i, j = divmod(int(chosen), len(y))
    a, b = int(x[i, 0]), int(y[j, 0])
    kind = "snap"
    if policy == "inspect" and not any([s, t] == sorted((a, b)) for s, t, _ in v["inspected"]):
        kind = "inspect"
    return {"kind": kind, "source": a, "target": b}


def _relay(v):
    if v["can_send"]:
        available = [c for c in v["cards"] if c["owner"] != v["actor"]]
        if available:
            # Forwarding does not branch on payload accuracy or on placement history.
            # Use a public clock address so different sleep histories cannot
            # change packet schedules in matched round-clock content controls.
            order = Random(derive("relay", v["actor"], v["now"]))
            links = sorted(v["neighbours"])
            available.sort(key=lambda c: c["card"])
            order.shuffle(links)
            order.shuffle(available)
            card = min(available, key=lambda c: c["owner"] not in links)
            unseen = [n for n in links if n not in card["visited"]]
            to = card["owner"] if card["owner"] in links else (unseen or links)[0]
            return {"kind": "forward", "card": card["card"], "to": to}
    return {"kind": "none"}


def scripted(policy, v, seed):
    if policy not in SCRIPTS:
        raise ValueError(f"Unknown script {policy}")
    if policy == "uniform":
        from .uniform import choose

        return choose(v, seed)
    if policy == "idle":
        return {"work": {"kind": "idle"}}
    work = _place(v, policy, Random(seed))
    packet = {"kind": "none"}
    if policy in ("relay", "exchange", "inspect"):
        packet = _relay(v)
        if packet["kind"] != "none" and work["kind"] == "standby":
            work = {"kind": "idle"}
    if policy == "exchange" and v["channel"] == "full":
        incoming = [q for q in v["requests"] if q["to"] == v["actor"]]
        outgoing = [q for q in v["requests"] if q["from"] == v["actor"]]
        if len(v["groups"]) > 1 and incoming:
            work = {"kind": "give", "piece": v["groups"][-1][0], "to": incoming[0]["from"]}
        if not v["groups"] and v["can_send"] and not outgoing and packet["kind"] == "none":
            packet = {"kind": "request_piece", "to": v["neighbours"][0]}
    return {"work": work, "packet": packet}
