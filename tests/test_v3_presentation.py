"""Matched menu positions and admission failures that a digest alone cannot catch."""

import json
from copy import deepcopy

import pytest

from swarm.v3 import model, register
from swarm.v3.keys import digest
from swarm.v3.model_stations import scenario
from swarm.v3.study import gate


def _kinds(schema, slot):
    return [v["properties"]["kind"]["const"] for v in schema["properties"][slot]["anyOf"]]


def test_treatment_cannot_reorder_operations_at_the_same_decision():
    a = scenario(422, "parallel", 0).view
    b = deepcopy(a)
    others = [p for p in range(14) if p != b["actor"] and p not in a["neighbours"]]
    b["neighbours"] = a["neighbours"][:2] + others[:4]
    for seed in range(32):
        original, reassigned = (model.schema(v, seed) for v in (a, b))
        for slot in ("work", "packet"):
            assert _kinds(original, slot) == _kinds(reassigned, slot)
        # Replacing one command by an unavailable one may change the length,
        # but never the relative order of the remaining common commands.
        changed = model.schema(dict(b, cards=[]), seed)
        assert _kinds(changed, "packet") == [k for k in _kinds(original, "packet") if k != "forward"]
    # Not a fixed order across opportunities.
    assert len({tuple(_kinds(model.schema(a, seed), "work")) for seed in range(32)}) > 16


def test_late_delivery_cannot_qualify_a_model():
    games = [
        {
            "cell": "modular4",
            "decisions": 14,
            "invalid": 0,
            "forwarders": 3,
            "solved": i % 2 == 0,
            "timely": 5,
            "actionable": 0,
        }
        for i in range(32)
    ]
    assert not gate("engineering", games, True)["passed"]
    for game in games[:16]:
        game["actionable"] = 1
    assert gate("engineering", games, True)["passed"]


@pytest.mark.parametrize("corruption", ["promotion", "profile", "attempts", "duplicate", "order"])
def test_rehashing_a_broken_register_never_admits_it(tmp_path, corruption):
    root = "trial"
    blocks = []
    for i in range(2):
        key = f"{i:06d}"
        blocks.append(
            dict(
                block=key,
                grid=f"fake{i}",
                rejections=[],
                accepted=register.derive(root, "fracture", "demo", key, 0),
                **register.assignments(root, "demo", key, 45),
            )
        )
    m = {
        "version": "3.1",
        "phase": "demo",
        "controller": "relay",
        "model": None,
        "workers": 1,
        "size": 45,
        "count": 2,
        "draw_phase": "demo",
        "root": root,
        "environment": register.environment(),
        "profile": "descriptive",
        "pilot": None,
        "blocks": blocks,
        "excluded": [],
        "rules": {"clock": "rounds", "horizon": 24, "channel": "full", "delivery": "full"},
    }
    if corruption == "promotion":
        m.update(phase="engineering", draw_phase="engineering")
    elif corruption == "profile":
        m.update(profile="robust")
    elif corruption == "attempts":
        blocks[0].update(
            rejections=[{"seed": 1234}], accepted=register.derive(root, "fracture", "demo", "000000", 1)
        )
    elif corruption == "duplicate":
        blocks[1]["grid"] = blocks[0]["grid"]
    else:
        blocks[0]["games"].reverse()
    pinned = digest(m)
    (tmp_path / "manifest.json").write_text(json.dumps(m))
    (tmp_path / "commitment.json").write_text(json.dumps(pinned))
    with pytest.raises(ValueError):
        register.load(tmp_path, pinned)


