"""Re-execute paired trials from their saved choices, compare event streams and score states."""

import argparse
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import numpy as np

from scripts import logical_pilot as pilot
from scripts.audit_logical_trials import audit_trial


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def audit_opportunities(header, records, asset, public):
    """Post-trial aggregate of available true placements. Never used to construct an observation."""
    import networkx as nx

    adjacency = json.loads((asset / "siblings.json").read_text())
    pairs = {frozenset((f"{a}.{fa}", f"{b}.{fb}")) for a, fa, b, fb in adjacency}
    graph = nx.Graph()
    graph.add_nodes_from(range(public["shards"]))
    graph.add_edges_from((a, b) for a, fa, b, fb in adjacency)
    anchors = set(header["anchors"])
    reachable = set().union(*(nx.node_connected_component(graph, s) for s in anchors))
    if len(reachable) != public["shards"]:
        raise ValueError("some pieces are unreachable from the anchors")
    first = {}
    for r in records:
        if r["type"] == "decision":
            first.setdefault(r["agent"], r["observation"])
    legal, true = 0, 0
    for obs in first.values():
        exposed = [f for f, *_ in obs["on_vase"]]
        held = [f for f, *_ in obs["held"]]
        legal += len(held) * len(exposed)
        true += sum(frozenset((a, b)) in pairs for a in held for b in exposed)
    for r in records:
        if r["type"]=="completed" and r["kind"] in ("join","snap"):
            if r["result"] is not (frozenset(r["pair"]) in pairs):
                raise ValueError("placement verdict conflicts with private fracture map")
    tested = [r for r in records if r["type"] == "measurement"]
    return {
        "initial_legal_snaps": legal,
        "initial_correct_snap_options": true,
        "tested_sibling_measurements": sum(frozenset(r["pair"]) in pairs for r in tested),
    }


