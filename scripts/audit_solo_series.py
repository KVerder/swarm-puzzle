"""Verify a solo series and distinguish measured behaviour from the agent's self-report."""
import argparse
from collections import Counter
from difflib import SequenceMatcher
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path
import shutil
import tarfile

import numpy as np
from scipy.spatial.transform import Rotation

from swarm.motion import aligned_face_pose, placed_pose

from scripts.audit_assembly import check_motion, verify_calls
from scripts.audit_discovery import snap_evidence
from scripts.check_paired_trials import replay, rows
from swarm.skill_notes import skill_entry
from swarm.solo_turn import decode_reply, sheet_prices


def examine(events):
    commands = []
    distinct = set()
    prior_reads = []
    snap_history = []
    notes = []
    decision_views = []
    counts = Counter()
    exact_retries = 0
    first_bench_to_vase = None
    for event in events:
        if event["type"] != "decision":
            continue
        obs, selected = event["observation"], event["reply"]
        packet = selected["_audit"]
        raw = json.loads(packet["response"]["message"]["content"])
        version = obs.get("verified_memory", 0)
        if version >= 2:
            from swarm.search_workspace import decode_choice, decode_routed
            raw = (decode_routed if version >= 3 else decode_choice)(raw, obs)
        elif obs.get("combined_solo_turn"):
            raw = decode_reply(raw)
        if raw != {k: v for k, v in selected.items() if k != "_audit"}:
            raise ValueError("raw model reply and parsed decision differ")
        decision_views.append(hashlib.sha256(json.dumps(
            {k: v for k, v in obs.items() if k != "simulated_seconds"}, sort_keys=True
        ).encode()).hexdigest())
        action = raw.get("action")
        pair = (raw.get("source"), raw.get("target"))
        commands.append((action, *pair))
        counts[action] += 1
        if raw.get("note"):
            notes.append(raw["note"])
        known = {frozenset((a, b)): v for a, b, v in obs["own_fit_readings"]}
        if first_bench_to_vase is None and action in {"fit", "inspect_edges", "snap"}:
            ranked = sorted((abs(math.log(max(.001, a) / max(.001, b)))
                             + abs(math.log(max(.001, p) / max(.001, q))), left, right)
                            for left, a, p in obs["held"] for right, b, q in obs["on_vase"])
            rank = next((i for i, (_, left, right) in enumerate(ranked, 1) if (left, right) == pair), None)
            if rank is not None:
                first_bench_to_vase = dict(pair=pair, public_size_mismatch_rank=rank,
                                           pairs=len(ranked), first_held=obs["held"][0][0],
                                           first_vase=obs["on_vase"][0][0])
        if action in ("fit", "inspect_edges"):
            distinct.add(frozenset(pair))
            if frozenset(pair) in known:
                prior_reads.append(known[frozenset(pair)])
        if action == "snap":
            exact_retries += list(pair) in obs["own_failed_snaps"]
            snap_history.append({"pair": pair, "own_previous_reading": known.get(frozenset(pair))})
    return dict(actions=counts, first_bench_to_vase=first_bench_to_vase,
                snap_retries_after_visible_exact_failure=exact_retries, distinct_fit_pairs_chosen=len(distinct),
                fits_chosen_with_known_reading=len(prior_reads),
                choices_with_note=len(notes), distinct_notes=len(set(notes)),
                unique_last_50_observations_excluding_clock=len(set(decision_views[-50:])),
                longest_identical_command_streak=max((sum(1 for _ in g) for _, g in groupby(commands)), default=0),
                most_frequent_commands=Counter(commands).most_common(4),
                snap_choices=snap_history)


