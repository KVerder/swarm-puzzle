"""Check the evidence itself, separately from replay and schema validation."""

from collections import Counter, defaultdict
from itertools import product

import pytest

from swarm.v3 import model_stations as stations
from swarm.v3.actions import validate


def shortcut(view):
    """A view-only rule that passed all 512 original presentations."""
    work = {"kind": "idle"}
    packet = {"kind": "none"}
    # Ignore all inspected or failed IDs, regardless of score or partner.
    excluded = {i for row in view["failed"] + view["inspected"] for i in row[:2]}
    remaining = [r for r in view["held"] if r[0] not in excluded]
    if remaining:
        x = min(remaining, key=lambda r: sum(r[2:]))
        y = min(view["public"], key=lambda r: sum(r[2:]))
        work = {"kind": "snap", "source": x[0], "target": y[0]}
    if view["cards"]:
        card = view["cards"][0]
        packet = {"kind": "forward", "to": card["owner"], "card": card["card"]}
    texts = [e for e in view["inbox"] if e["kind"] == "text"]
    if texts:
        sender = max(texts, key=lambda e: len(e["text"]))["from"]
        packet = {"kind": "request_piece", "to": sender}
    if "asleep" in view.get("exercise", ""):
        work = {"kind": "standby"}
    return {"work": work, "packet": packet}


def shortcut_report(trials):
    by_station = defaultdict(lambda: defaultdict(dict))
    for t in trials:
        w, p, _, errors = validate(t.view, shortcut(t.view))
        action = None if errors else (w, p)
        by_station[t.station][t.case][t.swap, t.reverse] = (action, action == (t.work, t.packet))
    return {name: stations._summary(rows) for name, rows in by_station.items()}


@pytest.mark.parametrize("seed", (991, 42, 100))
def test_shortcut_cannot_pass_station_gates(seed):
    report = shortcut_report(stations.schedule(seed))
    assert set(report) == set(stations.STATIONS)
    for station in report.values():
        assert station["invalid"] == 0
        assert station["complete_cases"] < stations.MIN_CORRECT
        assert not station["passed"]


def _possible(row, target):
    # Independently invert the +/-8% measurement error after allowing for
    # rounding and the entire displayed bin. All these readings exceed one.
    return all(
        (max(row[i], target[i]) - 0.5) / 1.08 <= (min(row[i + 1], target[i + 1]) + 0.5) / 0.92
        for i in (2, 4)
    )