def test_study_chain_checks_its_own_committed_records(tmp_path, monkeypatch):
    """Exercise prepare, resume, hashes, load and phase contracts without claiming model results."""
    from types import SimpleNamespace

    from swarm.v3 import analysis, model_stations, study

    identity = {"kind": "llama.cpp", "context": 32768, "slots": 2}
    model = SimpleNamespace(identity=identity)
    admission = {
        "stations": {
            "identity": identity,
            "calls": 512,
            "seed": 1000,
            "passed": True,
            "stations": {
                s: {"invalid": 0, "complete_cases": 12, "passed": True} for s in model_stations.STATIONS
            },
        },
        "benchmark": {
            "identity": identity,
            "passed": True,
            "width": 2,
            "stable_reference": True,
            "profiles": [{"width": w, "grid": "dev", "passed": True} for w in (1, 2, 4)],
        },
    }

    def schedule(args):
        _, root, phase, block, n = args
        grid = f"{phase}-{block}"
        return dict(
            block=block,
            grid=grid,
            identity=grid,
            rejections=[],
            accepted=register.derive(root, "fracture", phase, block, 0),
            **register.assignments(root, phase, block, n),
        )

    def outcomes(path, *, verify, expected):
        parent, _ = register.load(path, expected)
        assert verify
        phase = parent["phase"]
        rows = []
        for i, b in enumerate(parent["blocks"]):
            for game in b["games"]:
                solved = i % 2 == 0 if phase != "solo" else game["cell"] != "uniform"
                total = 7 if phase == "solo" else 42
                rows.append(
                    {
                        "block": b["block"],
                        "cell": game["cell"],
                        "solved": solved,
                        "total": total,
                        "placed": total if solved else 0,
                        "restricted": 22,
                        "decisions": 100,
                        "packets": 8,
                        "delivered": 7,
                        "gifts": 0,
                        "invalid": 0,
                        "conflicts": 0,
                        "forwarders": 2,
                        "actionable": 1,
                    }
                )
        evidence = {"rows": rows, "gate": study.gate(phase, rows, True)}
        if phase == "pilot":
            evidence["plan"] = analysis.plan(rows, [b["block"] for b in parent["blocks"]])
        return evidence

    monkeypatch.setattr(register, "_admit", lambda *args: admission)
    monkeypatch.setattr(register, "_prepare_block", schedule)
    monkeypatch.setattr(study, "collect", outcomes)
    records = {}
    for phase, previous, opts in (
        ("solo", None, {}),
        ("engineering", "solo", {}),
        ("pilot", "engineering", {}),
        ("timing", "pilot", {"clock": "seconds", "horizon": 90}),
        ("confirm", "pilot", {"profile": "coarse", "registration": "test-only"}),
    ):
        path = tmp_path / phase
        if previous:
            opts.update(previous=tmp_path / previous, previous_sha=records[previous][1])
        root = register.prepare(path, controller="model", model=model, phase=phase, **opts)
        records[phase] = register.load(path, root)
        assert "dev" in records[phase][0]["excluded"]

    for phase, keys, value in (
        ("solo", ("qualification", "stations", "calls"), 511),
        ("solo", ("qualification", "stations", "seed"), 999),
        ("solo", ("qualification", "stations", "stations", "fine", "complete_cases"), 11),
        ("solo", ("qualification", "benchmark", "stable_reference"), False),
        ("solo", ("excluded",), [g for g in records["solo"][0]["excluded"] if g != "dev"]),
        ("engineering", ("qualification",), None),
        ("engineering", ("version",), "3.0"),
        ("pilot", ("rules", "horizon"), 25),
        ("timing", ("paired",), "other"),
        ("confirm", ("pilot", 0, "decisions"), 200),
        ("confirm", ("qualification", "gate", "solved"), 0),
        ("confirm", ("profile",), "robust"),
    ):
        tampered = deepcopy(records[phase][0])
        obj = tampered
        for key in keys[:-1]:
            obj = obj[key]
        obj[keys[-1]] = value
        with pytest.raises(ValueError):
            register._validate_contract(tampered)

    # No commitment should be published if the design fails its own gate.
    del admission["stations"]["calls"]
    with pytest.raises(ValueError, match="malformed"):
        register.prepare(tmp_path / "bad", controller="model", model=model, phase="solo")
    assert not (tmp_path / "bad" / "commitment.json").exists()