def explore_pieces(events):
    """Count executed inspections and snaps by physical shard, separately from face addresses."""
    choices = {e["decision_id"]: e["observation"] for e in events if e["type"] == "decision"}
    source_shards, target_shards, pairs, tested = Counter(), set(), set(), set()
    snap_attempts = []
    inspections = on_vase = 0
    by_location = {"bench": [], "vase": []}
    for event in events:
        if event["type"] != "completed" or event["kind"] not in ("fit", "snap"):
            continue
        source, target = event["pair"]
        obs = choices[event["decision_id"]]
        if event["kind"] == "fit":
            inspections += 1
            source_shards[int(source.split(".")[0])] += 1
            target_shards.add(int(target.split(".")[0]))
            pairs.add(tuple(sorted((source, target))))
            on_vase_now = any(row[0] == target for row in obs["on_vase"])
            on_vase += on_vase_now
            by_location["vase" if on_vase_now else "bench"].append(event["result"])
        else:
            pair = (source, target)
            previous = next((score for a,b,score in obs["own_fit_readings"] if {a,b} == set(pair)), None)
            snap_attempts.append({"decision_id": event["decision_id"], "pair": list(pair),
                                  "previous_reading": previous, "repeat_snap": pair in tested,
                                  "exact_match": event["result"]})
            tested.add(pair)
    return {"inspections": inspections, "distinct_inspected_face_pairs": len(pairs),
            "distinct_source_shards": len(source_shards), "source_shard_frequency": dict(source_shards),
            "distinct_target_shards": len(target_shards), "distinct_shards_either_side": len(source_shards.keys() | target_shards),
            "held_target_inspections": inspections - on_vase, "vase_target_inspections": on_vase,
            "readings_by_target": {where: {"max": max(values, default=None),
                                           "at_or_above_0_8": sum(v >= 0.8 for v in values)}
                                   for where, values in by_location.items()},
            "snap_attempts": snap_attempts}


def verify_history(events, planning, reflection, journal_path):
    """Expand each model-facing history and compare every turn to earlier raw events."""
    expected = []
    origins = {}
    events_by_id = {}
    checked = 0

    def compare(view):
        if "command_columns" in view:
            def unpack(values, columns):
                return {k:v for k,v in zip(columns, values, strict=True) if v is not None}
            records = [{"command": unpack(cmd, view["command_columns"]),
                        "events": [unpack(e, view["event_columns"]) for e in evs]}
                       for cmd, evs in view["records"]]
        else:
            records = view["records"]
        sequence = [records[i] for i, count in view["order"] for _ in range(count)]
        if len(sequence) != view["turns"] or len(sequence) != len(expected):
            raise ValueError("missing or extra turns in the private history")
        starts = dict(view["start_exceptions_s"])
        clock = 0.0
        for turn, (received, (start, command, outcomes)) in enumerate(zip(sequence, expected), 1):
            clock = starts.get(turn, clock)
            if clock != start or received != {"command": command, "events": outcomes}:
                raise ValueError(f"private history differs from observed turn {turn}")
            clock += max((e.get("duration", 0) for e in outcomes), default=0)
        return len(sequence)

    compare(planning["action_history"])
    for ev in events:
        kind = ev["type"]
        if kind in ("decision", "model_error"):
            packet = ev.get("reply", {}).get("_audit")
            if packet:
                seen = json.loads(packet["request"]["messages"][1]["content"])
                checked += compare(seen["action_history"])
            cmd = {k: v for k, v in ev.get("reply", {}).items() if k != "_audit"}
            outcomes = [] if packet else [{"status": "model_error", "reason": ev["error"]}]
            expected.append((ev["time"], cmd, outcomes))
            origins[ev["decision_id"]] = outcomes
            events_by_id[ev["decision_id"]] = ev["observation"]
        elif kind == "cost_review":
            reply = ev["reply"]
            if "_audit" in reply:
                reviewed = json.loads(reply["_audit"]["request"]["messages"][1]["content"])
                if reviewed["action_history"] != events_by_id[ev["decision_id"]]["action_history"]:
                    raise ValueError("cost decision omitted prior history")
            origins[ev["decision_id"]].append({"status": "approved" if ev["approved"] else "cancelled",
                                               "quoted_seconds": {k:v["seconds"] for k,v in ev["quote"].items()}})
        elif kind == "completed":
            public = {k: ev[k] for k in ("kind", "pair", "shard", "request", "recipients", "result", "duration") if k in ev}
            public["kind"] = ev.get("agent_action", ev["kind"])
            origins[ev["decision_id"]].append(ev.get("receipt", public))
        elif kind in ("message_rejected", "rejected"):
            error = {"status": kind, "reason": ev["reason"]}
            if "code" in ev:
                error.update(code=ev["code"], decision_id=ev["decision_id"])
            expected[-1][2].append(error)
    last_turn = compare(reflection["action_history"])
    journal_path.parent.mkdir(parents=True, exist_ok=True)
    with journal_path.open("w") as journal:
        for turn, (start, command, outcomes) in enumerate(expected, 1):
            journal.write(json.dumps(dict(turn=turn, start_s=start, command=command, events=outcomes)) + "\n")
    return {"prior_turns_verified_across_decisions": checked, "turns_verified_in_reflection": last_turn}


