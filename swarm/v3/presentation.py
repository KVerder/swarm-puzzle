"""Player-side scales drawn solely from the current face table and personal evidence.

A tick is a set of measurements that could coincide, never a prediction of fit.
The raw rows, including unshared and excluded readings, always remain in the view.
"""

import hashlib
import math
from collections import defaultdict


def limits(lo, hi):
    """Conservative interval for the true dimension, in units of 1/198.72.

    (lo - .5)/1.08 and (hi + .5)/.92 on a common integer scale. One is
    also the clamped reading for any positive dimension rounding to zero.
    """
    return (0 if lo == 1 else 92 * (2 * lo - 1), 108 * (2 * hi + 1))


def _ticks(rows, axis):
    # An intersection of intervals always contains its least upper endpoint.
    # Collapse a tick if it adds no new memberships. Use integer bitsets so a
    # collection of coincident faces need only be represented once.
    intervals = [limits(row[axis], row[axis + 1]) for row in rows]
    previous = 0
    for end in sorted({hi for _, hi in intervals}):
        cover = sum(1 << i for i, (lo, hi) in enumerate(intervals) if lo <= end <= hi)
        if cover & ~previous:
            yield cover
        previous = cover


def _overlap(rows):
    """Two-dimensional ticks. Discard duplicate and strictly contained cells."""
    areas, perimeters = _ticks(rows, 2), list(_ticks(rows, 4))
    cells = {}
    for i, area in enumerate(areas):
        for j, perimeter in enumerate(perimeters):
            cell = area & perimeter
            if cell:
                cells.setdefault(cell, (i, j))
    # Test only supersets that contain the same first bit.
    supersets = defaultdict(list)
    for cell in sorted(cells, key=int.bit_count, reverse=True):
        if any(other & cell == cell for other in supersets[cell & -cell]):
            continue
        mask = cell
        while mask:
            supersets[mask & -mask].append(cell)
            mask &= mask - 1
        yield cells[cell], cell


def _centres(rows):
    # A fixed log scale, one tick per ~8% change. A bin boundary never rules
    # out a pair. Equal ticks differ by at most exp(.08), below 1.08/.92.
    cells = defaultdict(int)
    for i, (_, _, a, b, c, d) in enumerate(rows):
        key = (round(math.log(a * b) / 0.16), round(math.log(c * d) / 0.16))
        cells[key] |= 1 << i
    return cells.items()


def _excluded_pairs(view):
    yield from view["failed"]
    for a, b, score in view["inspected"]:
        if score < 800:
            yield a, b


def _blocked(view):
    excluded = defaultdict(set)
    for a, b in _excluded_pairs(view):
        excluded[a].add(b)
        excluded[b].add(a)
    return excluded


def chart(view, *, centres=False):
    """Group public and held measurements. No hidden values, scores or sorting by quality.

    An excluded held face must disappear only for the affected public face.
    No changes to the legal actions, observation, grammar or game state.
    """
    rows = view["public"] + view["held"]
    n = len(view["public"])
    excluded = _blocked(view)

    def order(item):
        address = (view["actor"], view["step"], centres, item[0])
        return hashlib.sha256(repr(address).encode("ascii")).digest()

    groups = _centres(rows) if centres else _overlap(rows)
    # Keep each scale aligned with the independently shuffled public table.
    # Stable secondary random order for cells with the same first target.
    groups = sorted(groups, key=order)
    for _, mask in sorted(groups, key=lambda item: item[1] & -item[1]):
        public = [r[0] for i, r in enumerate(rows[:n]) if mask & (1 << i)]
        held = [r[0] for i, r in enumerate(rows[n:], n) if mask & (1 << i)]
        parts = defaultdict(list)
        for target in public:
            parts[tuple(h for h in held if h not in excluded[target])].append(target)
        for sources, targets in parts.items():
            if sources:
                yield targets, list(sources)


