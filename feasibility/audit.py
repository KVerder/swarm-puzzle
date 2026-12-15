"""Independent scalar replay of the V3.1 diagnostic policies and resolver.

The shared starting draw and graph are inputs. No action selector, scorer or
state transition from the simulation is imported here. A replay can detect
bad observations through their effects on decisions. It cannot certify the
source mesh or detect hidden data that the policy never uses.
"""

from collections import Counter, defaultdict
from math import exp, isclose, log1p
from numbers import Integral


SEATS = range(14)
PIECES = range(45)
ROUNDS = 36
RELAY = {"records", "masked", "expert", "blank", "direct"}
CAREFUL = {"careful", "expert", "blank", "direct"}
ARMS = {"first", "fine", "coarse", "careful", "bench", "tools", "carry"} | RELAY


def _require(test, problem):
    if not test:
        raise ValueError(problem)


def _check_design(d, g):
    _require(0 < d.step <= 0.5, "invalid measurement bin size")
    _require(set(g) == set(SEATS), "invalid seats")
    _require(len(d.owner) == len(d.files) == len(d.required) == len(PIECES), "missing pieces")
    _require(Counter(d.tools) == {0: 7, 1: 7}, "unbalanced tools")
    counts = {-1: 3, **{a: 3 for a in SEATS}}
    _require(Counter(d.owner) == counts and Counter(d.files) == counts, "unbalanced deal")
    incompatible = Counter()
    for p, player in enumerate(d.owner):
        if player == -1:
            _require(d.files[p] == d.required[p] == -1, "anchor assigned to player")
        else:
            _require(d.files[p] in SEATS and d.files[p] != player, "record at owner")
            _require(d.required[p] in (0, 1), "invalid tool")
            if d.tools[player] != d.required[p]:
                incompatible[player] += 1
    _require(incompatible == Counter(SEATS), "incompatible pieces out of balance")

    # The raw true dimensions are absent from a draw. Each pair of integer
    # readings must admit at least one common value under rounding and ±8%.
    _require(len(d.shard) == len(d.mate) == len(d.fine) == len(d.coarse), "missing sides")
    bounds = []
    contacts = set()
    for i, p in enumerate(d.shard):
        other = d.mate[i]
        _require(0 <= other < len(d.shard) and d.mate[other] == i, "invalid mate")
        q = d.shard[other]
        _require(p in PIECES and q in PIECES and p != q and (p, q) not in contacts, "bad contact")
        contacts.add((p, q))
        intervals = []
        _require(len(d.fine[i]) == len(d.coarse[i]) == 2, "missing dimension")
        for value, coarse in zip(d.fine[i], d.coarse[i], strict=True):
            n = round(exp(value))
            _require(n > 0 and isclose(exp(value), n, rel_tol=1e-12), "noninteger reading")
            _require(round(value / d.step) * d.step == coarse, "wrong coarse quantization")
            intervals.append((0 if n == 1 else (n - 0.5) / 1.08, (n + 0.5) / 0.92))
        bounds.append(intervals)
        if other < i:
            for (lo, hi), (lo2, hi2) in zip(intervals, bounds[other], strict=True):
                _require(max(lo, lo2) <= min(hi, hi2) + 1e-10, "inconsistent mate readings")


def _expect_moves(frame, category, expected):
    observed = frame[category]
    for move in observed:
        integral = all(isinstance(v, Integral) and not isinstance(v, bool) for v in move)
        _require(len(move) == 3 and integral, f"malformed {category}")
    _require(sorted(map(tuple, observed)) == sorted(expected), f"wrong {category}")


def _forward(network, owner, route, queue, visited):
    """Compute all sends from the start-of-round locations."""
    moves = []
    for a in SEATS:
        choices = [
            (owner[p] not in network[a], arrived, p)
            for p, (holder, arrived) in queue.items() if holder == a
        ]
        if not choices:
            continue
        indirect, _, p = min(choices)
        if indirect:
            options = [b for b in route[a] if b in network[a]]
            target = next((b for b in options if b not in visited[p]), options[0])
        else:
            target = owner[p]
        moves.append((a, p, target))
    return moves


def _plausible(held, targets, failed, values, public, widths):
    def intervals(dims, width):
        for value in dims:
            radius = width / 2
            lo = (exp(value - radius) - 0.5) / 1.08 if value > radius else 0
            yield lo, (exp(value + radius) + 0.5) / 0.92
    shown = {y: tuple(intervals(public[y], 0)) for y in targets}
    possible, count = set(), Counter()
    for x in held:
        (alo, ahi), (plo, phi) = intervals(values[x], widths[x])
        for y, ((a, b), (p, q)) in shown.items():
            if b >= alo and a <= ahi and q >= plo and p <= phi and (x, y) not in failed:
                possible.add((x, y))
                count[x] += 1
                count[y] += 1
    return possible, count


def _pick(arm, held, targets, failed, values, public, widths):
    if not held or not targets:
        return None
    if arm in CAREFUL:
        possible, count = _plausible(held, targets, failed, values, public, widths)
    best, choice = float("inf"), None
    for x in held:
        area, perimeter = values[x]
        for y in targets:
            if (x, y) in failed:
                continue
            if arm == "first":
                return x, y
            a, b = public[y]
            score = abs(area - a) + abs(perimeter - b)
            if arm in CAREFUL:
                score += 0.035 * log1p(count[x] + count[y])
                if (x, y) not in possible:
                    score += 100
            if score < best:
                choice, best = (x, y), score
    return choice