def verify_costs(events):
    """No physical movement before consent. The final receipt uses the applicable quoted price."""
    reviews, completed = {}, {}
    by_id = {e["decision_id"]: e for e in events if e["type"] == "decision"}
    for e in events:
        if e["type"] == "cost_review":
            identity = e["decision_id"]
            if identity in reviews or identity not in by_id:
                raise ValueError("unattributed or duplicate quote")
            reviews[identity] = e
            if e["reply"].get("from_decision"):
                decision = by_id[identity]
                command = decision["reply"]
                assert command["execute"] is e["approved"]
                shown = sheet_prices(decision["observation"]["price_sheet"], command)
                assert shown == [v["seconds"] for v in e["quote"].values()]
                raw = json.loads(command["_audit"]["response"]["message"]["content"])
                operand = raw["pair"] if "pair" in raw else raw["source"] if raw["action"] == "split" else raw["target"]
                price_token = operand.split("|prior_exact=false@")[0]
                assert list(map(float, price_token.split("|")[1:])) == shown
            if "_audit" in e["reply"]:
                view = json.loads(e["reply"]["_audit"]["request"]["messages"][1]["content"])
                proposed = {k:v for k,v in by_id[identity]["reply"].items() if k != "_audit"}
                fields = {"action_history","strategy","selected_command","cost_quote","decision"}
                obs = by_id[identity]["observation"]
                if obs.get("action_contract_revision") and proposed["action"] in ("fit", "inspect_edges"):
                    fields.add("prior_inspection")
                    readings = {frozenset((a,b)): v for a,b,v in obs["own_fit_readings"]}
                    previous = readings.get(frozenset((proposed["source"], proposed["target"])))
                    expected = ({"status": "unmeasured"} if previous is None else
                                {"status": "measured", "similarity_0_to_1": previous,
                                 "repeat_returns_same_reading": True})
                    if view.get("prior_inspection") != expected:
                        raise ValueError("inspection quote misreported previous evidence")
                if (set(view) != fields
                        or view["cost_quote"] != e["quote"] or view["selected_command"] != proposed):
                    raise ValueError("model did not receive the quote for its own command")
        if e["type"] == "scheduled" and not reviews.get(e["decision_id"], {}).get("approved"):
            raise ValueError("motion without a prior affirmative cost decision")
        if e["type"] == "completed":
            identity = e["decision_id"]
            prices = reviews[identity]["quote"]
            branch = "fixed" if "fixed" in prices else ("if_correct" if e["result"] else "if_wrong")
            if abs(e["duration"] - prices[branch]["seconds"]) > 1e-12:
                raise ValueError("paid duration differs from prior quote")
            completed[identity] = e
    if {k for k,v in reviews.items() if v["approved"]} != set(completed):
        raise ValueError("approved actions missing receipts")
    errors = sum("_audit" not in e["reply"] and not e["reply"].get("from_decision") for e in reviews.values())
    fit_pairs = [tuple(sorted(e["pair"])) for e in completed.values() if e["kind"] == "fit"]
    price_context = [e["reply"]["_audit"]["response"]["prompt_eval_count"] for e in reviews.values() if "_audit" in e["reply"]]
    return {"quotes":len(reviews), "approved":len(completed),
            "cancelled":len(reviews)-len(completed)-errors, "review_errors":errors,
            "distinct_paid_inspections":len(set(fit_pairs)), "repeat_paid_inspections":len(fit_pairs)-len(set(fit_pairs)),
            "peak_cost_review_input_tokens":max(price_context,default=0)}