def audit_full_events(header, records):
    """Reconstruct ownership, poses, requests and resource locks independently of the scheduler."""
    from swarm.events import completed_actions
    from swarm.assembly_protocol import message_tokens, MESSAGE_LIMIT
    from swarm.full_actions import pose_list, pose_matrix
    from swarm.motion import duration

    completed_actions(header, records)
    current = (header.get("manifest") or {}).get("assembly_revision", 1) >= 2
    deliveries = {}
    owner = {int(s): a for s, a in header["ownership"].items()}
    poses = {int(s): p for s, p in header["poses"].items()}
    hands = dict(header["hands"])
    placed = set(header["anchors"])
    edges = {tuple(sorted(e)) for e in header["edges"]}
    locks, busy = set(), set()
    requests = {}
    counts = Counter()
    pending = {}
    for e in records:
        if e["type"] == "interrupted" and e["event_id"] in pending:
            action = pending.pop(e["event_id"])
            locks.difference_update(action["locks"])
            busy.difference_update(action["participants"])
        if e["type"] == "request_status" and e["status"] in ("withdrawn","stale","expired","closed"):
            requests.pop(e["request"], None)
        if e["type"] not in ("scheduled", "completed"):
            continue
        agent, kind = e["agent"], e["kind"]
        if kind == "message":
            if any(tuple(sorted((agent, n))) not in edges for n in e["recipients"]):
                raise ValueError("message delivered outside graph")
            if current:
                length = message_tokens(e["text"])
                if e["message_tokens"] != length or length > MESSAGE_LIMIT:
                    raise ValueError("message token limit or accounting mismatch")
                if "relay_of" in e and agent not in deliveries.get(e["relay_of"], []):
                    raise ValueError("forwarder did not receive the parent message")
                if e["type"] == "completed":
                    deliveries[e["event_id"]] = e["recipients"]
            continue
        if e["type"] == "scheduled":
            if locks.intersection(e["locks"]) or busy.intersection(e["participants"]):
                raise ValueError("overlapping reservation")
            pending[e["event_id"]] = e
            locks.update(e["locks"])
            busy.update(e["participants"])
            if kind in ("fit", "snap", "join", "request_compare"):
                source = int(e["pair"][0].split(".")[0])
                if source in placed or owner[source] != agent:
                    raise ValueError("actor does not hold the source")
            if "recipient" in e and tuple(sorted((agent, e["recipient"]))) not in edges:
                raise ValueError("request or transfer outside graph")
            if kind in ("give", "accept_transfer") and header["manifest"].get("handoff_revision") == 1:
                if (e["participants"] != [e["holder"]] or e.get("mover", agent) != e["holder"]
                        or tuple(sorted((e["holder"], e["receiver"]))) not in edges
                        or set(e["locks"]) != {e["shard"], *map(int, e["followers"])}):
                    raise ValueError("handoff must lock the carrier and group on a connected edge")
            if kind in ("accept_transfer", "accept_compare", "accept_collaboration", "decline"):
                if requests.pop(e["request"], None) != agent:
                    raise ValueError("request acted upon without consent of its recipient")
            continue
        pending.pop(e["event_id"])
        counts[kind] += 1
        locks.difference_update(e["locks"])
        busy.difference_update(e["participants"])
        if "request_kind" in e:
            requests[e["request"]] = e["recipient"]
        if "motion" not in e:
            continue
        motion = e["motion"]
        if not np.isclose(sum(s["duration"] for s in motion["segments"]), e["duration"]):
            raise ValueError("recorded motion duration disagrees with the action clock")
        if "pair" in e and kind in ("snap", "join") and header["fit_s"] is not None and motion["duration"] <= header["fit_s"]:
            raise ValueError("movement did not cost more time than a remote reading")
        source, mover = e["shard"], e.get("mover", agent)
        previous = poses[source]
        for seg in motion["segments"]:
            points = np.asarray(seg["points"])
            distance = np.linalg.norm(np.diff(points, axis=0), axis=1).sum()
            angle = 0.0
            if "rotation" in seg:
                from scipy.spatial.transform import Rotation

                a, b = Rotation.from_quat(seg["rotation"])
                angle = (a.inv() * b).magnitude()
                poses[source] = [*seg["points"][-1], *seg["rotation"][-1]]
            if duration(distance, angle) > seg["duration"] + 1e-6:
                raise ValueError("trajectory exceeded speed or acceleration limits")
        hands[str(mover)] = motion["end_hand"]
        members = {source}
        for member, relative in e.get("followers", {}).items():
            members.add(int(member))
            poses[int(member)] = pose_list(pose_matrix(poses[source]) @ relative)
        if kind in ("fit","accept_compare") or (kind in ("snap", "join") and e["result"] is False):
            if not np.allclose(pose_matrix(previous), pose_matrix(poses[source])):
                raise ValueError("failed test changed the piece's position or orientation")
        if kind == "snap" and e["result"] is True:
            placed.update(members)
        if kind in ("give", "accept_transfer"):
            for s in members:
                if owner[s] != e["holder"] or s in placed:
                    raise ValueError("attempted transfer of another agent's or locked vase shard")
                owner[s] = e["receiver"]
    if busy or locks or records[-1]["correct"] != len(placed) - len(header["anchors"]):
        raise ValueError("unfinished motion or score mismatch")
    state = [sorted(placed), owner, poses, hands, requests]
    return dict(counts), hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()


def verify_choice(row):
    """Replay the model's wire choice before trusting the decoded decision."""
    from swarm.action_contract import valid_command
    from swarm.assembly_protocol import reply_schema, rules_for
    from swarm.search_workspace import routed_schema, decode_routed
    obs = row["observation"]
    audit = row["reply"]["_audit"]
    request = audit["request"]
    raw = json.loads(audit["response"]["message"]["content"])
    schema = reply_schema(obs)
    routed = obs.get("capability_revision") != 2
    if routed:
        schema = routed_schema(obs, schema)
    elif request != pilot.decision_request(obs):
        raise ValueError("decision request differs from expected model, options or messages")
    wire = json.loads(request["messages"][1]["content"])
    if obs.get("messaging_revision") == 2:
        from swarm.messaging import expand_history
        wire["action_history"] = expand_history(wire["action_history"])
    if (schema != request["format"] or not valid_command(raw, schema)
            or request["messages"][0]["content"] != rules_for(obs)
            or wire != obs):
        raise ValueError("model-facing schema, prompt or reply differs")
    command = decode_routed(raw, obs) if routed else raw
    if command != {k:v for k,v in row["reply"].items() if k!="_audit"}:
        raise ValueError("decoded command differs from model reply")


