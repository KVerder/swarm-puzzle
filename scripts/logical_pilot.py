"""Logical Mistral trials. The model receives observations and names its own action and operands."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import heapq
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from urllib.request import Request, urlopen

import numpy as np

from swarm import model_calls, team, action_contract, assembly_protocol, events as action_events, solo_turn
from swarm.action_history import ActionHistory
from swarm.disclosures import inventory_reports, validate_references
from swarm.fit import boundary_score, outline_handedness
from swarm.graphs import make_graph, prescribed_graph
from swarm.engine import EngineConfig, perceived_dimensions, touching_faces
from swarm.full_actions import RULES, SCHEMA, TableActions
from swarm.motion import placed_pose, snap_motion, station_layout

MODEL = "mistral:latest"
MODEL_ID = "6577803aa9a036369e481d648a2baebb381ebc6e897f2bb9a766a2aa7bfbc1cf"
FIT_S = 0.20
MESSAGE_S = 0.05


def prepare(asset, private, public):
    from scipy.spatial import ConvexHull
    from swarm.asset import load_puzzle

    puzzle = load_puzzle(asset)
    pairs = puzzle.true_partner()
    face_count = sum(len(shard.faces) for shard in puzzle.shards)
    if len(pairs) != face_count or len(pairs) != 2 * len(puzzle.adjacency):
        raise ValueError("expected exactly one reciprocal sibling per fracture face")
    for (a, fa), (b, fb) in pairs.items():
        first, second = puzzle.shards[a], puzzle.shards[b]
        f, g = first.faces[fa], second.faces[fb]
        n1 = first.true_pose[:3, :3] @ f.normal
        n2 = second.true_pose[:3, :3] @ g.normal
        if a == b or pairs.get((b, fb)) != (a, fa) or np.dot(n1, n2) > -0.99:
            raise ValueError("invalid reciprocal fracture face pair")
    with os.fdopen(os.open(private, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
        json.dump(puzzle.adjacency, stream)

    descriptors = {}
    silhouettes = {}
    for shard in puzzle.shards:
        profile = shard.mesh.vertices[:, [0, 2]]
        profile = profile[ConvexHull(profile).vertices]
        profile -= (profile.max(axis=0) + profile.min(axis=0)) / 2
        profile /= max(float(np.abs(profile).max()), 1e-6)
        silhouettes[str(shard.id)] = profile.round(4).tolist()
        for index, face in enumerate(shard.faces):
            lengths = np.linalg.norm(face.seg1 - face.seg0, axis=1)
            x = face.samples - face.centroid
            radii = np.linalg.norm(x, axis=1)
            axes = np.linalg.svd(x, compute_uv=False) / np.sqrt(len(x))
            descriptors[f"{shard.id}.{index}"] = {
                "area_cm2": round(float(face.area) * 1e4, 3),
                "perimeter_cm": round(float(lengths.sum()) * 100, 3),
                "radius_quartiles_cm": (np.quantile(radii, [0.25, 0.5, 0.75]) * 100).round(3).tolist(),
                "spread_cm": (axes[:2] * 100).round(3).tolist(),
                "trace_cm": ((face.samples - face.centroid) * 100).round(4).tolist(),
                "segment_lengths_cm": (lengths * 100).round(4).tolist(),
                "normal": face.normal.tolist(),
                "centroid_m": face.centroid.tolist(),
            }
    public.write_text(
        json.dumps(
            {
                "anchors": puzzle.anchors,
                "shards": len(puzzle.shards),
                "faces": descriptors,
                "silhouettes": silhouettes,
            }
        )
        + "\n"
    )


def verify(private):
    pairs = {frozenset((f"{a}.{fa}", f"{b}.{fb}")) for a, fa, b, fb in json.loads(private.read_text())}
    for line in sys.stdin:
        request = json.loads(line)
        left, right = request["pair"]
        exact = frozenset((left, right)) in pairs
        if request["action"] != "snap":
            raise ValueError("the verifier only accepts a placement check")
        print(json.dumps(exact), flush=True)


def decision_request(observation):
    wire = solo_turn.model_view(observation) if observation.get("messaging_revision") == 2 else observation
    schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["fit", "snap", "wait"]},
            "source": {"type": "string"},
            "target": {"type": "string"},
            "message": {"type": "string"},
        },
        "required": ["action", "source", "target", "message"],
    }
    body = {
        "model": MODEL,
        "stream": False,
        "format": schema,
        "options": {"num_ctx": 4096, "num_predict": 110, "temperature": 0, "seed": 42},
        "messages": [
            {
                "role": "system",
                "content": "Rebuild the vase with your neighbours. "
                "Each inventory row gives one face ID, estimated area (cm2) and perimeter (cm). "
                "Choose your own action. For fit, name a source face you hold and a target on "
                "another shard you hold or on the vase. You receive a mildly noisy measurement "
                "from 0 to 1. For snap, name a source you hold and an open target on the vase. "
                "A confirmed placement stays, a failed placement returns to the bench. "
                "For wait use empty source and target. An optional message goes to neighbours. "
                "Copy face IDs as strings. Reply using action, source, target and message.",
            },
            {"role": "user", "content": json.dumps(wire, separators=(",", ":"))},
        ],
    }
    if "actions" in observation:
        body["messages"][0]["content"] = RULES
        body["format"] = SCHEMA
        body["options"].update(num_ctx=8192, num_predict=160)
    if "iteration" in observation:
        body["messages"][0]["content"] = assembly_protocol.rules_for(observation)
        body["format"] = assembly_protocol.reply_schema(observation)
    if "group_size" in observation:
        body["options"]["num_predict"] = -1
    if observation.get("solo_diagnostic"):
        body["options"]["num_ctx"] = 16384
    if observation.get("capability_revision") == 2:
        body["options"].update(num_ctx=32768, seed=observation.get("model_seed", 42))
    return body


def ask(host, observation, timeout):
    body = decision_request(observation)
    if observation.get("capability_revision") == 2:
        with model_calls.exchange(host, body, timeout, urlopen) as (raw, audit):
            command = json.loads(raw)
            if not action_contract.valid_command(command, body["format"]):
                raise ValueError("response outside the current command schema")
            return {**team.normalize(command), "_audit": audit}
    if observation.get("verified_memory", 0) >= 2:
        from swarm.search_workspace import choice_schema, decode_choice, routed_schema, decode_routed
        base = body["format"]
        if observation.get("combined_solo_turn"):
            base = solo_turn.priced_schema(observation, base)
        routed = observation["verified_memory"] >= 3
        body["format"] = (routed_schema if routed else choice_schema)(observation, base)
        body["options"]["num_ctx"] = 32768
        view = solo_turn.model_view(observation)
        body["messages"][1]["content"] = json.dumps(view, separators=(",", ":"))
        reply = request_action(host, body, timeout)
        wire = {k:v for k,v in reply.items() if k != "_audit"}
        if not action_contract.valid_command(wire, body["format"]):
            raise ValueError("choice outside public evidence class")
        return {**(decode_routed if routed else decode_choice)(wire, observation), "_audit": reply["_audit"]}
    if observation.get("combined_solo_turn"):
        body["options"]["num_ctx"] = 32768
        body["format"] = solo_turn.priced_schema(observation, body["format"])
        view = solo_turn.model_view(observation)
        body["messages"][1]["content"] = json.dumps(view, separators=(",", ":"))
        reply = request_action(host, body, timeout)
        wire = {k:v for k,v in reply.items() if k != "_audit"}
        if not action_contract.valid_command(wire, body["format"]):
            raise ValueError("combined response outside priced action grammar")
        return {**solo_turn.decode_reply(wire), "_audit": reply["_audit"]}
    return request_action(host, body, timeout)


def cost_review_request(observation, command, quote):
    decision = "Execute this exact command for the quoted seconds, or cancel it and choose again. No fit result is available yet."
    evidence = {}
    if observation.get("inspection_intent") or observation.get("action_contract_revision"):
        decision = "Execute for the quoted time or cancel at zero simulated cost and choose again."
        if command["action"] in ("fit", "inspect_edges"):
            prior = assembly_protocol.previous_fit(observation, command["source"], command["target"])
            if observation.get("action_contract_revision"):
                evidence["prior_inspection"] = ({"status": "unmeasured"} if prior is None else
                                                {"status": "measured", "similarity_0_to_1": prior,
                                                 "repeat_returns_same_reading": True})
            else:
                decision += (" You have not measured this pair." if prior is None else
                             f" You previously measured this pair at {prior}. Rechecking returns the same reading.")
    return {
        "model": MODEL, "stream": False,
        "options": {"num_ctx": 16384, "num_predict": -1, "temperature": 0, "seed": 42},
        "format": {"type": "object", "properties": {"execute": {"type": "boolean"}},
                   "required": ["execute"], "additionalProperties": False},
        "messages": [
            {"role": "system", "content": assembly_protocol.rules_for(observation)},
            {"role": "user", "content": json.dumps({
                "action_history": observation["action_history"], "strategy": observation["strategy"],
                "selected_command": command, "cost_quote": quote,
                "decision": decision, **evidence
            }, separators=(",", ":"))}
        ]
    }


def prediction_request(decision, quote, attached):
    """Fork the chosen command before execution; expose only public state and its quote."""
    req = decision["request"]
    question = "Predict the total number of previously loose pieces on the vase immediately after this approved command finishes. Exclude the original anchors. Return one integer in attached_after."
    return {**req, "options": {**req["options"], "num_predict": 48},
            "format": {"type": "object", "properties": {"attached_after": {"type": "integer", "minimum": 0}},
                       "required": ["attached_after"], "additionalProperties": False},
            "messages": [*req["messages"], {"role": "assistant", "content": decision["response"]["message"]["content"]},
                         {"role": "user", "content": json.dumps({"attached_before": attached, "cost_quote": quote,
                                                                  "question": question})}]}


def predict_attachments(host, body):
    return request_action(host, body, 35)


def review_quote(host, body):
    return request_action(host, body, 35)


def request_action(host, body, timeout):
    request = Request(host + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        packet = json.load(response)
        content = packet["message"]["content"]
    try:
        reply = json.loads(content)
        if isinstance(reply, dict):
            reply["_audit"] = {"request": body, "response": packet}
            return reply
    except json.JSONDecodeError:
        pass
    return {"_audit": {"request": body, "response": packet}}


def difference(left, right):
    fields = ("area_cm2", "perimeter_cm", "radius_quartiles_cm", "spread_cm")

    def distance(a, b):
        return abs(a - b) / max(abs(a), abs(b), 0.01)

    score = 0.0
    for field in fields:
        a, b = left[field], right[field]
        if not isinstance(a, list):
            a, b = [a], [b]
        score += sum(distance(x, y) for x, y in zip(a, b, strict=True)) / len(a)
    return score


def fit_reading(descriptors, seed, agent, a, b, *, clean=None, noise_bound=0.1):
    """Compare only the requested pair. Exact placement truth plays no role here."""
    if clean is None:  # Reproduce the historical size-only protocol.
        clean = math.exp(-difference(descriptors[a], descriptors[b]))
    noise_key = repr((seed, agent, sorted((a, b)))).encode()
    noise = (2 * noise_bound) * int.from_bytes(hashlib.sha256(noise_key).digest()[:8], "big") / (2**64 - 1) - noise_bound
    reported = round(max(0.0, min(1.0, clean + noise)), 4)
    return clean, reported


def trial_graph(count, manifest):
    if "graph_edges" in manifest:
        return prescribed_graph(count, manifest["graph_edges"])
    return make_graph(manifest.get("graph", "ring"), count, seed=manifest.get("graph_seed", 0))


def trial(
    public,
    geometry,
    verifier,
    host,
    seed,
    count,
    decisions,
    pool,
    log,
    deadline,
    *,
    strategies=None,
    manifest=None,
    replay_wall_stop=None,
    replay_wall_time=None,
    replay_unadmitted=(),
    replay_discarded=False,
    observe_completion=None,
    observe_event=None,
    discarded_attempts=None,
    sample_turns=None,
    call_log=None,
    policy=None,
    boundary_cache=None,
):
    noise_bound = (manifest or {}).get("fit_noise", 0.1)
    if not 0 <= noise_bound <= 1:
        raise ValueError("invalid fit noise")
    config = manifest or {}
    hard_end = config.get("workbench_horizon_s", math.inf)
    strict = config.get("admission_revision") == 2
    enforce_deadline = strict or math.isfinite(hard_end)
    world_seed = config.get("world_seed", seed)
    modern = config.get("scheduler_revision") == 2
    handoffs = modern and config.get("handoff_revision") == 1
    if modern and not (config.get("full_actions") and config.get("action_contract_revision")
                       and config.get("motion_revision", 1) >= 3 and config.get("request_revision", 1) >= 2):
        raise ValueError("queued scheduling needs moving actions and a request ledger")
    rng = random.Random(config.get("deal_seed", world_seed))
    placed = set(public["anchors"])
    shards = [shard for shard in range(public["shards"]) if shard not in placed]
    rng.shuffle(shards)
    ids = list(range(count))
    roles, seats = config.get("deal_order", ids), config.get("seats", ids)
    if sorted(roles) != ids or sorted(seats) != ids:
        raise ValueError("deal and seat assignments must be permutations")
    owner = {shard: roles[i % count] for i, shard in enumerate(shards)}
    hands, initial = station_layout(count, {s: seats[a] for s,a in owner.items()},
                                    config.get("pose_seed", world_seed), geometry)
    hands = {a: hands[seats[a]] for a in ids}
    if modern:
        rng = random.Random(config.get("tie_seed", world_seed))
    descriptors = public["faces"]
    shard_of = {face: int(face.split(".")[0]) for face in descriptors}
    neighbours = {i: sorted({(i - 1) % count, (i + 1) % count} - {i}) for i in range(count)}
    full = bool(manifest and manifest.get("full_actions"))
    moving = full and manifest.get("motion_revision", 1) >= 3
    current = moving and manifest.get("assembly_revision", 1) >= 2
    if current:
        cues = {f: outline_handedness(d) for f, d in descriptors.items()}
    clean_scores = {}
    if boundary_cache is not None:
        boundary_cache.bind(config)
    if moving:
        graph = trial_graph(count, manifest)
        neighbours = {a: sorted(set(graph.neighbors(a)) - {a}) for a in range(count)}
    table_type = assembly_protocol.AssemblyTable if moving else TableActions
    table = (
        table_type(
            owner,
            placed,
            geometry,
            descriptors,
            initial,
            hands,
            neighbours,
            trace_inspection=manifest.get("motion_revision", 1) >= 2,
        )
        if full
        else None
    )
    if manifest and manifest.get("cost_quote_revision"):
        table.public_cost_quotes = True
    contacts = []
    occupied, reserved, busy = set(), set(), set()
    evidence = [{} for _ in range(count)]
    threaded = modern and config.get("messaging_revision") == 2
    late_batch = list(replay_unadmitted)
    discarded_epoch = False
    from swarm.messaging import Inbox
    inbox = [Inbox(lambda: clock) if threaded else [] for _ in range(count)]
    turns = [0] * count
    failures = [[] for _ in range(count)]
    actions = []
    events = []
    snap_results = {}
    clock = work = 0.0
    solve_at = None
    reason = "decision_budget" if decisions is not None else "wall_deadline"
    admitting = True
    start = time.monotonic()

    history = ActionHistory() if (manifest or {}).get("action_history_revision") else None

    if "brief_revision" in config:
        from swarm import team_brief
        brief = dict(brief_revision=config["brief_revision"], scoring=team_brief.objective(config),
                     memory_condition=team_brief.memory(config))
    latest_results = {}
    observer_choices = {}
    subscriptions = {}
    standby = set()
    wake_reasons = {}

    def write(record_type, **fields):
        if record_type == "completed" and (manifest or {}).get("action_contract_revision"):
            action_contract.receipt_validator().validate(fields["receipt"])
            # Queued work can finish out of submission order.
            latest_results[fields["agent"]] = fields["receipt"]
        if history is not None:
            history.record(record_type, fields)
        print(json.dumps({"type": record_type, **fields}), file=log, flush=True)
        if observe_event is not None:
            observe_event(record_type, fields)

    queue = team.Rendezvous(table, inbox, write, config.get("request_lifetime_s", 15)) if modern else None
    retry_at, failures_in_row = {}, [0] * count
    pages = [{} for _ in range(count)]

    def retry(agent, penalize=True):
        if modern:
            if penalize:
                failures_in_row[agent] += 1
                if failures_in_row[agent] == 3:
                    write("suspended", agent=agent, time=clock, until="trial_end",
                          decision_id=f"{seed}.{agent}.{turns[agent]}")
            retry_at[agent] = clock + 0.05
            write("retry", agent=agent, time=clock, eligible=retry_at[agent],
                  decision_id=f"{seed}.{agent}.{turns[agent]}")

    def reject(agent, command, code, reason):
        retry(agent, code not in ("resource_conflict", "stale_observation"))
        identity = f"{seed}.{agent}.{turns[agent]}"
        write("rejected", agent=agent, decision_id=identity, time=clock, code=code, reason=reason)
        inbox[agent].append({"type":"action_rejection", "decision_id":identity, "status":"rejected",
                             "code":code, "reason":reason, "submitted":command})

    def schedule(at, record, identity=None):
        if current:
            actor = record["agent"]
            record = action_events.admit(record, len(actions), identity or f"{seed}.{actor}.{turns[actor]}")
        heapq.heappush(events, (at, len(actions), record))
        actions.append(record)
        write("scheduled", **record)

    def start_joint(record, outcome, identity):
        nonlocal work
        reserved.update(record["locks"])
        busy.update(record["participants"])
        duration = record["duration"]
        snap_results[identity if current else record["agent"]] = outcome
        work += min(duration, hard_end - clock)
        schedule(clock + duration, dict(record, start=clock, end=clock+duration), identity)

    def verify_pair(action, pair, agent):
        verifier.stdin.write(
            json.dumps({"action": action, "pair": pair, "agent": agent, "trial": seed}) + "\n"
        )
        verifier.stdin.flush()
        return json.loads(verifier.stdout.readline())

    size_noise = EngineConfig().size_noise

    def inventory_row(agent, face):
        shard, idx = map(int, face.split("."))
        desc = descriptors[face]
        area, perimeter = perceived_dimensions(
            config.get("noise_seed", world_seed), agent, shard, idx, desc["area_cm2"], desc["perimeter_cm"], size_noise
        )
        return [face, area, perimeter]

    def close_contacting_faces():
        keys, centres, normals = [], [], []
        for face, sid in shard_of.items():
            if sid in placed:
                pose = geometry[f"s{sid}_pose"]
                desc = descriptors[face]
                keys.append((sid, int(face.split(".")[1])))
                centres.append(pose[:3, :3] @ desc["centroid_m"] + pose[:3, 3])
                normals.append(pose[:3, :3] @ desc["normal"])
        touching = touching_faces(keys, centres, normals, EngineConfig().mate_dist)
        occupied.update(f"{sid}.{idx}" for sid, idx in touching)
        contacts[:] = sorted(
            [
                [f"{x}.{i}", f"{y}.{j}"]
                for (x, i), others in touching.items()
                for y, j in others
                if (x, i) < (y, j)
            ]
        )

    close_contacting_faces()
    faces = sorted(descriptors, key=lambda face: tuple(map(int, face.split("."))))
    inventories = [{f: inventory_row(agent, f) for f in faces} for agent in range(count)]

    if moving:
        table.visible_placement = config.get("movement_revision", 4 if modern else 3) >= 4
        table.structured_receipts = bool(manifest.get("action_contract_revision"))
        table.private_benches = manifest.get("inventory_visibility") == "communicated"
        table.inventory = inventories
        table.threaded_requests = threaded
        table.handoffs = handoffs
        table.request_interface = 8 if modern else manifest.get("verified_memory", 0)
        table.request_ledger = manifest.get("request_revision", 1) >= 2
    write(
        "header",
        model=None if manifest and manifest.get("policy") else MODEL,
        model_id=None if manifest and manifest.get("policy") else MODEL_ID,
        trial=seed + 1,
        agents=count,
        ownership=owner,
        anchors=sorted(placed),
        fit_s=None if moving else FIT_S,
        fit_noise=noise_bound,
        hands=hands,
        poses={**initial, **{s: placed_pose(geometry, s) for s in placed}},
        edges=sorted({tuple(sorted((a, b))) for a, bs in neighbours.items() for b in bs}),
        timing="minimum-jerk",
        interface="iterated-assembly-v3"
        if moving
        else "full-actions-v2"
        if full
        else "independent-face-addressing-v1",
        manifest=manifest,
    )

    def dispatch(identity, obs, timeout):
        # The executor can have fewer workers than players. Recheck here, not
        # just when queueing, and never log a request that was not issued.
        if enforce_deadline and math.isfinite(deadline):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("decision window closed before dispatch")
            timeout = min(timeout, remaining)
        return model_calls.traced(call_log, "decision", identity, policy or ask, host, obs, timeout)

    def resolve_batch(proposals):
        """Commit a seeded ordering of a frozen epoch. No inference during resolution."""
        nonlocal work
        for agent, held, exposed, observation, reply, error in proposals:
            turns[agent] += 1
            identity = f"{seed}.{agent}.{turns[agent]}"
            if error is not None:
                retry(agent)
                write("model_error", agent=agent, time=clock, error=str(error),
                      **({"attempt": error.attempt} if hasattr(error, "attempt") else {}),
                      **({"decision_id": f"{seed}.{agent}.{turns[agent]}", "observation": observation}
                         if current else {}))
                continue
            if threaded and observation["recent_events"]:
                inbox[agent].cursor = observation["recent_events"][-1]["inbox_seq"]
            write(
                "decision",
                decision_id=f"{seed}.{agent}.{turns[agent]}",
                agent=agent,
                time=clock,
                observation=observation,
                reply=reply,
            )
            if observation.get("action_contract_revision"):
                command = {k:v for k,v in reply.items() if k != "_audit"}
                if not action_contract.valid_command(command, assembly_protocol.reply_schema(observation)):
                    reject(agent, command, "invalid_command", "Command does not match any available JSON action.")
                    continue
            message = reply.get("message")
            to = reply.get("to", "all") if full else "all"
            audience = table.audience(agent) if moving else neighbours[agent]
            recipients = [n for n in audience if to == "all" or str(to) == str(n)]
            sent = isinstance(message, str) and bool(message.strip()) and bool(recipients)
            relay = reply.get("relay_of")
            if current and sent and relay is not None:
                known = {e["message_id"] for e in [*observation.get("earlier_messages", []), *observation["recent_events"]] if "message_id" in e}
                if type(relay) is not int or relay not in known:
                    reason_text = "Choose a delivered message ID from your recent events to mark a relay."
                    write("message_rejected", agent=agent, time=clock, reason=reason_text)
                    inbox[agent].append({"error": reason_text})
                    sent = False
            if current and sent:
                length = assembly_protocol.message_tokens(message)
                if length > assembly_protocol.MESSAGE_LIMIT:
                    reason_text = f"Message uses {length} tokens; limit is {assembly_protocol.MESSAGE_LIMIT}."
                    if observation.get("action_contract_revision"):
                        reject(agent, command, "message_too_long", reason_text)
                        continue
                    write("message_rejected", agent=agent, time=clock, tokens=length, reason=reason_text)
                    inbox[agent].append({"error": reason_text})
                    sent = False
            delivery = None
            if sent:
                delivery = {
                        "kind": "message",
                        "agent": agent,
                        "text": message if moving else message[: 600 if full else 240],
                        "recipients": recipients,
                        **({"message_tokens": length} if current else {}),
                        **({"relay_of": relay} if current and relay is not None else {}),
                        "start": clock,
                        "end": clock + MESSAGE_S,
                    }
                if modern and "disclose" in reply:
                    delivery["disclose"] = reply["disclose"]
                if not full:
                    schedule(clock + MESSAGE_S, delivery)
            if full:
                try:
                    if agent in busy:
                        raise team.Conflict("agent participating in a simultaneous transfer")
                    if moving and table.private_benches:
                        validate_references(reply, observation)
                    physical_reply = reply
                    if observation.get("inspection_action") and reply.get("action") == "inspect_edges":
                        physical_reply = {**reply, "action": "fit"}
                    prices = None
                    if getattr(table, "public_cost_quotes", False):
                        command = {k: v for k, v in reply.items() if k != "_audit"}
                        if observation.get("inspection_intent") and physical_reply["action"] == "fit":
                            prior = assembly_protocol.previous_fit(observation, command.get("source"), command.get("target"))
                            if command.get("inspection") != ("new" if prior is None else "recheck"):
                                raise ValueError("Choose a new or previously measured pair according to your inspection intent")
                        prices = table.quote_solo(agent, physical_reply, held, exposed, reserved, busy, contacts)
                        if observation.get("combined_solo_turn"):
                            offered = solo_turn.sheet_prices(observation["price_sheet"], command)
                            if offered != [v["seconds"] for v in prices.values()]:
                                raise RuntimeError("selected tariff differs from live planner")
                            approval = {"execute": reply["execute"], "from_decision": True}
                        else:
                            body = cost_review_request(observation, command, prices)
                            try:
                                approval = review_quote(host, body)
                            except (OSError, ValueError) as error:
                                approval = {"error": str(error)}
                        approved = approval.get("execute") is True
                        write("cost_review", agent=agent, decision_id=f"{seed}.{agent}.{turns[agent]}",
                              time=clock, quote=prices, approved=approved, reply=approval)
                        if not approved:
                            continue
                        if manifest.get("pre_action_prediction"):
                            attached = len(placed) - len(public["anchors"])
                            if observation.get("combined_solo_turn"):
                                prediction = {"attached_after": reply["attached_after"], "from_decision": True}
                            else:
                                request = prediction_request(reply["_audit"], prices, attached)
                                try:
                                    prediction = predict_attachments(host, request)
                                except (OSError, ValueError) as error:
                                    prediction = {"error": str(error)}
                            write("prediction", agent=agent, decision_id=f"{seed}.{agent}.{turns[agent]}",
                                  time=clock, attached_before=attached, reply=prediction)
                    verb = reply.get("action")
                    if modern and verb in ("accept_compare", "accept_collaboration", "accept_transfer"):
                        queue.book(agent, command, identity, clock)
                        failures_in_row[agent] = 0
                        work += min(MESSAGE_S, hard_end - clock)
                        if observe_completion is not None:
                            observer_choices[identity if current else agent] = reply["_audit"]
                        continue
                    if modern and verb in ("withdraw", "browse", "quote"):
                        record = dict(kind=verb, agent=agent, participants=[agent], locks=[], duration=MESSAGE_S)
                        outcome = True
                        if verb == "quote":
                            op = command["operation"]
                            pair = [command["source"], command["target"]]
                            preview = dict(action="fit" if op=="inspect_edges" else op, source=pair[0], target=pair[1])
                            prices_for_pair = table.quote_solo(agent, preview, held, exposed, reserved, busy, contacts)
                            record.update(pair=pair, operation=op,
                                          seconds={k:v["seconds"] for k,v in prices_for_pair.items()})
                        elif verb == "withdraw":
                            rid = command["request"]
                            if rid in queue.bookings:
                                raise team.Conflict("request already committed")
                            if rid not in table.requests or table.requests[rid]["requester"] != agent:
                                raise team.AdmissionError("request already closed")
                            record["request"] = rid
                            queue.close(rid, "withdrawn", clock)
                        else:
                            record["page"] = {k:v for k,v in command.items() if k != "action"}
                    else:
                        planned = team.draft(table) if modern else table
                        record, outcome = planned.plan(
                            agent, physical_reply, held, exposed, reserved, busy, contacts, verify_pair, sent
                        )
                        if modern:
                            team.commit(table, planned)
                    if delivery:
                        schedule(clock + MESSAGE_S, delivery)
                    if isinstance(reply.get("note"), str):
                        table.notes[agent] = reply["note"] if current else reply["note"][:600]
                    failures_in_row[agent] = 0
                    if record.get("notify_on_change") or reply.get("after_delivery") == "notify_on_change":
                        record["notify_on_change"] = True
                        # The sender receives one acknowledgment of its own. Any
                        # additional delivery, even while sending, merits a wakeup.
                        if verb == "standby":
                            standby.add(agent)
                        # A peer may already have committed a booking in this
                        # frozen epoch. Count from the view the player saw.
                        baseline = inbox[agent].cursor if handoffs and threaded else len(inbox[agent])
                        subscriptions[agent] = (len(placed), baseline + 1, identity)
                    if physical_reply is not reply:
                        record["agent_action"] = reply["action"]
                    if prices is not None:
                        branch = "fixed" if "fixed" in prices else ("if_correct" if outcome else "if_wrong")
                        if not math.isclose(record["duration"], prices[branch]["seconds"], rel_tol=0, abs_tol=1e-12):
                            raise RuntimeError("quoted and charged simulated time differ")
                except ValueError as err:
                    if observation.get("action_contract_revision"):
                        code = err.code if modern and isinstance(err, team.AdmissionError) else "action_unavailable"
                        reject(agent, command, code, str(err))
                        continue
                    write("rejected", agent=agent, time=clock, reason=str(err))
                    inbox[agent].append(
                        {"error": str(err), "submitted": {k: v for k, v in reply.items() if k != "_audit"}}
                    )
                    continue
                reserved.update(record["locks"])
                busy.update(record["participants"])
                duration = record["duration"]
                # A receiver can start another action while its accepted offer is in flight.
                key = identity if current else agent
                snap_results[key] = outcome
                work += min(duration, hard_end - clock)
                if observe_completion is not None:
                    observer_choices[key] = reply["_audit"]
                schedule(clock + duration, {**record, "start": clock, "end": clock + duration})
                continue
            action, a, b = (reply.get(k) for k in ("action", "source", "target"))
            if action == "wait":
                busy.add(agent)
                duration = 0.1
                work += min(duration, hard_end - clock)
                schedule(
                    clock + duration,
                    {
                        "kind": "wait",
                        "agent": agent,
                        "start": clock,
                        "end": clock + duration,
                        "duration": duration,
                    },
                )
                continue
            if (
                action not in ("snap", "fit")
                or a not in held
                or not (b in exposed or (action == "fit" and b in held))
                or shard_of[a] == shard_of[b]
            ):
                reason_text = "invalid action or face outside your available inventory"
            elif shard_of[a] in reserved or b in reserved or shard_of[b] in reserved:
                reason_text = "simultaneous reservation"
            else:
                reason_text = ""
            if reason_text:
                write("rejected", agent=agent, time=clock, reason=reason_text)
                inbox[agent].append({"action": action, "source": a, "target": b, "error": reason_text})
                continue
            source = shard_of[a]
            details = {}
            duration = FIT_S
            if action == "snap":
                reserved.update((source, b))
                pair = [a, b]
                result = verify_pair("snap", pair, agent)
                snap_results[agent] = result
                motion = snap_motion(geometry, descriptors, pair, initial, hands[agent], result, FIT_S)
                duration = motion["duration"]
                details["motion"] = motion
            busy.add(agent)
            work += min(duration, hard_end - clock)
            schedule(
                clock + duration,
                {
                    "kind": action,
                    "agent": agent,
                    "pair": [a, b],
                    "start": clock,
                    "end": clock + duration,
                    "duration": duration,
                    **details,
                },
            )

    while len(placed) < public["shards"] or (full and events) or (queue and queue.bookings):
        if clock >= hard_end:
            reason = "horizon"
            for _, _, event in sorted(events):
                write("interrupted", event_id=event["event_id"], decision_id=event["decision_id"], time=clock)
            break
        if modern:
            table.now = clock
            exposed_now = [f for f in faces if shard_of[f] in placed and f not in occupied and f not in reserved]
            queue.advance(clock, busy, reserved, exposed_now, contacts, verify_pair, start_joint)
            retry_at = {a: t for a,t in retry_at.items() if t > clock}
        expired = (
            sum(turns) >= replay_wall_stop and (replay_wall_time is None or clock >= replay_wall_time)
            if replay_wall_stop is not None
            else time.monotonic() >= deadline - (2 if decisions is not None and not modern else 0)
        )
        sampled = sample_turns is not None and sum(turns) >= sample_turns
        at_horizon = clock >= config.get("horizon_s", math.inf)
        rebuilding = replay_discarded and expired and not discarded_epoch
        if admitting and (expired or sampled or at_horizon) and not rebuilding:
            admitting = False
            reason = "sample_complete" if sampled else "horizon" if at_horizon else "wall_deadline"
            if decisions is None or modern:
                write("admission_closed", decisions=sum(turns), time=clock,
                      **({"discarded_epoch": True} if strict and discarded_epoch else {}),
                      **({"unadmitted": late_batch} if threaded and late_batch else {}))
            if not events and not (queue and queue.bookings):
                break
        if moving:
            table.now = clock
        pending = []
        order = list(range(count))
        if modern and sample_turns is not None and sample_turns-sum(turns) < count:
            random.Random(f"{config.get('tie_seed',world_seed)}-{sum(turns)}").shuffle(order)
        for agent in order:
            if modern and sample_turns is not None and sum(turns)+len(pending)>=sample_turns:
                break
            if (
                not admitting
                or agent in busy
                or (modern and (agent in queue.waiting or agent in retry_at or failures_in_row[agent] >= 3))
                or (decisions is not None and turns[agent] >= decisions)
                or len(placed) == public["shards"]
            ):
                continue
            if agent in subscriptions:
                last_placed, last_inbox, decision_id = subscriptions[agent]
                if len(placed) == last_placed and len(inbox[agent]) == last_inbox:
                    continue
                wake_reasons[agent] = "incoming item" if len(inbox[agent]) != last_inbox else "vase placement"
                write("notification", agent=agent, decision_id=decision_id, time=clock, reason=wake_reasons[agent])
                del subscriptions[agent]
                standby.discard(agent)
            held = [
                f
                for f in faces
                if owner.get(shard_of[f]) == agent
                and shard_of[f] not in placed
                and shard_of[f] not in reserved
            ]
            exposed = [f for f in faces if shard_of[f] in placed and f not in occupied
                       and (config.get("hide_reservations") or f not in reserved)]
            visible_neighbours = [] if config.get("blind_silent") and config["communication"] == "silent" else neighbours[agent]
            observation = {
                "agent": agent,
                "neighbours": visible_neighbours,
                "simulated_seconds": round(clock, 2),
                "held": [inventories[agent][f] for f in held],
                "on_vase": [inventories[agent][f] for f in exposed],
                "own_fit_readings": [[a, b, val] for (a, b), val in evidence[agent].items()],
                "own_failed_snaps": failures[agent],
                "recent_events": inbox[agent][-8:],
                "strategy": strategies[agent] if strategies else "",
            }
            if decisions is not None and manifest and manifest.get("show_budget"):
                observation["turns_including_this_one"] = decisions - turns[agent]
                observation["scoring"] = (
                    "Each agent has a fixed number of turns including waits. "
                    "The team score is the number of correctly attached loose shards "
                    "at the end. Elapsed time earns no points for an incomplete vase."
                )
            if full:
                observation.update(table.observed(agent, reserved, occupied, contacts))
                if handoffs:
                    observation["handoff_revision"] = 1
                    # A queued handoff can outlive the accepting player's
                    # registration. It can no longer be accepted or withdrawn.
                    for field in ("requests", "outgoing_requests"):
                        observation[field] = [q for q in observation[field] if q["request"] not in queue.bookings]
                if moving and table.private_benches:
                    observation["inventory_reports"] = inventory_reports(
                        inbox[agent], visible_neighbours, typed=modern,
                        local=placed | {shard_of[f] for f in held})
                if decisions is not None:
                    observation["turns_including_this_one"] = decisions - turns[agent]
                observation["scoring"] = (
                    "One point per correct loose shard. Time earns no points on an incomplete vase."
                )
                observation["recent_events"] = inbox[agent].batch() if threaded else inbox[agent][-20:]
                if threaded:
                    observation.update(messaging_revision=2, earlier_messages=inbox[agent].earlier_messages())
                if moving:
                    if current:
                        shown = [q["pair"][0] for q in observation["requests"] if q["kind"] == "request_compare"]
                        visible = held + exposed + shown
                        observation.update(group_size=count, outline_handedness={f: cues[f] for f in visible})
                    observation["iteration"] = seed + 1
                    observation["scoring"] = assembly_protocol.GOAL
                    observation["memory_condition"] = (
                        "Your next planning phase can read your post-trial strategy."
                        if manifest.get("condition") == "strategy"
                        else "Your next trial starts with no prior strategy."
                    )

            if moving and manifest.get("single_attempt"):
                observation.update(single_attempt=True, fit_noise=noise_bound,
                                   scoring=assembly_protocol.SINGLE_GOAL,
                                   memory_condition="Single attempt with a fresh private notebook.")
            if moving and manifest.get("solo_diagnostic"):
                observation.update(solo_diagnostic=True, actions=list(assembly_protocol.SOLO_ACTIONS),
                                   scoring=assembly_protocol.SOLO_GOAL,
                                   memory_condition="Single trial with your own current plan and notes.")
            if moving and manifest.get("team_series_length"):
                length = manifest["team_series_length"]
                observation.update(team_series_length=length, scoring=assembly_protocol.team_goal(length),
                                   fit_noise=noise_bound)
                if manifest.get("solo_diagnostic"):
                    observation["memory_condition"] = ("Carry your private strategy across games."
                        if manifest.get("condition") == "strategy" else "Your notebook starts empty each game.")
            if math.isfinite(hard_end):
                observation["scoring"] += team.clock_rule(hard_end)
            if moving and manifest.get("solo_guidance_revision"):
                observation["solo_guidance_revision"] = manifest["solo_guidance_revision"]
            if moving and manifest.get("cost_quote_revision") and not manifest.get("solo_manual_revision"):
                observation["cost_quote_revision"] = manifest["cost_quote_revision"]
            if config.get("decision_revision") == 2:
                observation["decision_revision"] = 2
            if history is not None:
                observation["action_history"] = history.view(agent)
            if moving and manifest.get("solo_manual_revision") in (1, 2, 3, 4):
                observation.update(
                    solo_manual_revision=manifest["solo_manual_revision"],
                    scoring="Five solo games. Only game five is scored by time to complete the vase.",
                    memory_condition="You can carry your private strategy notebook across games.",
                    your_turn="Choose your next action now. Use the latest result and current inventory. Return only your command.",
                )
            if moving and manifest.get("inspection_intent"):
                observation["inspection_intent"] = (
                    "For fit, choose new to inspect an unmeasured pair or recheck to inspect a pair "
                    "you already measured. Select both faces yourself. Each fit only measures, then returns the piece. "
                    "0 means poor and 1 means good. Only a successful snap attaches a piece to the vase. "
                    "Your reading for the same pair is stable."
                )
            if moving and manifest.get("inspection_action") == "inspect_edges":
                observation["inspection_action"] = "inspect_edges"
                observation["actions"] = ["inspect_edges" if op == "fit" else op for op in observation["actions"]]
                if "inspection_intent" in observation:
                    observation["inspection_intent"] = observation["inspection_intent"].replace(" fit", " inspect_edges")
                observation["recent_events"] = [
                    {**e, "kind": "inspect_edges"} if e.get("kind") == "fit" else e
                    for e in observation["recent_events"]]
            if moving and manifest.get("action_contract_revision"):
                observation["action_contract_revision"] = manifest["action_contract_revision"]
            if manifest and manifest.get("combined_solo_turn"):
                observation.update(combined_solo_turn=1, loose_count=public["shards"] - len(public["anchors"]),
                                   anchor_count=len(public["anchors"]), attached_now=len(placed) - len(public["anchors"]),
                                   decision_window_s=manifest["decision_window_s"],
                                   price_sheet=solo_turn.price_sheet(table, agent, held, exposed, reserved, busy, contacts))
            if modern:
                observation.update(capability_revision=2, model_seed=config.get("model_seed", 42), search_assistance=config["search_assistance"],
                                   communication=config["communication"], fit_noise=noise_bound,
                                   request_lifetime_s=queue.lifetime,
                                   peer_readings=inbox[agent].readings() if threaded else
                                   [e for e in inbox[agent] if e.get("type") == "comparison_result"])
                if config.get("interface_revision") == 3:
                    observation["interface_revision"] = 3
                    if config.get("proposal_limit") is not None:
                        observation["team_proposals_remaining"] = config["proposal_limit"] - sum(turns)
                if config.get("objective"):
                    observation["memory_condition"] = "Independent trial, no previous-game memory."
                    observation["scoring"] = config["objective"]
                if "brief_revision" in config:
                    anchors = len(public["anchors"])
                    observation.update(
                        **brief,
                        team_progress=dict(attached=len(placed) - anchors,
                                           total=public["shards"] - anchors,
                                           remaining=public["shards"] - len(placed)),
                        latest_result=latest_results.get(agent),
                    )
            if manifest and manifest.get("verified_memory"):
                from swarm.search_workspace import worksheet
                observation["verified_memory"] = manifest["verified_memory"]
                if not modern or config["search_assistance"] != "off":
                    if modern:
                        observation["page"] = pages[agent].copy()
                    observation["worksheet"] = worksheet(observation)
                    if modern:
                        pages[agent] = observation["page"].copy()
                if manifest["verified_memory"] >= 7 and not held and observation.get("outgoing_requests"):
                    observation["actions"].append("wait_for_update" if manifest["verified_memory"] >= 8 else "follow_request")
                if manifest["verified_memory"] >= 8 and agent in wake_reasons:
                    observation["wake_reason"] = wake_reasons.pop(agent)
            if modern or (config.get("decision_revision") == 2 and manifest.get("solo_diagnostic")):
                schema = assembly_protocol.reply_schema(observation)
                observation["actions"] = sorted({b["properties"]["action"]["const"] for b in schema["anyOf"]})
                if not observation["actions"]:
                    continue
            if rebuilding:
                pending.append((agent, observation))
                continue
            timeout = 35 if decisions is None or modern else min(35, max(1, deadline - time.monotonic() - 2))
            pending.append((agent, held, exposed, observation, pool.submit(
                dispatch, f"{seed}.{agent}.{turns[agent]+1}", observation, timeout)))
        if rebuilding:
            # Reconstruct the frozen observations (including wake notifications)
            # without running any model or allowing a rejected epoch to mutate play.
            if not pending or not strict:
                raise ValueError("unexpected discarded epoch")
            offered = dict(pending)
            for packet in late_batch:
                actor = int(packet["identity"].split(".")[1])
                if actor not in offered or packet["request"] != decision_request(offered.pop(actor)):
                    raise ValueError("discarded decision differs from frozen observation")
            discarded_epoch = True
            continue
        rng.shuffle(pending)
        proposals = team.collect(pending, modern)
        if proposals and enforce_deadline and time.monotonic() >= deadline:
            # The simultaneous decision batch missed admission. All wire calls remain in calls.jsonl.
            late_batch = [getattr(error, "attempt", {}) if error else reply.get("_audit", {})
                          for _, _, _, _, reply, error in proposals]
            discarded_epoch = True
            late_batch = [packet for packet in late_batch if packet]
            if discarded_attempts is not None:
                discarded_attempts.extend(late_batch)
            continue
        resolve_batch(proposals)
        if modern:
            next_event = events[0][0] if events else math.inf
            wake = queue.next_time(clock) if (admitting or queue.bookings) else math.inf
            if admitting:
                wake = min([wake, *(t for a,t in retry_at.items() if failures_in_row[a] < 3
                                    and (decisions is None or turns[a] < decisions))])
            if wake < next_event:
                clock = min(wake, hard_end)
                continue
        if not events:
            if pending:
                continue
            if subscriptions and admitting and len(placed) < public["shards"]:
                if standby and standby == subscriptions.keys():
                    if decisions is None or any(turn < decisions for turn in turns):
                        reason = "all_idle"
                    break
                for listener, (_, _, origin) in subscriptions.items():
                    wake_reasons[listener] = "no runnable peer"
                    write("notification", agent=listener, decision_id=origin, time=clock, reason="no runnable peer")
                subscriptions.clear()
                standby.clear()
                continue
            if admitting and (decisions is None or any(turn < decisions for turn in turns)):
                reason = "retry_limit" if any(n>=3 for n in failures_in_row) else "no_legal_options"
            break
        clock = min(events[0][0], hard_end)
        while events and events[0][0] == clock:
            _, _, event = heapq.heappop(events)
            agent = event["agent"]
            if event["kind"] == "message":
                for recipient in event["recipients"]:
                    delivered = {"from": agent, "text": event["text"]}
                    if current:
                        delivered["message_id"] = event["event_id"]
                    if moving and table.structured_receipts:
                        delivered.update(type="peer_message", to=recipient)
                        if "disclose" in event:
                            delivered["disclose"] = event["disclose"]
                        if "relay_of" in event:
                            delivered["relay_of"] = event["relay_of"]
                    inbox[recipient].append(delivered)
                if moving and table.structured_receipts:
                    event["receipt"] = action_contract.receipt(event, None, 0)
                write("completed", **event)
                continue
            if full:

                def measure(viewer, a, b):
                    clean = None
                    if current:
                        pair = tuple(sorted((a, b)))
                        if pair not in clean_scores:
                            clean_scores[pair] = (
                                boundary_score(descriptors, geometry, *pair) if boundary_cache is None
                                else boundary_cache.get(pair, boundary_score, descriptors, geometry)
                            )
                        clean = clean_scores[pair]
                    clean, reported = fit_reading(descriptors, config.get("noise_seed", world_seed), viewer, a, b, clean=clean, noise_bound=noise_bound)
                    write(
                        "measurement",
                        agent=viewer,
                        pair=[a, b],
                        clean=clean,
                        noisy=reported,
                        crossed_threshold=(clean >= 0.8) != (reported >= 0.8),
                    )
                    return reported

                if moving:
                    table.now = clock
                key = event["decision_id"] if current else agent
                result = table.complete(
                    event, snap_results.pop(key), evidence, inbox, failures, occupied, measure
                )
                if modern:
                    if event["kind"] == "browse":
                        pages[agent] = event["page"]
                    if "request_kind" in event:
                        queue.delivered(event["request"], clock)
                    if event["kind"].startswith("accept_") or event["kind"] == "decline":
                        queue.notify(dict(request=event["request"], requester=event["requester"], recipient=agent),
                                     "declined" if event["kind"] == "decline" else "completed", clock,
                                     decision_id=event["decision_id"])
                if event["kind"] == "snap" and result:
                    close_contacting_faces()
                    if len(placed) == public["shards"] and solve_at is None:
                        solve_at = clock
                busy.difference_update(event["participants"])
                reserved.difference_update(event["locks"])
                write("completed", **event, result=result)
                if observe_completion is not None:
                    receipt = {k: event[k] for k in ("kind", "decision_id", "pair", "duration") if k in event}
                    if event.get("agent_action"):
                        receipt["kind"] = event["agent_action"]
                    observe_completion(observer_choices.pop(key), event.get("receipt", {**receipt, "result": result}))
                continue
            busy.remove(agent)
            if event["kind"] == "wait":
                write("completed", **event)
                continue
            a, b = event["pair"]
            if event["kind"] == "fit":
                clean, result = fit_reading(descriptors, world_seed, agent, a, b)
                write(
                    "measurement",
                    agent=agent,
                    pair=[a, b],
                    clean=clean,
                    noisy=result,
                    crossed_threshold=(clean >= 0.8) != (result >= 0.8),
                )
                evidence[agent][a, b] = result
            else:
                result = snap_results.pop(agent)
                hands[agent] = event["motion"]["end_hand"]
                source = shard_of[a]
                reserved.difference_update((source, b))
                if result is True:
                    placed.add(source)
                    occupied.update((a, b))
                    close_contacting_faces()
                else:
                    failures[agent].append([a, b])
            inbox[agent].append({"action": event["kind"], "pair": [a, b], "result": result})
            write("completed", **event, result=result)
    if modern:
        for agent, failures_count in enumerate(failures_in_row):
            if failures_count >= 3:
                write("suspension_ended", agent=agent, time=clock, reason="trial_end")
        for rid in list(table.requests):
            queue.close(rid, "closed", clock, "trial ended")
    if len(placed) == public["shards"]:
        reason = "solved"
    score = {
        "trial": seed + 1,
        "correct": len(placed) - len(public["anchors"]),
        "total": public["shards"] - len(public["anchors"]),
        "decisions": sum(turns),
        "work_seconds": round(work, 3),
        "elapsed_sim_seconds": round(clock, 3),
        "wall_seconds": round(time.monotonic() - start, 3),
        "stop": reason,
    }
    if moving:
        score["solve_seconds"] = round(solve_at, 6) if solve_at is not None else None
    write("final", **score)
    return score


def run(args):
    out = args.out
    scores = out / "scores.jsonl"
    if scores.exists():
        raise FileExistsError(scores)
    public = json.loads((out / "observations.json").read_text())
    deadline = time.monotonic() + min(args.seconds, 1800)
    with (
        np.load(args.asset / "puzzle.npz") as raw_geometry,
        subprocess.Popen(
            [sys.executable, __file__, "verify", str(args.private)],
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as verifier,
    ):
        geometry = {key: raw_geometry[key] for key in raw_geometry.files if key.endswith(("_V", "_pose"))}
        try:
            with ThreadPoolExecutor(max_workers=args.agents) as pool:
                for seed in range(10):
                    if time.monotonic() >= deadline - 2:
                        break
                    with (out / f"trial-{seed + 1:02}.jsonl").open("x") as log:
                        score = trial(
                            public,
                            geometry,
                            verifier,
                            args.host,
                            seed,
                            args.agents,
                            None,
                            pool,
                            log,
                            time.monotonic() + (deadline - time.monotonic()) / (10 - seed),
                        )
                    with scores.open("a") as stream:
                        print(json.dumps(score), file=stream)
                    print(json.dumps(score), flush=True)
        finally:
            verifier.stdin.close()


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("prepare")
    init.add_argument("asset", type=Path)
    init.add_argument("private", type=Path)
    init.add_argument("public", type=Path)
    server = commands.add_parser("verify")
    server.add_argument("private", type=Path)
    pilot = commands.add_parser("run")
    pilot.add_argument("out", type=Path)
    pilot.add_argument("private", type=Path)
    pilot.add_argument("--host", default="http://127.0.0.1:11435")
    pilot.add_argument("--asset", type=Path, default=Path("build/p30_h0_s1"))
    pilot.add_argument("--agents", type=int, choices=range(1, 5), default=3)
    pilot.add_argument("--seconds", type=float, default=1500)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.asset, args.private, args.public)
    elif args.command == "verify":
        verify(args.private)
    else:
        run(args)


if __name__ == "__main__":
    main()