def verify_predictions(events):
    """Check causal order and compare the pre-motion count with independent placement accounting."""
    approved, pending, scheduled = set(), {}, set()
    compared = []
    attached = 0
    combined = {e["decision_id"]:e["reply"] for e in events if e["type"] == "decision" and e["observation"].get("combined_solo_turn")}
    for e in events:
        kind = e["type"]
        identity = e.get("decision_id")
        if kind == "cost_review" and e["approved"]:
            approved.add(identity)
        elif kind == "prediction":
            if identity not in approved or identity in pending or e["attached_before"] != attached:
                raise ValueError("unexpected prediction or starting count")
            approved.remove(identity)
            prediction = e["reply"].get("attached_after")
            if "_audit" in e["reply"]:
                wire = e["reply"]["_audit"]
                question = json.loads(wire["request"]["messages"][-1]["content"])
                if (set(question) != {"attached_before", "cost_quote", "question"}
                        or question["attached_before"] != attached
                        or json.loads(wire["response"]["message"]["content"]).get("attached_after") != prediction
                        or type(prediction) is not int or prediction < 0):
                    raise ValueError("invalid pre-execution count or observer packet")
            if identity in combined and prediction != combined[identity]["attached_after"]:
                raise ValueError("prediction differs from original model decision")
            pending[identity] = prediction
        elif kind == "scheduled":
            if identity not in pending:
                raise ValueError("motion scheduled before observer prediction")
            scheduled.add(identity)
        elif kind == "completed":
            if identity not in scheduled:
                raise ValueError("receipt without predicted motion")
            scheduled.remove(identity)
            if e["kind"] == "snap" and e["result"] is True:
                attached += 1 + len(e.get("followers", {}))
            compared.append({"decision_id": identity, "command": e.get("agent_action", e["kind"]),
                             "predicted": pending.pop(identity), "actual": attached})
    if approved or pending or scheduled or attached != events[-1]["correct"]:
        raise ValueError("incomplete prediction or final count mismatch")
    return compared


def verify_mating_geometry(asset, faces):
    """Observer-only check of the public alignment used for conditional success prices."""
    pairs = json.loads((asset / "siblings.json").read_text())
    distance = angle = 0.0
    with np.load(asset / "puzzle.npz") as archive:
        geo = {k: archive[k] for k in archive.files if k.endswith(("_pose","_seg0","_seg1"))}
    contours = {k:v for k,v in geo.items() if not k.endswith("_pose")}
    for source, edge, target, mate in pairs:
        pair = [f"{source}.{edge}", f"{target}.{mate}"]
        predicted = aligned_face_pose(contours, faces, pair, placed_pose(geo, target))
        actual = placed_pose(geo, source)
        distance = max(distance, float(np.linalg.norm(np.subtract(actual[:3], predicted[:3]))))
        angle = max(angle, (Rotation.from_quat(actual[3:]).inv() * Rotation.from_quat(predicted[3:])).magnitude())
    if distance > 1e-5 or angle > 1e-4:
        raise ValueError("public contour alignment diverges from the mating pose")
    return {"physical_sibling_pairs_checked":len(pairs), "max_position_error_m":distance, "max_angle_error_rad":angle}


