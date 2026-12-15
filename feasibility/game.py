"""Reduced V3.1 game. Only the world knows which faces are mates.

The matcher receives measurements in display order and a personal failure mask.
The router sees its queue, destination labels, visited seats and neighbours.
Neither receives the fixture, partner map, seed, future draws or graph.
"""
from dataclasses import dataclass, replace

import networkx as nx
import numpy as np

N = 14
ROUNDS = 36
LOOSE = 42
ARMS = ("fine", "first", "coarse", "careful", "records", "masked", "bench", "tools", "carry", "expert", "blank", "direct")


@dataclass(frozen=True)
class Draw:
    seed: int
    step: float
    shard: np.ndarray
    mate: np.ndarray
    owner: np.ndarray
    fine: np.ndarray
    coarse: np.ndarray
    tools: np.ndarray
    required: np.ndarray
    files: np.ndarray
    priority: np.ndarray
    order: np.ndarray
    preference: np.ndarray
    route: np.ndarray
    send_slots: np.ndarray | None = None


def draw(fixture: dict, step: float = .5, min_area: float = 0) -> Draw:
    """Randomize handles and precompute all randomness, including after a hypothetical win."""
    seed = fixture["seed"]
    if fixture["n"] != LOOSE + 3 or len(set(fixture["anchors"])) != 3:
        raise ValueError("Expected 45 pieces and three unique anchors")
    def stream(key):
        return np.random.default_rng([3101, seed, key])

    labels = stream(0).permutation(LOOSE + 3)
    sides = stream(1).permutation(np.asarray(fixture["faces"]))
    shard = labels[sides[:, 0].astype(int)]
    other = labels[sides[:, 1].astype(int)]
    index = {(a, b): i for i, (a, b) in enumerate(zip(shard, other, strict=True))}
    if len(index) != len(sides) or np.any(shard == other):
        raise ValueError("Ambiguous physical face")
    mate = np.array([index[b, a] for a, b in zip(shard, other, strict=True)])
    exact = sides[np.minimum(np.arange(len(mate)), mate), 2:]
    noisy = exact * (1 + stream(2).integers(-80, 81, exact.shape) * .001)
    fine = np.log(np.maximum(1, np.rint(noisy)))
    if not 0 < step <= .5:
        raise ValueError("Invalid measurement resolution")
    coarse = np.rint(fine / step) * step
    loose = stream(3).permutation(np.setdiff1d(labels, labels[fixture["anchors"]])).reshape(3, N)
    owner = np.full(len(labels), -1)
    owner[loose] = np.arange(N)
    tools = stream(4).permutation(np.arange(N) % 2)
    required = np.full_like(owner, -1)
    required[loose] = tools
    required[loose[0]] = 1 - tools
    files = np.full_like(owner, -1)
    rng = stream(5)
    for batch in loose:
        holders = rng.permutation(N)
        while (holders == np.arange(N)).any():
            holders = rng.permutation(N)
        files[batch] = holders

    def ranks(key, shape, size):
        rng = stream(key)
        return np.array([rng.permutation(size) for _ in range(int(np.prod(shape)))]).reshape(*shape, size)

    d = Draw(seed, step, shard, mate, owner, fine, coarse, tools, required, files,
                ranks(6, (ROUNDS,), N), ranks(7, (ROUNDS,), len(shard)),
                ranks(8, (len(owner),), N), ranks(9, (ROUNDS, N), N))
    if min_area == 0:
        return d
    # Remove both sides of small interfaces *after* all draws, preserving
    # relative display order and measurements on every surviving face.
    keep = exact[:, 0] >= min_area
    new = np.full(len(keep), -1)
    new[keep] = np.arange(keep.sum())
    retained = nx.Graph()
    retained.add_nodes_from(range(len(owner)))
    retained.add_edges_from(zip(shard[keep], other[keep], strict=True))
    if not nx.is_connected(retained):
        raise ValueError("Area sensitivity disconnects a fixture")
    order = np.array([new[row[keep[row]]] for row in d.order])
    return replace(d, shard=shard[keep], mate=new[mate[keep]],
                   fine=fine[keep], coarse=coarse[keep], order=order)


def match(held: np.ndarray, public: np.ndarray, failed: np.ndarray,
          policy: str, step: float | np.ndarray = .5) -> tuple[int, int] | None:
    """Return indices into the two visible lists. Never rank hidden counterparts."""
    if not failed.size or failed.all():
        return None
    if policy == "first":
        return divmod(int((~failed).argmax()), len(public))
    delta = np.abs(held[:, None, :] - public[None, :, :])
    score = delta.sum(axis=2)
    if policy == "careful":
        # At most half a step of bin error plus the possible two-sided
        # measurement mismatch. Widen for rounding at the smaller end.
        low = np.where(held > step / 2, (np.exp(held - step / 2) - .5) / 1.08, 0)
        high = (np.exp(held + step / 2) + .5) / .92
        reading = np.exp(public)
        public_low = np.where(reading > 1, (reading - .5) / 1.08, 0)
        possible = ((low[:, None, :] <= (reading + .5) / .92) &
                    (high[:, None, :] >= public_low)).all(axis=2) & ~failed
        # Prefer a plausible match with fewer rivals. Fall back to distance.
        score += .035 * np.log1p(possible.sum(axis=0) + possible.sum(axis=1)[:, None])
        score[~possible] += 100
    elif policy != "distance":
        raise ValueError(policy)
    score[failed] = np.inf
    return divmod(int(score.argmin()), len(public))


@dataclass(frozen=True)
class Card:
    piece: int
    destination: int
    arrived: int
    visited: frozenset[int]


