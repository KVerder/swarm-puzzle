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
    identity = read(path)
    settings = identity["settings"]
    keys = settings.get("fixtures", settings.get("fractures"))
    fixture = keys[meta["iteration"] - 1]
    if any(meta.get(k) != v for k, v in fixture.items()):
        raise ValueError("manifest fixture differs from pinned study")
    fixtures.bind(fixture, asset, (json.dumps(public) + "\n").encode())
    if "cells" in settings:
        from scripts.network_study import trial_manifest
        from types import SimpleNamespace

        if "protocol" not in settings:
            # Before explicit pins, the study fingerprint included every swarm
            # module. Threading first shipped with swarm/messaging.py.
            sources = identity["sources"]
            if "swarm/team.py" not in sources:
                raise ValueError("missing historical team source identity")
            profile = team.protocol(assistance=settings["assistance"])
            del profile["communication"]
            profile["notebook_revision"] = settings.get("notebook_revision", 2)
            if "swarm/messaging.py" not in sources:
                del profile["messaging_revision"]
            settings = dict(settings, protocol=profile)
        else:
            revision = settings.get("notebook_revision", settings["protocol"]["notebook_revision"])
            if revision not in (2, 3):
                raise ValueError("unsupported notebook revision")
            profile = team.matched_profile(settings["assistance"], revision)
            decisions = {k: v for k, v in profile.items() if k != "brief_revision"}
            handoffs = {k: v for k, v in decisions.items() if k != "decision_revision"}
            before_handoffs = {k: v for k, v in handoffs.items() if k != "handoff_revision"}
            previous = {k: v for k, v in before_handoffs.items() if k != "interface_revision"}
            if settings["protocol"] not in (profile, decisions, handoffs, before_handoffs, previous):
                raise ValueError("unsupported study protocol")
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

    seen_turns = [0] * header["agents"]
    late_actors = set()

    def add_late(attempt, closure):
        from swarm.messaging import expand_history
        obs = json.loads(attempt["request"]["messages"][1]["content"])
        a = obs["agent"]
        if (not closure or not (header["manifest"].get("workbench_horizon_s")
                                or header["manifest"].get("admission_revision") == 2)
                or type(a) is not int or not 0 <= a < header["agents"] or a in late_actors
                or obs["simulated_seconds"] != round(closure["time"], 2)
                or obs["action_history"]["turns"] != seen_turns[a]
                or attempt["state"] not in ("failed", "completed")):
            raise ValueError("invalid record of a call outside the admission window")
        identity = f"{prefix}{a}.{seen_turns[a]+1}"
        if obs.get("messaging_revision") == 2:
            obs["action_history"] = expand_history(obs["action_history"])
        if attempt["identity"] != identity or attempt["request"] != pilot.decision_request(obs):
            raise ValueError("deadline call differs from the decision protocol")
        late_actors.add(a)
        add(attempt, "decision", identity, attempt["state"])

    for phase, packets in (("planning", plans), ("reflection", reflections)):
        for a, packet in enumerate(packets):
            identity = a if single_cell else prefix + str(a)
            for attempt in packet.get("previous_attempts", []):
                if phase != "reflection" or attempt["request"] != packet["request"] or attempt.get("failure_kind") != "timeout":
                    raise ValueError("invalid notebook retry")
                add(attempt, phase, identity, "failed")
            add(packet, phase, identity, "completed")
    for e in records:
        if e["type"] in ("decision", "model_error"):
            seen_turns[e["agent"]] += 1
        if e["type"] == "admission_closed" and "unadmitted" in e:
            if header["manifest"].get("admission_revision") == 2 and not e.get("discarded_epoch"):
                raise ValueError("late calls without a discarded epoch")
            for attempt in e["unadmitted"]:
                add_late(attempt, e)
        if e["type"] == "decision":
            add(e["reply"]["_audit"], "decision", e["decision_id"], "completed")
        if e["type"] == "model_error":
            if "attempt" not in e or e["attempt"]["request"] != pilot.decision_request(e["observation"]):
                raise ValueError("missing or altered failed attempt")
            add(e["attempt"], "decision", e["decision_id"], "failed")
    # A recovered legacy workbench game may have a separate manifest of transport
    # attempts. Independently check every listed call against its archived request.
    recovery_attempts = []
    supplement = path.parent / f"unscored-transport-{iteration:02}.json"
    if supplement.exists():
        if single_cell or not header["manifest"].get("workbench_horizon_s"):
            raise ValueError("unexpected transport recovery manifest")
        entries = read(supplement)
        extra = {r["call_id"]: r for r in entries}
        if len(extra) != len(entries) or extra.keys() & expected.keys():
            raise ValueError("duplicate recovery reference")
        closed = next((r for r in records if r["type"] == "admission_closed"), None)
        with path.open() as stream:
            for line in stream:
                r = json.loads(line)
                if r["state"] == "started" or r["call_id"] not in extra:
                    continue
                meta = extra.pop(r["call_id"])
                if any(meta[k] != r[k] for k in ("phase", "identity", "state")):
                    raise ValueError("recovered call metadata differs")
                recovery_attempts.append(r)
                a = int(r["identity"].split(".")[1])
                if not 0 <= a < header["agents"]:
                    raise ValueError("unknown actor in transport recovery manifest")
                if r["phase"] == "reflection":
                    if (r["state"] != "failed" or r.get("failure_kind") != "timeout" or
                            r["identity"] != prefix + str(a) or r["request"] != reflections[a]["request"]):
                        raise ValueError("recovered reflection differs from its retry")
                elif r["phase"] == "decision":
                    add_late(r, closed)
                    continue
                else:
                    raise ValueError("unexpected recovered call phase")
                add(r, r["phase"], r["identity"], r["state"])
        if extra:
            raise ValueError("missing recovered calls")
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
                and (r == packet if phase == "decision" or state == "failed" else r["response"] == packet["response"])
            ):
                pending.remove(key)
                del expected[key]
            else:
                raise ValueError("call state or response differs")
    if expected:
        raise ValueError("incomplete call ledger")
    return recovery_attempts


def verify_provenance(log, records, asset, public, notes):
    header = records[0]
    meta = header["manifest"]
    folder = Path(log).parent
    check_identity(folder, header, asset, public)
    if meta.get("policy"):
        from scripts.network_study import control_plan

        if notes != [control_plan(meta)] * header["agents"]:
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
        if "brief_revision" in meta:
            from swarm.skill_notes import skill_path
            snapshot = skill_path(folder, a).parent / "history" / f"game-{label}.md"
            guide = json.loads(p["request"]["messages"][1]["content"])["mechanics"]
            if not snapshot.is_file() or snapshot.read_text() != guide:
                raise ValueError("saved team guide differs from the player's planning request")
        if reflections:
            post = reflections[a]
            if json.loads(post["request"]["messages"][1]["content"])["your_prior_summary"] != notes[a]:
                raise ValueError("wrong plan in reflection")
            verify_packet(post, records, a, records[-1], "after", goal)
    verify_ledger(folder / "calls.jsonl", records, plans, reflections)