def run(root, private, dest):
    group = root / "model-games"
    manual = (group / "agent-README.md").read_text()
    digest = hashlib.sha256(manual.encode()).hexdigest()
    scores = rows(group / "scores.jsonl")
    ledger, previous_total, notebook = [], 0, ""
    previous_plan = None
    for score in scores:
        n = score["trial"]
        label = f"{n:02}"
        log = group / f"trial-{label}.jsonl"
        events = rows(log)
        header = events[0]
        plans = json.loads((group / f"before-{label}.json").read_text())
        after = json.loads((group / f"strategy-{label}.json").read_text())
        if len(plans) != 1 or header["agents"] != 1 or header["edges"]:
            raise ValueError("non-solo trial")
        planning = json.loads(plans[0]["request"]["messages"][-1]["content"])
        reflection = json.loads(after[0]["request"]["messages"][-1]["content"])
        if planning["your_prior_summary"] != notebook or planning["mechanics"] != manual or reflection["mechanics"] != manual:
            raise ValueError("unexpected instructions or notebook carryover")
        plan, reflection_text = plans[0]["strategy"], after[0]["strategy"]
        prior_words = previous_plan.lower().split() if previous_plan else []
        current_words = plan.lower().split()
        plan_similarity = round(SequenceMatcher(None, prior_words, current_words, autojunk=False).ratio(), 4) if prior_words else None
        previous_plan = plan
        if n == 1:
            notebook = "# Vase repair skill · agent 0\n"
        notebook += skill_entry(n, plan, reflection_text)
        verify_calls(events, plans, after, score, previous_total)
        previous_total = score["cumulative_tokens"]
        if header["manifest"]["manual_sha256"] != digest:
            raise ValueError("manual digest changed")
        for event in events:
            if event["type"] == "decision" and event["reply"]["_audit"]["request"]["messages"][0]["content"] != manual:
                raise ValueError("decision missing original manual")
        first = next(e["observation"] for e in events if e["type"] == "decision")
        if any(first[k] for k in ("own_fit_readings","own_failed_snaps","note","recent_events","bench_groups")):
            raise ValueError("private game state leaked across reset")
        # Adjacent starting anchors already share a seam before the first decision.
        anchors = set(header["anchors"])
        siblings = json.loads((private / f"fracture-{label}/siblings.json").read_text())
        anchor_seams = {frozenset((f"{a}.{i}", f"{b}.{j}"))
                        for a, i, b, j in siblings if a in anchors and b in anchors}
        if {frozenset(pair) for pair in first["seams"]} != anchor_seams:
            raise ValueError("initial seams differ from this fracture's anchor contacts")
        public_path = root / f"observations-{label}.json"
        fracture = hashlib.sha256(public_path.read_bytes()).hexdigest()
        if fracture != header["manifest"]["digest"] or any(r["fracture"] == fracture for r in ledger):
            raise ValueError("fracture reset did not produce distinct verified observations")
        _, counts, state_digest = replay(log, private / f"fracture-{label}", json.loads(public_path.read_bytes()), [plan], None)
        motion = check_motion(root, private, label, events)
        history_checks = {}
        if header["manifest"].get("action_history_revision"):
            history_checks = verify_history(events, planning, reflection, dest / "agent-history" / f"game-{label}.jsonl")
        geometry_check = {}
        if header["manifest"].get("cost_quote_revision"):
            geometry_check = verify_mating_geometry(private / f"fracture-{label}", json.loads(public_path.read_bytes())["faces"])
        ledger.append(dict(history_checks=history_checks, geometry_check=geometry_check, exploration=explore_pieces(events),
                           **({"snap_evidence": snap_evidence(events)} if header["manifest"].get("verified_memory") else {}),
                           predictions=verify_predictions(events) if header["manifest"].get("pre_action_prediction") else [],
                           cost_review=verify_costs(events) if header["manifest"].get("cost_quote_revision") else {}, score=score, fracture=fracture, manual_sha256=digest, final_state=state_digest,
                           prior_notebook_chars=len(planning["your_prior_summary"]),
                           reflection_event_fields=sorted({k for e in reflection.get("your_observed_outcomes", []) for k in e}),
                           reflection_last_note=reflection["last_private_note"],
                           plan_similarity_to_previous=plan_similarity,
                           replay=counts, motion=motion["counts"], wrong_snaps=motion["wrong_snaps"],
                           wrong_later_corrected=motion["wrong_attempts_on_later_placed_shards"],
                           model_errors=sum(e["type"]=="model_error" for e in events),
                           rejected=sum(e["type"]=="rejected" for e in events), **examine(events)))
    if (group / "skills/agent-00/vase-repair-skill.md").read_text() != notebook:
        raise ValueError("saved notebook differs from actual planning/reflection history")
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "behaviour.json").write_text(json.dumps(ledger, indent=2))
    if len(scores) == 5:
        for name in ("model.json","agent-README.md","scores.jsonl","solve-times.png","final-trial.mp4"):
            shutil.copy2(group / name, dest / name)
        shutil.copy2(group / "skills/agent-00/vase-repair-skill.md", dest / "vase-repair-skill.md")
        shutil.copy2(root / "fractures.jsonl", dest / "fractures.jsonl")
        shutil.copy2(root / "isolation.json", dest / "isolation.json")
        server_log = (root / "ollama.log").read_text()
        limits = [line for line in server_log.splitlines() if "truncating input" in line or "slot context shift," in line]
        (dest / "context.json").write_text(json.dumps({"truncation_or_context_shift_records": limits}, indent=2))
        if limits and any(r["history_checks"] for r in ledger):
            raise ValueError("server reported shortened input or shifted context during the full-history series")
        with tarfile.open(dest / "model-records.tar.gz", "w:gz") as archive:
            for p in sorted(group.glob("*.json*")):
                archive.add(p, arcname=p.name)
            for p in sorted(root.glob("config-*.json")):
                archive.add(p, arcname=p.name)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("root", "private", "dest"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    run(args.root, args.private, args.dest)