def replay(log, asset, public, notes, previous_header, *, boundary_cache=None):
    original = rows(log)
    header = original[0]
    meta = header["manifest"]
    if meta.get("scheduler_revision") == 2:
        from scripts.team_audit import verify_provenance
        verify_provenance(log, original, asset, public, notes)
    if previous_header:
        for k in ("ownership", "anchors", "hands", "poses", "edges"):
            if header[k] != previous_header[k]:
                raise ValueError(f"unmatched initial state: {k}")
    choices = [deque() for _ in notes]
    attempts = Counter()
    nominations = {}
    unique = set()
    fit_counts, snap_counts = [], []
    presented_requests = set()
    unresolved = Counter()
    placed = set(header["anchors"])
    occupied = set()
    motions = []
    digest = hashlib.sha256()
    for row in original:
        if row["type"] == "decision":
            agent = row["agent"]
            observation = row["observation"]
            expected_fields = {
                "agent",
                "neighbours",
                "simulated_seconds",
                "held",
                "on_vase",
                "own_fit_readings",
                "own_failed_snaps",
                "recent_events",
                "strategy",
            }
            from scripts.network_study import CONTROLS
            scripted = meta.get("policy") in CONTROLS
            if meta.get("motion_revision",1) >= 3:
                expected_fields.update(("collaboration","iteration","memory_condition"))
                if meta.get("request_revision",1)>=2: expected_fields.add("outgoing_requests")
                if meta.get("assembly_revision",1)>=2: expected_fields.update(("group_size","outline_handedness"))
                packet=row["reply"].get("_audit",{}).get("request",{})
                from swarm.solo_turn import model_view
                if not scripted and (json.loads(packet["messages"][-1]["content"]) != model_view(observation) or "tools" in packet):
                    raise ValueError("model-facing packet differs from the audited sandbox observation")
            if meta.get("decision_revision") == 2:
                expected_fields.add("decision_revision")
            if "brief_revision" in meta:
                expected_fields.update(("brief_revision", "team_progress", "latest_result"))
            if meta.get("show_budget") or (meta.get("full_actions") and meta.get("decision_budget") is not None):
                expected_fields.update(["turns_including_this_one", "scoring"])
            if meta.get("full_actions"):
                expected_fields.add("scoring")
                expected_fields.update(
                    ["actions", "neighbour_faces", "bench_groups", "seams", "requests", "note"]
                )
                if meta.get("inventory_visibility") == "communicated":
                    expected_fields.remove("neighbour_faces")
                    expected_fields.add("inventory_reports")
                if meta.get("scheduler_revision") == 2:
                    expected_fields.update(("capability_revision","communication","fit_noise","request_lifetime_s",
                                            "search_assistance","model_seed","peer_readings"))
                    if meta.get("handoff_revision") == 1:
                        expected_fields.add("handoff_revision")
                    if meta.get("interface_revision") == 3:
                        expected_fields.add("interface_revision")
                        if meta.get("proposal_limit") is not None:
                            expected_fields.add("team_proposals_remaining")
                    if meta.get("messaging_revision") == 2:
                        expected_fields.update(("messaging_revision", "earlier_messages"))
                    if meta["search_assistance"] == "optional":
                        expected_fields.add("page")
                    if meta.get("verified_memory"):
                        expected_fields.add("verified_memory")
                if meta.get("verified_memory") and meta.get("search_assistance") != "off":
                    from swarm.search_workspace import worksheet
                    if observation["worksheet"] != worksheet(observation):
                        raise ValueError("worksheet differs from the player's public evidence and plan")
                    expected_fields.update(("verified_memory","worksheet"))
                if meta.get("combined_solo_turn"):
                    expected_fields.update(("combined_solo_turn", "loose_count", "anchor_count", "attached_now",
                                            "decision_window_s", "price_sheet"))
                if meta.get("team_series_length"):
                    expected_fields.update(("team_series_length", "fit_noise"))
                if meta.get("verified_memory", 0) >= 8 and "wake_reason" in observation:
                    expected_fields.add("wake_reason")
                if meta.get("single_attempt"):
                    expected_fields.update(("single_attempt","fit_noise"))
                if meta.get("solo_guidance_revision"):
                    expected_fields.add("solo_guidance_revision")
                if meta.get("cost_quote_revision") and not meta.get("solo_manual_revision"):
                    expected_fields.add("cost_quote_revision")
                if meta.get("action_contract_revision"):
                    expected_fields.add("action_contract_revision")
                if meta.get("inspection_action"):
                    expected_fields.add("inspection_action")
                if meta.get("inspection_intent"):
                    expected_fields.add("inspection_intent")
                if meta.get("action_history_revision"):
                    expected_fields.add("action_history")
                if meta.get("solo_manual_revision") in (1, 2, 3, 4):
                    expected_fields.update(("solo_manual_revision", "your_turn"))
                if meta.get("solo_diagnostic"):
                    expected_fields.add("solo_diagnostic")
                    verbs = {meta.get("inspection_action", "fit"), "snap", "join", "split", "check"}
                    if meta.get("decision_revision") == 2:
                        from swarm.assembly_protocol import reply_schema
                        verbs = {b["properties"]["action"]["const"] for b in reply_schema(observation)["anyOf"]}
                    if set(observation["actions"]) != verbs or observation["neighbours"]:
                        raise ValueError("unexpected solo action or neighbour")
                elif meta.get("scheduler_revision") == 2:
                    from swarm.assembly_protocol import reply_schema
                    verbs = {b["properties"]["action"]["const"] for b in reply_schema(observation)["anyOf"]}
                    if not verbs or set(observation["actions"]) != verbs:
                        raise ValueError("action list differs from capabilities")
                elif "wait" in observation["actions"] or not {
                    meta.get("inspection_action", "fit"),
                    "snap",
                    "request_compare",
                    "accept_compare",
                    "request_give",
                    "request_receive",
                    "accept_transfer",
                    "give",
                    "message",
                } <= set(observation["actions"]):
                    raise ValueError("incomplete action vocabulary")
                presented_requests.update(q["request"] for q in observation["requests"])
                attempts["turns_with_incoming_requests"] += bool(observation["requests"])
                held = [f for f, _, _ in observation["held"]]
                free = set(held).difference(f for pair in observation["seams"] for f in pair)
                by_shard = Counter(f.split(".")[0] for f in held)
                on_vase = len(observation["on_vase"])
                snap_counts.append(len(free) * on_vase)
                fit_counts.append(len(held) * (on_vase + len(held)) - sum(n * n for n in by_shard.values()))
                if scripted:
                    from scripts.network_study import selector
                    expected = selector(meta["policy"],meta["model_seed"])(None,observation,0)
                    if expected != row["reply"]:
                        raise ValueError("scripted policy choice differs")
                elif meta.get("verified_memory", 0) >= 8 and not meta.get("solo_diagnostic"):
                    verify_choice(row)
                wire = row["reply"].get("_audit", {})
                window = wire.get("request", {}).get("options", {}).get("num_ctx", 8192)
                if wire.get("response", {}).get("prompt_eval_count", 0) >= window:
                    raise ValueError("context filled to its configured limit; omission cannot be ruled out")
            if set(observation) != expected_fields:
                raise ValueError("unexpected field in the agent observation")
            if observation["strategy"] != notes[agent]:
                raise ValueError("strategy reset or carryover mismatch")
            for inventory in (observation["held"], observation["on_vase"]):
                ids = [tuple(map(int, face.split("."))) for face, area, perimeter in inventory]
                if ids != sorted(set(ids)):
                    raise ValueError("inventory order depended on something other than the face ID")
            reply = row["reply"]
            nominations[agent] = (reply.get("action"), [reply.get("source"), reply.get("target")])
            attempts["decisions"] += 1
            choices[agent].append(row)
        elif row["type"] == "model_error":
            choices[row["agent"]].append(row)
            attempts["model_errors"] += 1
        elif row["type"] == "scheduled" and row["kind"] in ("fit", "snap"):
            if nominations.pop(row["agent"], None) != (row.get("agent_action", row["kind"]), row["pair"]):
                raise ValueError("action or operands differ from the agent's own reply")
        elif row["type"] == "completed" and row["kind"] == "wait":
            attempts["waits"] += 1
        elif row["type"] == "rejected":
            attempts["rejected"] += 1
        elif row["type"] == "measurement":
            attempts["fits"] += 1
            unique.add((row["agent"], *sorted(row["pair"])))
            attempts["crossings"] += row["crossed_threshold"]
            if abs(row["noisy"] - row["clean"]) > header["fit_noise"] + 0.0001:
                raise ValueError("measurement exceeded its noise bound")
        elif row["type"] == "completed" and row["kind"] == "snap":
            a, b = row["pair"]
            source, target = (int(f.split(".")[0]) for f in (a, b))
            if source in placed or target not in placed or b in occupied:
                raise ValueError("illegal placement")
            attempts["snaps"] += 1
            if row["result"]:
                members = {source, *map(int, row.get("followers", {}))}
                if members & placed:
                    raise ValueError("bench group contains an already placed shard")
                placed.update(members)
                occupied.update([a, b])
                attempts["wrong_attempts_later_corrected"] += unresolved.pop(source, 0)
            else:
                attempts["wrong"] += 1
                unresolved[source] += 1
                motion = row["motion"]
                if motion["end_hand"] != motion["segments"][1]["points"][0]:
                    raise ValueError("failed snap did not return shard to its original position")
                attempts["returned"] += 1
            motions.append((row["agent"], source, row["motion"]["end_hand"]))

    def recorded(host, observation, timeout):
        old = choices[observation["agent"]].popleft()
        if old["type"]=="model_error":
            if "attempt" in old:
                from swarm.model_calls import CallError
                raise CallError(old["error"], old["attempt"])
            raise OSError(old["error"])
        if old["observation"] != observation:
            raise ValueError("observations diverged during replay")
        return old["reply"]

    approvals = deque(r for r in original if r["type"] == "cost_review" and not r["reply"].get("from_decision"))

    def recorded_approval(host, body):
        saved = approvals.popleft()["reply"]
        if "_audit" in saved and saved["_audit"]["request"] != body:
            raise ValueError("replayed cost review prompt differs")
        return saved

    predictions = deque(r for r in original if r["type"] == "prediction" and not r["reply"].get("from_decision"))

    def recorded_prediction(host, body):
        saved = predictions.popleft()["reply"]
        if "_audit" in saved and saved["_audit"]["request"] != body:
            raise ValueError("replayed prediction prompt differs")
        return saved

    detailed_digest = None
    if meta.get("full_actions"):
        coverage, detailed_digest = audit_full_events(header, original)
        attempts.update({"completed_" + k: v for k, v in coverage.items()})
        attempts.update(audit_opportunities(header, original, asset, public))
    output = io.StringIO()
    with np.load(asset / "puzzle.npz") as z:
        geo = {k: z[k] for k in z.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
    with subprocess.Popen(
        [sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as verifier:
        try:
            with patch.object(pilot, "ask", recorded), patch.object(pilot, "review_quote", recorded_approval), patch.object(pilot, "predict_attachments", recorded_prediction), ThreadPoolExecutor(len(notes)) as pool:
                pilot.trial(
                    public,
                    geo,
                    verifier,
                    "",
                    meta["iteration"] - 1,
                    len(notes),
                    meta["decision_budget"],
                    pool,
                    output,
                    float("inf"),
                    strategies=notes,
                    boundary_cache=boundary_cache if meta.get("private_hashes") else None,
                    manifest=meta,
                    sample_turns=meta.get("proposal_limit", original[-1]["decisions"]
                                          if original[-1]["stop"] == "sample_complete" else None),
                    replay_discarded=any(r.get("discarded_epoch") for r in original if r["type"]=="admission_closed"),
                    replay_unadmitted=next((r.get("unadmitted", []) for r in original if r["type"]=="admission_closed"), []),
                    replay_wall_time=next((r["time"] for r in original if r["type"] == "admission_closed"), None),
                    replay_wall_stop=next((r["decisions"] for r in original if r["type"]=="admission_closed"), None),
                )
        finally:
            verifier.stdin.close()
    repeated = list(map(json.loads, output.getvalue().splitlines()))
    for replayed in (original, repeated):
        replayed[-1].pop("wall_seconds")
    if original != repeated or any(choices) or approvals or predictions:
        raise ValueError(f"replay diverged: {log}")
    digest.update(json.dumps([sorted(placed), sorted(occupied), motions], sort_keys=True).encode())
    attempts["distinct_fit_readings"] = len(unique)
    if fit_counts:
        attempts["requests_presented_to_recipient"] = len(presented_requests)
        attempts["addressable_fit_pairs_across_turns"] = sum(fit_counts)
        attempts["addressable_snap_pairs_across_turns"] = sum(snap_counts)
    _, unfinished = audit_trial(log)
    if unfinished:
        raise ValueError("scheduled operations still outstanding")
    return header, dict(attempts), detailed_digest or digest.hexdigest()


def main(root, private):
    report = {}
    headers = {}
    for arm in ("strategy", "no-memory"):
        with (root / arm / "trial-01.jsonl").open() as first_log:
            notes = [""] * json.loads(next(first_log))["agents"]
        notebooks = [f"# Vase repair skill · agent {a}\n" for a in range(len(notes))]
        trials = []
        for index in range(1, 11):
            log = root / arm / f"trial-{index:02}.jsonl"
            public_file = root / f"observations-{index:02}.json"
            current = notes
            pre_log = log.parent / f"before-{index:02}.json"
            if pre_log.exists():
                summaries = json.loads(pre_log.read_text())
                if [entry["agent"] for entry in summaries] != list(range(len(notes))):
                    raise ValueError("missing pre-trial strategy summary")
                for a, r in enumerate(summaries):
                    feedback = json.loads(r["request"]["messages"][1]["content"])
                    if feedback["your_prior_summary"] != notes[a] or not r["strategy"].strip():
                        raise ValueError("incorrect pre-trial memory")
                current = [r["strategy"] for r in summaries]
                post = json.loads((log.parent / f"strategy-{index:02}.json").read_text())
                for a, r in enumerate(post):
                    feedback = json.loads(r["request"]["messages"][1]["content"])
                    if feedback["your_prior_summary"] != current[a] or not r["strategy"].strip():
                        raise ValueError("incorrect post-trial summary")
            h, counts, digest = replay(
                log,
                private / f"fracture-{index:02}",
                json.loads(public_file.read_text()),
                current,
                headers.get(index),
            )
            if hashlib.sha256(public_file.read_bytes()).hexdigest() != h["manifest"]["digest"]:
                raise ValueError("asset mismatch")
            headers[index] = h
            if h["manifest"].get("assembly_revision", 1) >= 2:
                from swarm.skill_notes import skill_entry, skill_path
                for a, r in enumerate(post):
                    notebooks[a] += skill_entry(index, current[a], r["strategy"])
                    if index == 10 and notebooks[a] != skill_path(log.parent, a).read_text():
                        raise ValueError("agent skill file differs from recorded strategy packets")
                if arm == "strategy":
                    notes = notebooks.copy()
            elif arm == "strategy":
                notes = [
                    r["strategy"] for r in json.loads((log.parent / f"strategy-{index:02}.json").read_text())
                ]
            files = [log, log.parent / f"strategy-{index:02}.json"]
            if pre_log.exists():
                files.append(pre_log)
            checksums = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
            trials.append({"iteration": index, "counts": counts, "terminal_digest": digest,
                           "initial_state_sha256": hashlib.sha256(json.dumps(
                               {k:h[k] for k in ("ownership","edges","anchors","hands","poses")},
                               sort_keys=True).encode()).hexdigest(), "log_sha256":checksums})
        report[arm] = trials
        total = Counter()
        for r in trials:
            total.update(r["counts"])
        print(arm, total, flush=True)
    (root / "paired-replay.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("private", type=Path)
    opts = parser.parse_args()
    main(opts.root, opts.private)
