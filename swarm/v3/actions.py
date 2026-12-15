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


def _work_reason(v, w):
    """Return a bounded local explanation on rejection, or None on success."""
    if not isinstance(w, dict):
        return "invalid work command"
    kind = w.get("kind")
    if kind == "idle":
        return None if shape(w) else "idle takes no arguments"
    if kind == "standby":
        delay = w.get("rounds", 1)
        if not shape(w, (), ["rounds"]) or not integer(delay) or not 1 <= delay <= 24:
            return "standby takes only optional rounds from 1 to 24"
        return None
    if kind == "browse":
        page = w.get("page")
        if not shape(w, ["page"]) or not integer(page) or page >= v["pages"]:
            return "page unavailable"
        if page == v.get("selected_page"):
            return "page already selected"
        if page in v.get("unchanged_pages", ()):
            return "page matches selected history"
        return None
    groups = {p: group for group in v["groups"] for p in group}
    if kind in ("give", "split"):
        piece = w.get("piece")
        if not integer(piece) or piece not in groups:
            return "piece not held"
        if kind == "split":
            if not shape(w, ["piece"]) or len(groups[piece]) <= 1:
                return "split requires one member of a multi-piece group"
            return None
        if not (
            shape(w, ["piece", "to"])
            and v["channel"] == "full"
            and integer(w["to"])
            and w["to"] in v["neighbours"]
        ):
            return "give requires a neighbour in full mode"
        return None
    if kind not in ("inspect", "snap", "join") or not shape(w, ["source", "target"]):
        return "invalid work command"
    x, y = w["source"], w["target"]
    if not integer(x) or not integer(y):
        return "source and target must be face numbers"
    held = {row[0]: row[1] for row in v["held"]}
    if x not in held:
        return "source must be an open held face"
    bench = y in held and held[y] not in groups[held[x]]
    public = any(row[0] == y for row in v["public"])
    if not ((bench and kind != "snap") or (public and kind != "join")):
        return {
            "snap": "snap requires an open public target",
            "join": "join requires a face on another held group",
            "inspect": "inspect requires a public face or another held group",
        }[kind]
    if kind == "snap" and y in v.get("reserved", ()):
        return f"public face {y} is reserved"
    # Only repeat IDs already established to be on the player's own screen.
    pair = sorted((x, y))
    label = f"pair {pair[0]},{pair[1]}"
    if pair in v["failed"]:
        return f"{label} failed an exact test"
    if kind == "inspect" and pair in v.get("confirmed", ()):
        return f"{label} already confirmed"
    for a, b, score in v["inspected"]:
        if [a, b] == pair:
            if kind == "inspect":
                return f"{label} already inspected"
            if score < 800:
                return f"{label} scored below 800"
    return None


def work_ok(v, w):
    return _work_reason(v, w) is None


def _packet_reason(v, p):
    if not isinstance(p, dict):
        return "invalid packet command"
    kind = p.get("kind")
    if kind == "none":
        return None if shape(p) else "none takes no arguments"
    if not v["can_send"]:
        return "sending unavailable"
    if kind in ("decline", "withdraw"):
        role = "from" if kind == "withdraw" else "to"
        if not (
            v["channel"] == "full"
            and shape(p, ["request"])
            and any(q["request"] == p["request"] and q[role] == v["actor"] for q in v["requests"])
        ):
            return "request unavailable"
        return None
    if kind not in ("text", "forward", "request_piece"):
        return "invalid packet command"
    to = p.get("to")
    if not integer(to) or to not in v["neighbours"]:
        return "destination must be a neighbour"
    if kind == "text":
        if not (shape(p, ["to", "text"]) and text_ok(p["text"], 200) and p["text"].strip()):
            return "text must be nonblank, at most 200 characters, with no controls"
        return None
    if kind == "forward":
        if not (
            shape(p, ["to", "card"])
            and integer(p["card"])
            and any(c["card"] == p["card"] for c in v["cards"])
        ):
            return "forward requires a held card"
        return None
    if v["channel"] != "full" or not shape(p, ["to"], ["piece"]):
        return "invalid packet command"
    if "piece" in p:
        s = p["piece"]
        if (
            not integer(s)
            or s >= v["total"] + 3
            or s in v["attached"]
            or any(s in group for group in v["groups"])
        ):
            return "requested piece must be loose and not already held"
    if any(q["from"] == v["actor"] and q["to"] == to for q in v["requests"]):
        return f"request to {to} already open"
    return None


def packet_ok(v, p):
    return _packet_reason(v, p) is None


def resolve(view, reply):
    """No invented choices. A separable invalid slot cannot veto a valid sibling."""
    if not isinstance(reply, dict) or set(reply) - {"work", "packet", "note"}:
        reasons = {"envelope": "expected one reply object with work, optional packet and note"}
        return {"kind": "idle"}, {"kind": "none"}, view["note"], reasons
    reasons = {}
    work, packet = reply.get("work"), reply.get("packet", {"kind": "none"})
    note = reply.get("note", view["note"])
    if reason := _work_reason(view, work):
        reasons["work"] = reason
        work = {"kind": "idle"}
    if reason := _packet_reason(view, packet):
        reasons["packet"] = reason
        packet = {"kind": "none"}
    if not text_ok(note, 400):
        reasons["note"] = "note must be at most 400 characters, with no controls"
        note = view["note"]
    return deepcopy(work), deepcopy(packet), note, reasons


def validate(view, reply):
    """Return effective slots and the ordered list of invalid slots for grading."""
    work, packet, note, reasons = resolve(view, reply)
    return work, packet, note, list(reasons)