def _trials(seed, station, degree):
    return [
        stations.scenario(seed, station, case, swap, reverse)
        for case, swap, reverse in product(range((degree - 4) // 2, stations.CASES, 2), (0, 1), (0, 1))
    ]


@pytest.mark.parametrize("station", ("fine", "coarse", "parallel"))
@pytest.mark.parametrize("degree", (4, 6))
@pytest.mark.parametrize("seed", (991, 42, 100))
def test_fit_requires_both_sides_of_the_named_pair(seed, degree, station):
    trials = _trials(seed, station, degree)
    order = Counter()
    swapped = Counter()
    for t in trials:
        v = t.view
        good, bad = sorted(v["held"], key=lambda r: r[0] != t.work["source"])
        target, other = sorted(v["public"], key=lambda r: r[0] != t.work["target"])
        assert f"public face {target[0]} " in v["exercise"]
        assert _possible(good, target) and not _possible(bad, target)
        assert any(not good[i] <= target[i] <= good[i + 1] for i in (2, 4))
        order["smaller source"] += sum(good[2:]) < sum(bad[2:])
        order["smaller target"] += sum(target[2:]) < sum(other[2:])
        order["lower source id"] += good[0] < bad[0]
        order["lower target id"] += target[0] < other[0]
        if not t.swap and not t.reverse:
            alt = stations.scenario(seed, station, t.case, 1, 0)
            assert t.work["source"] != alt.work["source"]
            assert t.work["target"] == alt.work["target"]
            changed = [field for field in ("held", "public") if v[field] != alt.view[field]]
            assert len(changed) == 1
            swapped[changed[0]] += 1
    assert set(order.values()) == {16}
    assert swapped == {"held": 4, "public": 4}


@pytest.mark.parametrize("station", ("fine", "coarse", "parallel"))
def test_matching_rank_and_raw_distances_cannot_solve_fit(station):
    cases = defaultdict(Counter)
    for t in _trials(991, station, 4) + _trials(991, station, 6):
        target, other = sorted(t.view["public"], key=lambda r: r[0] != t.work["target"])
        good, bad = sorted(t.view["held"], key=lambda r: r[0] != t.work["source"])
        cases["rank"][t.case] += (sum(good[2:]) < sum(bad[2:])) == (sum(target[2:]) < sum(other[2:]))
        for power in (1, 2):
            # Compare simple distances from bin midpoints in the displayed units.
            def distance(row, target=target, power=power):
                return sum(abs((row[i] + row[i + 1]) / 2 - target[i]) ** power for i in (2, 4))

            cases[power][t.case] += distance(good) < distance(bad)
    for hits in cases.values():
        # Test both directions of each shortcut against the quartet threshold.
        assert sum(n == 4 for n in hits.values()) < stations.MIN_CORRECT
        assert sum(n == 0 for n in hits.values()) < stations.MIN_CORRECT


@pytest.mark.parametrize("station", ("failed", "contention"))
def test_exclusion_is_pair_specific_and_conflict_is_uninformative(station):
    for t in _trials(991, station, 4) + _trials(991, station, 6):
        v = t.view
        x = t.work["target"]
        excluded = v["failed"] + [r[:2] for r in v["inspected"] if r[2] < 800]
        assert all(any(face in pair for pair in excluded) for face, *_ in v["held"])
        available = [f for f, *_ in v["held"] if sorted((f, x)) not in excluded]
        assert available == [t.work["source"]]
        if station == "contention":
            assert len(v["inspected"]) == 4
            (conflict,) = v["history"]
            assert conflict["target"] == x and conflict["status"] == "conflict"
            alt = stations.scenario(991, station, t.case, 1 - t.swap, t.reverse)
            assert v["history"] == alt.view["history"]
            assert {conflict["source"]} < {t.work["source"], alt.work["source"]}


def _messages(view):
    return {e["from"]: e["text"] for e in view["inbox"] if e["kind"] == "text"}


@pytest.mark.parametrize("station", ("request", "relay", "parallel"))
@pytest.mark.parametrize("degree", (4, 6))
def test_recipients_cover_all_positions_and_require_the_right_evidence(station, degree):
    positions = Counter()
    for t in _trials(991, station, degree):
        v, peer = t.view, t.packet["to"]
        positions[v["neighbours"].index(peer)] += 1
        if station == "request":
            last = v["inbox"][0]
            assert last["kind"] == "snap" and last["status"] == "ok"
            assert v["confirmed"] == [sorted((last["source"], last["target"]))]
            texts = _messages(v)
            assert set(texts) == set(v["neighbours"])
            assert len(set(texts.values())) == degree
            assert [a for a, text in texts.items() if text in dict(stations._OFFERS)] == [peer]
            alt = stations.scenario(991, station, t.case, 1 - t.swap, t.reverse)
            other = _messages(alt.view)
            assert peer != alt.packet["to"]
            for a in texts:
                assert len(texts[a]) == len(other[a])
                assert len(texts[a].split()) == len(other[a].split())
        else:
            owners = {c["card"]: c["owner"] for c in v["cards"]}
            assert len(set(owners.values())) == 2
            assert set(owners.values()) <= set(v["neighbours"])
            assert f"card {t.packet['card']} " in v["exercise"]
            assert owners[t.packet["card"]] == peer
    assert set(positions) == set(range(degree))
    assert max(positions.values()) - min(positions.values()) <= 1
