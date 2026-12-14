"""Check provenance separately from replaying the simulator's transitions."""

import json
from pathlib import Path

from swarm import fixtures, team
from swarm.study import digest
from swarm.verified_memory import verify_packet
from scripts import logical_pilot as pilot


def read(path):
    return json.loads(path.read_bytes())


def check_identity(folder, header, asset, public):
    meta = header["manifest"]
    path = folder / "study.json"
    if not path.is_file():
        path = folder.parent / "study.json"
    if not path.is_file() or digest(path.read_bytes()) != meta.get("study_hash"):
        raise ValueError("missing or changed study identity")
    settings = read(path)["settings"]
    keys = settings.get("fixtures", settings.get("fractures"))
    fixture = keys[meta["iteration"] - 1]
    if any(meta.get(k) != v for k, v in fixture.items()):
        raise ValueError("manifest fixture differs from pinned study")
    fixtures.bind(fixture, asset, (json.dumps(public) + "\n").encode())
    if "cells" in settings:
        from scripts.network_study import trial_manifest
        from types import SimpleNamespace

        cells = [c for c in settings["cells"] if all(meta.get(k) == v for k, v in c.items())]
        if len(cells) != 1 or meta != trial_manifest(
            SimpleNamespace(**settings), cells[0], fixture, meta["study_hash"]
        ):
            raise ValueError("trial differs from matched study")
    else:
        config = settings.get("config", settings)
        contract = settings.get("contract", settings.get("profile", {}))
        window = config.get(
            "decision_seconds", settings.get("final" if meta["iteration"] == 10 else "practice")
        )
        if (
            header["edges"] != settings.get("edges", settings.get("graph_edges"))
            or header["agents"] != config["agents"]
            or any(meta.get(k) != v for k, v in contract.items())
            or meta["decision_window_s"] != window
            or header["fit_noise"] != config.get("fit_noise", 0.1)
        ):
            raise ValueError("trial differs from pinned network, contract or budget")
    if not meta.get("policy") and read(path.parent / "model.json") != settings["model"]:
        raise ValueError("model metadata differs from study")


def verify_ledger(path, records, plans, reflections=()):
    """A unique start and matching terminal record per call, including errors."""
    header = records[0]
    iteration = header["manifest"]["iteration"]
    prefix = f"{iteration - 1}."
    single_cell = "proposal_limit" in header["manifest"]
    expected = {}

    def add(packet, phase, identity, state):
        key = packet["call_id"]
        if key in expected:
            raise ValueError("duplicate call identity")
        expected[key] = (packet, phase, identity, state)

    for phase, packets in (("planning", plans), ("reflection", reflections)):
        for a, packet in enumerate(packets):
            add(packet, phase, a if single_cell else prefix + str(a), "completed")
    for e in records:
        if e["type"] == "decision":
            add(e["reply"]["_audit"], "decision", e["decision_id"], "completed")
        if e["type"] == "model_error":
            if "attempt" not in e or e["attempt"]["request"] != pilot.decision_request(e["observation"]):
                raise ValueError("missing or altered failed attempt")
            add(e["attempt"], "decision", e["decision_id"], "failed")
    pending = set()
    with path.open() as stream:
        for line in stream:
            r = json.loads(line)
            if not single_cell and not str(r["identity"]).startswith(prefix):
                continue
            key = r["call_id"]
            if key not in expected:
                raise ValueError("extra model call")
            packet, phase, identity, state = expected[key]
            if r["identity"] != identity or r["phase"] != phase or r["request"] != packet["request"]:
                raise ValueError("ledger request or attribution differs")
            if r["state"] == "started" and key not in pending:
                pending.add(key)
            elif (
                key in pending
                and r["state"] == state
                and (r == packet if phase == "decision" else r["response"] == packet["response"])
            ):
                pending.remove(key)
                del expected[key]
            else:
                raise ValueError("call state or response differs")
    if expected:
        raise ValueError("incomplete call ledger")


def verify_provenance(log, records, asset, public, notes):
    header = records[0]
    meta = header["manifest"]
    folder = Path(log).parent
    check_identity(folder, header, asset, public)
    if meta.get("policy"):
        from scripts.network_study import PLAN

        if notes != [PLAN] * header["agents"]:
            raise ValueError("wrong control strategy")
        return
    label = f"{meta['iteration']:02}"
    cell = "proposal_limit" in meta
    plans = read(folder / ("plans.json" if cell else f"before-{label}.json"))
    reflections = [] if cell else read(folder / f"strategy-{label}.json")
    if len(plans) != header["agents"] or (not cell and len(reflections) != len(plans)):
        raise ValueError("incomplete plans or reflections")
    if notes != [p["strategy"] for p in plans]:
        raise ValueError("plan differs from recorded notes")
    for a, p in enumerate(plans):
        goal = team.player_goal(header, a)
        prior = json.loads(p["request"]["messages"][1]["content"])["your_prior_summary"]
        expected_prior = ""
        if meta.get("condition") == "strategy" and meta["iteration"] > 1:
            from swarm.skill_notes import skill_entry

            expected_prior = f"# Vase repair skill · agent {a}\n"
            for i in range(1, meta["iteration"]):
                before = read(folder / f"before-{i:02}.json")[a]["strategy"]
                after = read(folder / f"strategy-{i:02}.json")[a]["strategy"]
                expected_prior += skill_entry(i, before, after)
        if prior != expected_prior:
            raise ValueError("unexpected prior strategy")
        verify_packet(p, [], a, {}, "before", goal)
        if reflections:
            post = reflections[a]
            if json.loads(post["request"]["messages"][1]["content"])["your_prior_summary"] != notes[a]:
                raise ValueError("wrong plan in reflection")
            verify_packet(post, records, a, records[-1], "after", goal)
    verify_ledger(folder / "calls.jsonl", records, plans, reflections)