def forward(queue: list[Card], neighbours: set, order: np.ndarray) -> tuple[Card, int]:
    """Select one addressed record, then one next hop using strictly local information."""
    card = min(queue, key=lambda c: (c.destination not in neighbours, c.arrived, c.piece))
    if card.destination in neighbours:
        return card, card.destination
    candidates = neighbours - card.visited or neighbours
    return card, next(int(a) for a in order if a in candidates)


def itinerary(d: Draw, g: nx.Graph) -> list[list[tuple[int, int, int]]]:
    """Factor out the payload-blind router. Inert records for placed pieces stay in flight."""
    queues = [[] for _ in range(N)]
    for p, a in enumerate(d.files):
        if a >= 0:
            queues[a].append(Card(p, int(d.owner[p]), 0, frozenset([int(a)])))
    neighbours = [set(g[i]) for i in range(N)]
    rounds = []
    for r in range(ROUNDS):
        packets = []
        for a, q in enumerate(queues):
            if q and (d.send_slots is None or d.send_slots[r, a]):
                card, b = forward(q, neighbours[a], d.route[r, a])
                packets.append((a, card, b))
        rounds.append([(a, c.piece, b) for a, c, b in packets])
        for a, c, b in packets:
            queues[a].remove(c)
            if b != c.destination:
                queues[b].append(Card(c.piece, c.destination, r + 1, c.visited | {b}))
    return rounds


def play(d: Draw, g: nx.Graph, arm: str, trace: list | None = None) -> dict:
    """Full trajectory through 36 or success. Deadline scores use prefixes only."""
    if arm not in ARMS:
        raise ValueError(arm)
    owner = d.owner.copy()
    placed = owner < 0
    fine = np.full(len(owner), arm in ("fine", "first"), dtype=bool)
    if arm in ("tools", "carry", "bench"):
        fine = d.required == d.tools[owner]
    seen = np.zeros((N, len(d.shard), len(d.shard)), dtype=bool)
    routes = itinerary(d, g) if arm in ("records", "masked", "expert", "blank", "direct") else [[] for _ in range(ROUNDS)]
    curve = []
    totals = dict(claims=0, conflicts=0, gifts=0, packets=0, delivered=0, useful=0,
                  parallel=0, relay_empty=0, upgraded=0)
    events = []
    for r in range(ROUNDS):
        order = d.order[r]
        loose = ~placed[d.shard]
        vase = order[(~loose & loose[d.mate])[order]]
        pieces = d.shard[order]
        holders = np.where(placed[pieces], -1, owner[pieces])
        public = d.fine[vase]
        gifts, snaps = [], []
        for a in range(N):
            held = order[holders == a]
            if not len(held):
                continue
            if arm in ("tools", "carry"):
                bad = np.flatnonzero((owner == a) & ~placed & (d.required != d.tools[a]))
                if bad.size:
                    p = int(bad[0])
                    dest = next((int(b) for b in d.preference[p]
                                 if b in g[a] and d.tools[b] != d.tools[a]), None)
                    if dest is not None:
                        gifts.append((a, p, dest))
                        continue
            readings = np.where(fine[d.shard[held], None], d.fine[held], d.coarse[held])
            policy = "first" if arm == "first" else "distance"
            resolution = d.step
            if arm in ("careful", "expert", "blank", "direct"):
                policy = "careful"
                resolution = np.where(fine[d.shard[held], None], 0, d.step)
            choice = match(readings, public, seen[a][np.ix_(held, vase)], policy, resolution)
            if choice is not None:
                x, y = choice
                snaps.append((a, int(held[x]), int(vase[y])))

        # Arbitrate every claim without using the mate map.
        locked, admitted, conflicts = set(), [], []
        for a, x, y in sorted(snaps, key=lambda s: d.priority[r, s[0]]):
            if y in locked:
                conflicts.append(a)
            else:
                locked.add(y)
                admitted.append((a, x, y))
        winners = []
        for a, x, y in admitted:
            if d.mate[x] == y:
                winners.append(int(d.shard[x]))
            else:
                seen[a, x, y] = seen[a, y, x] = True

        packets = routes[r]
        active = {s[0] for s in snaps + gifts}
        totals["relay_empty"] += sum(a not in holders for a, _, _ in packets)
        totals["parallel"] += sum(b in active for _, _, b in gifts)
        totals["claims"] += len(snaps)
        totals["conflicts"] += len(conflicts)
        totals["gifts"] += len(gifts)
        totals["packets"] += len(packets)
        if trace is not None:
            trace.append(dict(snaps=snaps, gifts=gifts, packets=packets,
                              conflicts=conflicts, winners=winners))

        placed[winners] = True
        for _, p, b in gifts:
            owner[p] = b
            if arm == "tools":
                fine[p] = True
                totals["upgraded"] += 1
        for _, p, b in packets:
            if d.owner[p] == b:
                totals["delivered"] += 1
                if arm in ("records", "expert") or (
                    arm == "direct" and g.has_edge(int(d.files[p]), b)
                ):
                    fine[p] = True
                    # A record delivered after the last decision cannot aid that deadline.
                    totals["useful"] += int(not placed[p])
        events.append(totals.copy())
        curve.append(int(placed.sum()) - 3)
        if placed.all():
            break
    finish = len(curve) if placed.all() else None
    events.extend([events[-1]] * (ROUNDS - len(events)))
    curve.extend([curve[-1]] * (ROUNDS - len(curve)))
    return dict(seed=d.seed, arm=arm, finish=finish, curve=curve, events=events, **totals)