def same_schedule(intact_trace, masked_trace):
    """Compare traffic through the last round when both games are active."""
    _require(bool(intact_trace) and bool(masked_trace), "empty schedule")
    for full, blank in zip(intact_trace, masked_trace):
        _expect_moves(blank, "packets", list(map(tuple, full["packets"])))


def audit(d, g, arm, trace, result):
    """Raise ValueError on a policy, score, round-barrier or accounting discrepancy."""
    _require(arm in ARMS, "unknown arm")
    _check_design(d, g)
    _require(0 < len(trace) <= ROUNDS, "wrong trace length")
    owner = d.owner.tolist()
    shard, mate = d.shard.tolist(), d.mate.tolist()
    fine, coarse = d.fine.tolist(), d.coarse.tolist()
    placed = {p for p in PIECES if owner[p] == -1}
    hands = [{p for p in PIECES if owner[p] == a} for a in SEATS]
    failed = [set() for _ in SEATS]
    queue = {p: (int(d.files[p]), 0) for p in PIECES if p not in placed}
    visited = {p: {a} for p, (a, _) in queue.items()}
    readable = set()
    if arm in ("fine", "first"):
        readable.update(PIECES)
    elif arm in ("tools", "bench", "carry"):
        readable.update(p for p in queue if d.required[p] == d.tools[owner[p]])

    curve = []
    totals = Counter(claims=0, conflicts=0, gifts=0, packets=0, delivered=0, useful=0,
                     parallel=0, relay_empty=0, upgraded=0)
    events = []
    for r, frame in enumerate(trace):
        _require(len(placed) < len(PIECES), "continued after completion")
        order = d.order[r].tolist()
        _require(set(order) == set(range(len(shard))) and len(order) == len(shard), "bad display")
        _require(sorted(d.priority[r]) == list(SEATS), "bad priority")
        held = [[] for _ in SEATS]
        targets = []
        values, widths = {}, {}
        location = {p: a for a in SEATS for p in hands[a]}
        for x in order:
            p = shard[x]
            if p not in placed:
                held[location[p]].append(x)
                values[x] = fine[x] if p in readable else coarse[x]
                widths[x] = 0 if p in readable else d.step
            elif shard[mate[x]] not in placed:
                targets.append(x)

        packets = []
        if arm in RELAY:
            packets = _forward(g, owner, d.route[r].tolist(), queue, visited)
            if d.send_slots is not None:
                packets = [move for move in packets if d.send_slots[r, move[0]]]
        _expect_moves(frame, "packets", packets)
        totals["packets"] += len(packets)
        gifts, snaps = [], []
        for a in SEATS:
            if arm in ("tools", "carry"):
                wrong = [p for p in hands[a] if d.required[p] != d.tools[a]]
                if wrong:
                    p = min(wrong)
                    candidates = [b for b in d.preference[p]
                                  if b in g[a] and d.tools[b] == d.required[p]]
                    if candidates:
                        gifts.append((a, p, candidates[0]))
                        continue
            choice = _pick(arm, held[a], targets, failed[a], values, fine, widths)
            if choice is not None:
                snaps.append((a, *choice))
        _expect_moves(frame, "snaps", snaps)
        _expect_moves(frame, "gifts", gifts)
        active = {a for a, _, _ in gifts + snaps}
        totals["parallel"] += sum(b in active for _, _, b in gifts)
        totals["relay_empty"] += sum(not hands[a] for a, _, _ in packets)
        totals["claims"] += len(snaps)
        totals["gifts"] += len(gifts)

        # Claim by public face, award priority independent of match, then test.
        claims = defaultdict(list)
        for a, x, y in snaps:
            claims[y].append((d.priority[r, a], a, x))
        losers, winners = [], []
        for y, choices in claims.items():
            _, actor, x = min(choices)
            losers.extend(a for _, a, _ in choices if a != actor)
            if shard[x] == shard[mate[y]] and shard[mate[x]] == shard[y]:
                winners.append(shard[x])
                hands[actor].remove(shard[x])
            else:
                failed[actor].add((x, y))
        _require(sorted(frame["conflicts"]) == sorted(losers), "wrong conflict losers")
        _require(sorted(frame["winners"]) == sorted(winners), "wrong winners")
        totals["conflicts"] += len(losers)
        placed.update(winners)
        curve.append(len(placed) - 3)

        # Only after the barrier can gifts or delivered records change readings.
        for a, p, b in gifts:
            hands[a].remove(p)
            hands[b].add(p)
            if arm == "tools":
                totals["upgraded"] += 1
                readable.add(p)
        for a, p, b in packets:
            if b == owner[p]:
                del queue[p]
                totals["delivered"] += 1
                if arm in ("records", "expert") or (arm == "direct" and d.files[p] in g[b]):
                    totals["useful"] += int(p not in placed)
                    readable.add(p)
            else:
                queue[p] = (b, r + 1)
                visited[p].add(b)
        events.append(dict(totals))
        _require(Counter(p for group in [placed, *hands] for p in group) == Counter(PIECES),
                 "lost or duplicated piece")

    finish = len(trace) if curve[-1] == 42 else None
    _require(finish or len(trace) == ROUNDS, "early stop while unsolved")
    curve += [curve[-1]] * (ROUNDS - len(curve))
    events += [events[-1]] * (ROUNDS - len(events))
    expected = dict(seed=d.seed, arm=arm, curve=curve, finish=finish, events=events, **totals)
    for key, value in expected.items():
        _require(key in result and result[key] == value, f"wrong {key} summary")
