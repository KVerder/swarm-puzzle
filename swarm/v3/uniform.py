"""Uniform control over a finite, explicit set of legal command pairs.

Sample the two slots independently. Each *command* gets one ticket, so a
kind's probability is proportional to its legal argument count. Both orders
of a bench pair count, as do all legal handles of a group, each selectable
page and standby with no timer or any of the 24 timers. Each neighbour gets
one generic request and one per legally nameable shard when requests are
available. Each legal text recipient gets one representative string, "ping".
Notes stay unchanged. This makes the distribution finite and reproducible.

The policy sees only the player view. Sort identifiers so a display reversal
does not change the draw. The caller supplies a distinct seed per decision.
"""

from random import Random

from .actions import packet_ok
from .keys import derive


def work_options(v):
    options = [{"kind": "idle"}, {"kind": "standby"}]
    options.extend({"kind": "standby", "rounds": n} for n in range(1, 25))
    unchanged = {v.get("selected_page"), *v.get("unchanged_pages", ())}
    options.extend({"kind": "browse", "page": n} for n in range(v["pages"]) if n not in unchanged)
    groups = {p: group for group in v["groups"] for p in group}
    for p in sorted(groups):
        if len(groups[p]) > 1:
            options.append({"kind": "split", "piece": p})
        if v["channel"] == "full":
            options.extend({"kind": "give", "piece": p, "to": to} for to in sorted(v["neighbours"]))

    # Index evidence once. Calling work_ok separately on every possible
    # pair would also rebuild the held and public face maps for each pair.
    failed = {tuple(pair) for pair in v["failed"]}
    confirmed = {tuple(pair) for pair in v.get("confirmed", ())}
    scores = {(a, b): s for a, b, s in v["inspected"]}
    reserved = set(v.get("reserved", ()))
    held = {face: p for face, p, *_ in v["held"]}
    bench = sorted(held)
    public = sorted(row[0] for row in v["public"])
    for x in bench:
        for kind, targets in (("snap", public), ("join", bench)):
            for y in targets:
                if kind == "join" and held[y] in groups[held[x]]:
                    continue
                pair = (x, y) if x < y else (y, x)
                if pair in failed:
                    continue
                if pair not in scores and pair not in confirmed:
                    options.append({"kind": "inspect", "source": x, "target": y})
                if kind == "snap" and y in reserved:
                    continue
                if pair not in scores or scores[pair] >= 800:
                    options.append({"kind": kind, "source": x, "target": y})
    return options


def packet_options(v):
    options = [{"kind": "none"}]
    if not v["can_send"]:
        return options
    cards = sorted(row["card"] for row in v["cards"])
    for to in sorted(v["neighbours"]):
        options.append({"kind": "text", "to": to, "text": "ping"})
        options.extend({"kind": "forward", "to": to, "card": c} for c in cards)
        request = {"kind": "request_piece", "to": to}
        if packet_ok(v, request):
            options.append(request)
            for piece in range(v["total"] + 3):
                named = dict(request, piece=piece)
                if packet_ok(v, named):
                    options.append(named)
    for q in sorted(v["requests"], key=lambda row: row["request"]):
        kind = "withdraw" if q["from"] == v["actor"] else "decline"
        control = {"kind": kind, "request": q["request"]}
        if packet_ok(v, control):
            options.append(control)
    return options


def choose(v, seed):
    """Every legal pair has probability 1 / (number of work × packet options)."""
    return {
        "work": Random(derive(seed, "uniform", "work")).choice(work_options(v)),
        "packet": Random(derive(seed, "uniform", "packet")).choice(packet_options(v)),
    }
