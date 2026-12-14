"""Post-run cross-checks of motion, private outcomes, scores and metered model usage."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from scripts.check_paired_trials import audit_full_events, rows
from swarm.assembly_protocol import rules_for, reply_schema
from swarm.solo_turn import model_view, priced_schema
from swarm.full_actions import TableActions, pose_matrix


def motion_audit(records, public, geometry, siblings):
    header = records[0]
    placed = set(header["anchors"])
    owner = {int(k): v for k, v in header["ownership"].items()}
    poses = {int(k): v for k, v in header["poses"].items()}
    hands = {int(k): v for k, v in header["hands"].items()}
    table = TableActions(owner, placed, geometry, public["faces"], poses, hands, {a: [] for a in hands})
    table.visible_placement = header.get("manifest", {}).get("movement_revision",3) >= 4
    counts = Counter()
    comparisons, wrong, corrected = [], [], []
    uncorrected = {}
    solved_at = None
    lowest_inspection_vertex = None
    choices = {}
    pending_requests = {}

    for e in records:
        entry, kind = e["type"], e.get("kind")
        if entry == "decision":
            choices[e["agent"]] = e["reply"]
        if entry not in ("scheduled", "completed"):
            continue
        if "motion" in e:
            motion, shard = e["motion"], e["shard"]
            actor = e.get("mover", e["agent"])
        if entry == "scheduled":
            if "motion" in e:
                for member, relative in e.get("followers", {}).items():
                    expected = np.linalg.inv(pose_matrix(poses[shard])) @ pose_matrix(poses[int(member)])
                    if not np.allclose(relative, expected):
                        raise ValueError("motion would change the relative pose of a joined shard")
                first = motion["segments"][0]["points"][0]
                if not np.allclose(first, hands[actor]):
                    raise ValueError("hand teleported before a recorded movement")
            if kind == "accept_compare":
                q = pending_requests[e["request"]]
                chosen = choices[e["agent"]]
                target = q["pair"][1] if len(q["pair"]) == 2 else chosen.get("target")
                if chosen.get("request") != q["request"] or e["pair"] != [q["pair"][0], target]:
                    raise ValueError("helper measured a pair different from the actors' choices")
            if kind in ("fit", "accept_compare"):
                a, b = e["pair"]
                target = int(b.split(".")[0])
                if "motion" not in e or motion["carry_m"] <= 0 or not e["locks"]:
                    raise ValueError("comparison lacks physical motion or exclusion")
                # Sample clearance throughout each rotating leg, including rigid followers.
                source_inverse = np.linalg.inv(pose_matrix(poses[shard]))
                points = []
                for member in table.group(shard):
                    rel = source_inverse @ pose_matrix(poses[member])
                    points.extend(geometry[f"s{member}_V"] @ rel[:3, :3].T + rel[:3, 3])
                for leg in motion["segments"]:
                    if "rotation" not in leg:
                        continue
                    start, end = Rotation.from_quat(leg["rotation"])
                    delta = (start.inv() * end).as_rotvec()
                    p0, p1 = np.array(leg["points"])
                    for progress in np.linspace(0, 1, 9):
                        orientation = start * Rotation.from_rotvec(progress * delta)
                        height = float(
                            orientation.apply(points)[:, 2].min() + ((1 - progress) * p0 + progress * p1)[2]
                        )
                        if lowest_inspection_vertex is None or height < lowest_inspection_vertex:
                            lowest_inspection_vertex = height
                        if height < -1e-6:
                            raise ValueError("inspection path intersects the table at a sampled pose")
                if target in placed:
                    exact = frozenset((a, b)) in siblings
                    alternative = table.placement(a, b, actor, exact, False)["motion"]["duration"]
                    if motion["duration"] >= alternative:
                        raise ValueError(
                            "comparison as expensive as placing the same pair from the same pose"
                        )
                    comparisons.append([motion["duration"], alternative])
            continue
        counts[kind] += 1
        if "request_kind" in e:
            pending_requests[e["request"]] = e
        if kind in ("snap", "join") and e["result"] != (frozenset(e["pair"]) in siblings):
            raise ValueError("wrong private verdict for the tested pair")
        if "motion" not in e:
            continue
        prior = pose_matrix(poses[shard])
        table.settle({**e, "agent": actor})
        if kind in ("fit", "accept_compare") or (kind in ("snap", "join") and not e["result"]):
            if not np.allclose(pose_matrix(poses[shard]), prior):
                raise ValueError("a test changed the pose after the piece was returned")
            counts[
                "verified_comparison_returns"
                if kind in ("fit", "accept_compare")
                else "verified_wrong_returns"
            ] += 1
        if kind in ("join", "snap") and not e["result"]:
            counts[f"wrong_{kind}_pose_returns"] += 1
        if kind == "snap":
            if e["result"]:
                members = table.group(shard)
                placed.update(members)
                for member in members:
                    corrected.extend(uncorrected.pop(member, []))
                if len(placed) == public["shards"]:
                    solved_at = e["end"]
            else:
                record = {"agent": e["agent"], "pair": e["pair"], "sim_seconds": e["end"]}
                wrong.append(record)
                uncorrected.setdefault(shard, []).append(record)
        if kind == "join" and e["result"]:
            x, y = (int(f.split(".")[0]) for f in e["pair"])
            table.bonds.add_edge(x, y, pair=e["pair"])
        if kind == "split":
            table.bonds.remove_edges_from(list(table.bonds.edges(shard)))
        if kind in ("give", "accept_transfer"):
            for member in table.group(shard):
                owner[member] = e["receiver"]
    if (
        set(header["anchors"]).difference(placed)
        or len(placed) - len(header["anchors"]) != records[-1]["correct"]
    ):
        raise ValueError("independent reconstruction disagrees with score")
    if (None if solved_at is None else round(solved_at, 6)) != records[-1]["solve_seconds"]:
        raise ValueError("primary endpoint differs from time of the last successful placement")
    return {
        "counts": dict(counts),
        "wrong_snaps": wrong,
        "wrong_attempts_on_later_placed_shards": len(corrected),
        "paired_comparison_snap_seconds": comparisons,
        "solve_seconds": solved_at,
        "lowest_sampled_inspection_vertex_m": lowest_inspection_vertex,
    }


def verify_calls(records, plans, reflections, score, previous_total, recovery_attempts=()):
    usage = Counter()
    if (records[0].get("manifest") or {}).get("pre_action_prediction"):
        usage.update(prediction_input=0, prediction_output=0)
    if records[0].get("manifest", {}).get("verified_memory"):
        from swarm.verified_memory import verify_packet
        for agent in range(records[0]["agents"]):
            from swarm.team import player_goal
            goal = player_goal(records[0],agent)
            verify_packet(plans[agent], [], agent, {}, "before", goal)
            feedback = json.loads(reflections[agent]["request"]["messages"][1]["content"])
            if feedback["your_prior_summary"] != plans[agent]["strategy"]:
                raise ValueError("reflection received a different plan")
            verify_packet(reflections[agent], records, agent, score, "after", goal)
    decisions = []
    for r in records:
        if r["type"] == "prediction" and "_audit" in r["reply"]:
            packet = r["reply"]["_audit"]["response"]
            usage["prediction_input"] += packet["prompt_eval_count"]
            usage["prediction_output"] += packet["eval_count"]
        if r["type"] == "cost_review" and "_audit" in r["reply"]:
            packet = r["reply"]["_audit"]
            if (json.loads(packet["request"]["messages"][1]["content"])["cost_quote"] != r["quote"]
                    or json.loads(packet["response"]["message"]["content"]).get("execute") is not r["approved"]):
                raise ValueError("recorded cost approval differs from the model exchange")
            decisions.append(packet)
        if r["type"] != "decision":
            continue
        packet = r["reply"]["_audit"]
        req = packet["request"]
        obs = json.loads(req["messages"][1]["content"])
        expected_schema = reply_schema(r["observation"])
        if obs.get("combined_solo_turn"):
            expected_schema = priced_schema(r["observation"], expected_schema)
        version = obs.get("verified_memory", 0)
        if obs.get("capability_revision") == 2:
            from scripts.check_paired_trials import verify_choice
            verify_choice(r)
        elif version >= 2:
            from swarm.search_workspace import choice_schema, decode_choice, routed_schema, decode_routed
            from swarm.action_contract import valid_command
            expected_schema = (routed_schema if version >= 3 else choice_schema)(r["observation"], expected_schema)
            wire = json.loads(packet["response"]["message"]["content"])
            command = (decode_routed if version >= 3 else decode_choice)(wire, r["observation"])
            if not valid_command(wire, expected_schema) or command != {k:v for k,v in r["reply"].items() if k!="_audit"}:
                raise ValueError("submitted command differs from what the model actually selected")
        if (
            obs != model_view(r["observation"])
            or req["messages"][0]["content"] != rules_for(obs)
            or req["format"] != expected_schema
            or "tools" in req
        ):
            raise ValueError("unexpected model-facing instructions, schema, observation or tools")
        decisions.append(packet)
    decisions.extend(r.get("attempt", {}) for r in records if r["type"] == "model_error")
    decisions.extend(attempt for r in records if r["type"] == "admission_closed" for attempt in r.get("unadmitted", []))
    reflections = [audit for r in reflections for audit in [*r.get("previous_attempts", []), r]]
    decisions.extend(a for a in recovery_attempts if a["phase"] == "decision")
    reflections.extend(a for a in recovery_attempts if a["phase"] == "reflection")
    unknown = 0
    for phase, packets in (("decision", decisions), ("planning", plans), ("reflection", reflections)):
        for audit in packets:
            response = audit.get("response", {})
            unknown += any(response.get(k) is None for k in ("prompt_eval_count","eval_count"))
            usage[phase + "_input"] += response.get("prompt_eval_count") or 0
            usage[phase + "_output"] += response.get("eval_count") or 0
    if unknown != score.get("calls_with_unknown_usage", 0):
        raise ValueError("missing calls in usage ledger")
    total = sum(usage.values())
    if (
        dict(usage) != score["tokens"]
        or total != score["total_tokens"]
        or previous_total + total != score["cumulative_tokens"]
    ):
        raise ValueError("per-phase or cumulative token ledger differs from original Ollama responses")
    scored = (records[0].get("manifest") or {}).get("single_attempt", False) or score["trial"] == 10
    if (records[0].get("manifest") or {}).get("solo_manual_revision") in (1, 2, 3, 4):
        scored = score["trial"] == 5
    if records[0].get("manifest", {}).get("team_series_length"):
        scored = score["trial"] == records[0]["manifest"]["team_series_length"]
    meta = records[0].get("manifest") or {}
    if meta.get("workbench_horizon_s"):
        # Workbench compute_seconds includes postgame reflection and recovery.
        outside_budget = (score["elapsed_sim_seconds"] > meta["workbench_horizon_s"] or
                          score["stop"] == "wall_deadline" and not any(e["type"] == "admission_closed" for e in records))
    else:
        outside_budget = score["compute_seconds"] > 600
    if outside_budget or score["scored"] != scored:
        raise ValueError("compute limit or scoring designation violated")


def main(root, private):
    report = {}
    for condition in ("strategy", "no-memory"):
        directory = root / condition
        results = []
        scores = rows(directory / "scores.jsonl")
        previous = 0
        for score in scores:
            label = f"{score['trial']:02}"
            records = rows(directory / f"trial-{label}.jsonl")
            verify_calls(
                records,
                *[
                    json.loads((directory / f"{phase}-{label}.json").read_text())
                    for phase in ("before", "strategy")
                ],
                score,
                previous,
            )
            previous = score["cumulative_tokens"]
            results.append(check_motion(root, private, label, records))
        report[condition] = results
    if (root / "feasibility/baseline-10.jsonl.gz").exists():
        with gzip.open(root / "feasibility/baseline-10.jsonl.gz", "rt") as f:
            records = list(map(json.loads, f))
        report["scripted_feasibility"] = check_motion(root, private, "10", records)
    (root / "assembly-audit.json").write_text(json.dumps(report, indent=1) + "\n")


def check_motion(root, private, label, records):
    asset = private / f"fracture-{label}"
    public = json.loads((root / f"observations-{label}.json").read_text())
    adjacency = json.loads((asset / "siblings.json").read_text())
    siblings = {frozenset((f"{a}.{i}", f"{b}.{j}")) for a, i, b, j in adjacency}
    with np.load(asset / "puzzle.npz") as data:
        geometry = {k: data[k] for k in data if k.endswith(("_V", "_pose"))}
    _, state = audit_full_events(records[0], records)
    return {"trial": int(label), "state_digest": state, **motion_audit(records, public, geometry, siblings)}


def reset_costs(root, private):
    """Offline calibration of every available held-to-vase pair from the matched starting poses."""
    from swarm.motion import inspection_motion, snap_motion

    results = []
    for log in sorted((root / "strategy").glob("trial-*.jsonl")):
        records = rows(log)
        h = records[0]
        label = f"{h['trial']:02}"
        asset = private / f"fracture-{label}"
        public = json.loads((root / f"observations-{label}.json").read_text())
        adj = json.loads((asset / "siblings.json").read_text())
        siblings = {frozenset((f"{a}.{i}", f"{b}.{j}")) for a, i, b, j in adj}
        initial = {}
        for r in records:
            if r["type"] == "decision" and r["time"] == 0:
                initial.setdefault(r["agent"], r["observation"])
        if len(initial) != h["agents"]:
            raise ValueError("missing opening snapshot")
        poses = {int(k): v for k, v in h["poses"].items()}
        timings = []
        with np.load(asset / "puzzle.npz") as data:
            geo = {k: data[k] for k in data if k.endswith(("_V", "_pose"))}
        for agent, view in initial.items():
            hand = h["hands"][str(agent)]
            for a, *_ in view["held"]:
                source = int(a.split(".")[0])
                for b, *_ in view["on_vase"]:
                    exact = frozenset((a, b)) in siblings
                    visual = inspection_motion(poses, geo, public["faces"], hand, a, b, [source], True)[
                        "duration"
                    ]
                    test = snap_motion(geo, public["faces"], [a, b], poses, hand, exact, 0.2)["duration"]
                    timings.append([visual, test])
        values = np.asarray(timings)
        ratio = values[:, 0] / values[:, 1]
        if np.any(ratio >= 1):
            raise ValueError("inspection cost exceeds exact placement cost at reset")
        results.append(
            dict(
                trial=h["trial"],
                pairs=len(values),
                median_comparison_s=float(np.median(values[:, 0])),
                median_snap_s=float(np.median(values[:, 1])),
                max_ratio=float(max(ratio)),
                min_saving_s=float(min(values[:, 1] - values[:, 0])),
            )
        )
    (root / "reset-costs.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--reset-costs", action="store_true", help="calibrate all initial pair costs instead")
    args = parser.parse_args()
    if args.reset_costs:
        reset_costs(args.root, args.private)
    else:
        main(args.root, args.private)