def _ids(values):
    # Compact long ascending runs without reordering or conflating missing IDs.
    out = []
    start = 0
    for i, value in enumerate(values):
        if i + 1 < len(values) and values[i + 1] == value + 1:
            continue
        if i - start >= 3:
            out.append(f"{values[start]}..{value}")
        else:
            out.extend(map(str, values[start : i + 1]))
        start = i + 1
    return ",".join(out)


def _evidence(view):
    """Restate only the player's own current holdings and pair-specific exclusions."""
    pieces = [str(p) for group in view["groups"] for p in group]
    stock = ", ".join(pieces) if pieces else "empty, no pieces"
    yield (
        f"Your physical inventory now: {stock}. These are piece IDs. Face IDs and "
        "cards are separate. Check claims against this inventory."
    )
    if view["can_send"] and view["channel"] == "full":
        yield (
            "Other inventories are private. A card names the original addressee. "
            "A request without a piece ID means any shard."
        )
    if not (view["failed"] or view["inspected"]):
        return
    yield (
        "A conflict leaves the pair untested. Scores and failures refer to an exact "
        "pair only. Keep target and source on the same row."
    )
    # Only count exposed mixed pairs. A held-held datum might become relevant
    # later, after a placement. Keep all original measurements in the raw view.
    held = {row[0] for row in view["held"]}
    blocked = defaultdict(dict)
    for a, b in _excluded_pairs(view):
        if a in held:
            a, b = b, a
        if b in held:
            blocked[a][b] = None
    for target, *_ in view["public"]:
        if target in blocked:
            sources = ",".join(map(str, blocked[target]))
            yield f"PUBLIC target {target} rules out HELD source(s) {sources}."


def display(view):
    return "\n".join([*_evidence(view), _scales(view)])


def _scales(view):
    """Redraw only current measurements and card metadata. Never import the referee."""
    lines = []
    if view["can_send"] and view["channel"] != "silent":
        lines.append("Packet slot. Your neighbours: " + ",".join(map(str, view["neighbours"])) + ".")
        indirect = False
        for card in view["cards"]:
            status = "open" if card["opened"] else "sealed"
            if card["owner"] == view["actor"]:
                address = "you"
            elif card["owner"] in view["neighbours"]:
                address = "neighbour"
            else:
                address = "via relay"
                indirect = True
            lines.append(
                f"Card {card['card']} {status} | owner {card['owner']} ({address})"
                f" | visited {_ids(card['visited'])}"
            )
        lines.append(
            ("A non-neighbour can receive a card via a neighbour who passes it on. " if indirect else "")
            + "Packets and work happen in parallel. What packet, if any, will help the team?"
        )
    if view["held"] and view["public"]:
        lines.append(
            "Snap scale. PUBLIC target | HELD source. Only shared measurements are shown. "
            "Both dimensions overlap after rounding and noise. Failed pairs and scores below "
            "800 are excluded. IDs a..b include both endpoints. Row order is arbitrary."
        )
        lines.append(
            "Isolated means each of the two faces has only the other within range here. "
            "Crowded means at least one face has other possibilities. Close centres share "
            "a smaller size bin. None of these proves fit. Other benches are private."
        )
        cells = list(chart(view))
        adjacent = defaultdict(set)
        for ts, hs in cells:
            for t in ts:
                adjacent[t].update(hs)
            for h in hs:
                adjacent[h].update(ts)
        for ts, hs in cells:
            # Every member on one side shares every member on the other.
            # Either side containing two IDs makes the entire row ambiguous.
            unique = len(adjacent[ts[0]]) == len(adjacent[hs[0]]) == 1
            kind = "Isolated" if unique else "Crowded"
            lines.append(f"{kind} | PUBLIC target: {_ids(ts)} | HELD source: {_ids(hs)}")
        for ts, hs in chart(view, centres=True):
            lines.append(f"Close centres | PUBLIC target: {_ids(ts)} | HELD source: {_ids(hs)}")
        if not cells:
            lines.append("No shared measurements.")
        if view["reserved"]:
            lines.append("Inspect only, reserved: " + _ids(view["reserved"]))
    if view["failed"] or view["inspected"]:
        lines.append("Do not repeat an excluded pair in either direction.")
    return "\n".join(lines)
