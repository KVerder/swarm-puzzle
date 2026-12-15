"""Check the uniform control against the authoritative, view-only validator."""

from collections import Counter
from itertools import product

import pytest

from swarm.v3.actions import packet_ok, work_ok
from swarm.v3.keys import canonical
from swarm.v3.uniform import choose, packet_options, work_options


def view(channel="full"):
    return {
        "actor": 0,
        "total": 6,
        "channel": channel,
        "can_send": channel != "silent",
        "neighbours": [] if channel == "silent" else [2, 1],
        "pages": 3,
        "selected_page": 1,
        "unchanged_pages": [2],
        "attached": [0, 1, 2],
        "groups": [[4, 6], [7], [3]],
        "cards": [{"card": 2}, {"card": 5}],
        "requests": [{"request": "A", "from": 0, "to": 2}, {"request": "B", "from": 2, "to": 0}]
        if channel == "full"
        else [],
        "held": [[1, 4], [3, 6], [5, 7], [7, 3]],
        "public": [[0, 0], [2, 0], [4, 1], [6, 2]],
        "failed": [[0, 3], [1, 5]],
        "confirmed": [[1, 7], [2, 5]],
        "inspected": [[0, 1, 799], [3, 5, 800], [5, 6, 902]],
        "reserved": [4],
    }


def work_candidates():
    yield {"kind": "idle"}
    yield {"kind": "standby"}
    for n in range(26):
        yield {"kind": "standby", "rounds": n}
        yield {"kind": "browse", "page": n}
    for p in range(9):
        yield {"kind": "split", "piece": p}
        for actor in range(3):
            yield {"kind": "give", "piece": p, "to": actor}
    for kind, x, y in product(("inspect", "snap", "join"), range(8), range(8)):
        yield {"kind": kind, "source": x, "target": y}


def packet_candidates():
    yield {"kind": "none"}
    for actor in range(3):
        yield {"kind": "text", "text": "ping", "to": actor}
        yield {"kind": "request_piece", "to": actor}
        for p in range(9):
            yield {"kind": "request_piece", "piece": p, "to": actor}
            yield {"kind": "forward", "card": p, "to": actor}
    for kind, request in product(("decline", "withdraw"), ("A", "B")):
        yield {"kind": kind, "request": request}


@pytest.mark.parametrize("channel", ["silent", "messages", "full"])
def test_one_ticket_for_each_admitted_command(channel):
    v = view(channel)
    for candidates, admitted, options in (
        (work_candidates, work_ok, work_options),
        (packet_candidates, packet_ok, packet_options),
    ):
        expected = Counter(canonical(c) for c in candidates() if admitted(v, c))
        assert expected and set(expected.values()) == {1}
        assert Counter(map(canonical, options(v))) == expected


def test_independent_draws_ignore_display_permutations():
    a, b = view(), view()
    for values in b.values():
        if isinstance(values, list):
            values.reverse()
    for seed in range(50):
        assert choose(a, seed) == choose(b, seed)
        # Changing only the legal packet count must not change the work draw.
        assert choose(a, seed)["work"] == choose(dict(a, cards=[]), seed)["work"]
        assert choose(a, seed)["packet"] == choose(dict(a, reserved=[]), seed)["packet"]


def test_flat_joint_distribution_includes_empty_agent_and_voluntary_idle():
    # Empty agent, no page, one neighbour, messages only, no cards.
    # 26 work commands × 2 packet commands, including all the timer values.
    v = dict(view("messages"), held=[], groups=[], pages=0, selected_page=None, neighbours=[1], cards=[])
    pairs = {canonical({"work": w, "packet": p}) for w, p in product(work_options(v), packet_options(v))}
    assert len(pairs) == 52
    draws = Counter(canonical(choose(v, seed)) for seed in range(5200))
    assert set(draws) == pairs
    # Fixed corpus. Detect strong weighting by verb or correlated slots.
    assert sum((n - 100) ** 2 / 100 for n in draws.values()) < 120
