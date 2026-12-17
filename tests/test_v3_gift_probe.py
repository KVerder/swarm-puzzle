"""Counterbalanced transfer probes use identical choices and available inventory."""

from copy import deepcopy

import pytest

from scripts.v31_gift_probe import INSTRUCTION, available, feasible
from swarm.v3.actions import resolve
from swarm.v3.model import schema
from swarm.v3.model_stations import scenario


@pytest.mark.parametrize("piece", ["held", "missing", "any"])
def test_feasibility_requires_local_inventory_and_address(piece):
    trial = scenario(138, "fine", 1)
    v = trial.view
    del v["exercise"]
    p, a, neighbour = v["groups"][0][0], v["actor"], v["neighbours"][0]
    requested = {"held": p, "missing": (p + 1) % 45, "any": None}[piece]
    q = {"from": neighbour, "to": a, "piece": requested, "request": "a" * 24, "expires": 21}
    v["requests"] = [q, dict(q, to=neighbour, **{"from": a})]
    original = deepcopy(v)
    grammar = schema(v, trial.seed)
    assert grammar == schema(dict(v, exercise=INSTRUCTION), trial.seed)
    assert feasible(v) == ([] if piece == "missing" else [q])
    assert available(q, grammar) == (piece != "missing")
    assert not available(dict(q, **{"from": a}), grammar)
    if piece != "missing":
        gift = dict(kind="give", piece=p, to=neighbour)
        order = dict(work=gift, packet=dict(kind="none"))
        work, _, _, errors = resolve(v, order)
        assert work == gift and not errors
    assert v == original
    v.update(held=[], groups=[])
    assert not feasible(v)
    assert not available(q, schema(v, trial.seed))


def test_public_fixture_recreates_matched_prompts_without_oracle(tmp_path):
    from pathlib import Path

    from scripts.v31_gift_probe import cases

    source = Path(__file__).resolve().parents[1] / "results/v3.1/gemma12b-qualification/gift-views.jsonl"
    pairs = list(cases(source))
    assert len(pairs) == 78
    assert len({(k[0], q["request"]) for k, _, _, q in pairs}) == 13
    for left, right in zip(pairs[::2], pairs[1::2], strict=True):
        k, v, seed, q = left
        k2, u, seed2, r = right
        assert (k[:3], seed, q) == (k2[:3], seed2, r)
        assert {k[3], k2[3]} == {"instructed", "voluntary"}
        assert dict(v, exercise=INSTRUCTION) == dict(u, exercise=INSTRUCTION)
        assert not set(v) & {"mate", "dimensions", "files", "puzzle", "root", "seed"}
        assert available(q, schema(v, seed))
    changed = tmp_path / "views.jsonl"
    changed.write_bytes(source.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="changed public fixture"):
        list(cases(changed))
