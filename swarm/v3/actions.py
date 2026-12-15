"""Admissibility is a function of the same information given to the player."""

from copy import deepcopy
from unicodedata import category


def text_ok(value, limit):
    return (
        isinstance(value, str)
        and len(value) <= limit
        and not any(category(c) in ("Cc", "Cs") for c in value)
    )


def shape(action, fields=(), optional=()):
    keys = set(action) - {"kind"}
    return set(fields) <= keys <= set(fields) | set(optional)


def integer(v):
    return type(v) is int and v >= 0


def work_ok(v, w):
    if not isinstance(w, dict):
        return False
    kind = w.get("kind")
    if kind == "idle":
        return shape(w)
    if kind == "standby":
        return shape(w, (), ["rounds"]) and (
            "rounds" not in w or integer(w["rounds"]) and 1 <= w["rounds"] <= 24
        )
    if kind == "browse":
        return (
            shape(w, ["page"])
            and integer(w["page"])
            and w["page"] < v["pages"]
            and w["page"] != v.get("selected_page")
        )
    groups = {p: group for group in v["groups"] for p in group}
    if kind in ("give", "split"):
        piece = w.get("piece")
        if not integer(piece) or piece not in groups:
            return False
        if kind == "split":
            return shape(w, ["piece"]) and len(groups[piece]) > 1
        return (
            shape(w, ["piece", "to"])
            and v["channel"] == "full"
            and integer(w["to"])
            and w["to"] in v["neighbours"]
        )
    if kind not in ("inspect", "snap", "join") or not shape(w, ["source", "target"]):
        return False
    x, y = w["source"], w["target"]
    if not integer(x) or not integer(y):
        return False
    held = {row[0]: row[1] for row in v["held"]}
    if x not in held:
        return False
    bench = y in held and held[y] not in groups[held[x]]
    public = any(row[0] == y for row in v["public"])
    if not ((bench and kind != "snap") or (public and kind != "join")):
        return False
    if kind == "snap" and y in v.get("reserved", ()):
        return False
    pair = sorted((x, y))
    if pair in v["failed"]:
        return False
    return all([a, b] != pair or (kind != "inspect" and score >= 800) for a, b, score in v["inspected"])


def packet_ok(v, p):
    if not isinstance(p, dict):
        return False
    kind = p.get("kind")
    if kind == "none":
        return shape(p)
    if not v["can_send"]:
        return False
    if kind in ("decline", "withdraw"):
        role = "from" if kind == "withdraw" else "to"
        return (
            v["channel"] == "full"
            and shape(p, ["request"])
            and any(q["request"] == p["request"] and q[role] == v["actor"] for q in v["requests"])
        )
    to = p.get("to")
    if not integer(to) or to not in v["neighbours"]:
        return False
    if kind == "text":
        return shape(p, ["to", "text"]) and text_ok(p["text"], 200) and bool(p["text"].strip())
    if kind == "forward":
        return (
            shape(p, ["to", "card"])
            and integer(p["card"])
            and any(c["card"] == p["card"] for c in v["cards"])
        )
    if kind != "request_piece" or v["channel"] != "full" or not shape(p, ["to"], ["piece"]):
        return False
    if "piece" in p:
        s = p["piece"]
        if (
            not integer(s)
            or s >= v["total"] + 3
            or s in v["attached"]
            or any(s in group for group in v["groups"])
        ):
            return False
    return not any(q["from"] == v["actor"] and q["to"] == to for q in v["requests"])


def validate(view, reply):
    """No invented choices. A separable invalid slot cannot veto a valid sibling."""
    if not isinstance(reply, dict) or set(reply) - {"work", "packet", "note"}:
        return {"kind": "idle"}, {"kind": "none"}, view["note"], ["envelope"]
    errors = []
    work, packet = reply.get("work"), reply.get("packet", {"kind": "none"})
    note = reply.get("note", view["note"])
    if not work_ok(view, work):
        errors.append("work")
        work = {"kind": "idle"}
    if not packet_ok(view, packet):
        errors.append("packet")
        packet = {"kind": "none"}
    if not text_ok(note, 400):
        errors.append("note")
        note = view["note"]
    return deepcopy(work), deepcopy(packet), note, errors
