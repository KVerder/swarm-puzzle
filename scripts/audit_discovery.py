"""Audit inventory disclosure and search using only information delivered before each choice."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from itertools import combinations

from scripts.check_paired_trials import rows
from swarm.disclosures import FACE, SHARD, possession_claims
from swarm.solo_turn import model_view


def snap_evidence(records):
    """Relate each executed snap to the information available at the actor's decision."""
    decisions, clean_scores, failed = {}, {}, defaultdict(set)
    attempts = []
    for row in records:
        if row["type"] == "measurement":
            clean_scores[frozenset(row["pair"])] = row["clean"]
        elif row["type"] == "decision" and row["reply"].get("action") == "snap":
            observation = row["observation"]
            actor = row["agent"]
            pair = frozenset((row["reply"]["source"], row["reply"]["target"]))
            reading = next((value for a, b, value in observation["own_fit_readings"]
                            if frozenset((a, b)) == pair), None)
            threshold = observation.get("worksheet", {}).get("test_at_or_above")
            clean = clean_scores.get(pair) if reading is not None else None
            decisions[row["decision_id"]] = {
                "prior_visible_reading": reading, "clean": clean, "threshold": threshold,
                "noise_raised_reading_across_threshold":
                    clean < threshold <= reading if None not in (clean, threshold, reading) else None,
                "known_exact_failure": pair in failed[actor],
            }
        elif row["type"] == "completed" and row["kind"] == "snap":
            attempts.append(dict(decision_id=row["decision_id"], agent=row["agent"], pair=row["pair"],
                                 exact_match=row["result"], **decisions[row["decision_id"]]))
            if row["result"] is False:
                failed[row["agent"]].add(frozenset(row["pair"]))
    return attempts


def audit(records, siblings):
    neighbours = defaultdict(set)
    for a, b in records[0]["edges"]:
        neighbours[a].add(b)
        neighbours[b].add(a)
    typed = records[0].get("manifest", {}).get("scheduler_revision") == 2
    possession_updates = defaultdict(list)
    placed = set(records[0].get("anchors", []))
    faces, shards = defaultdict(set), defaultdict(set)
    messages, reads, requests = {}, defaultdict(set), set()
    all_requests = set()
    shown = {}
    pending_requests = set()
    counts, cells, choices = Counter(), Counter(), Counter()
    search = defaultdict(set)
    candidates = defaultdict(set)
    openings = set()
    relays = []
    for r in records:
        kind, phase, a = r.get("kind"), r["type"], r.get("agent")
        if phase in ("decision", "model_error"):
            obs = r["observation"]
            if phase == "decision":
                packet = r["reply"]["_audit"]["request"]
                assert json.loads(packet["messages"][1]["content"]) == model_view(obs)
                schema = packet["format"]
                choices[a] += 1
                if r["reply"].get("action") == "snap":
                    counts["selected_snaps"] += 1
            else:
                schema = {"anyOf": []}
                counts["model_errors"] += 1
            assert "neighbour_faces" not in obs
            visible = [] if records[0].get("manifest", {}).get("blind_silent") and obs.get("communication") == "silent" else neighbours[a]
            assert set(obs["inventory_reports"]) == {str(n) for n in visible}
            own = {f for f, *_ in obs["held"]}
            vase = {f for f, *_ in obs["on_vase"]}
            mentioned, pieces = set(), set()
            if typed:
                local = placed | {int(f.split(".")[0]) for f in own}
                assert obs["inventory_reports"] == possession_claims(possession_updates[a], visible, local)
            for n in visible:
                report = obs["inventory_reports"][str(n)]
                if not typed:
                    assert set(report["faces"]) == faces[a, n] and set(report["shards"]) == shards[a, n]
                mentioned.update(report["faces"])
                pieces.update(report["shards"])
            if a not in openings:
                openings.add(a)
                assert not mentioned and not pieces and r["time"] == 0
            if mentioned or pieces:
                counts["observations_with_reports"] += 1
            for item in schema["anyOf"]:
                props = item["properties"]
                action = props.get("action", {}).get("const")
                if "source" in props and action == "request_receive":
                    assert set(props["source"]["enum"]) <= pieces
                if "target" in props and action in (
                    "request_compare",
                    "accept_compare",
                ):
                    assert (
                        set(props["target"].get("enum", [])) <= own | vase | mentioned
                    )
            shown_faces = set()
            for q in obs["requests"]:
                if q["kind"] == "request_compare":
                    key = (q["request"], a)
                    assert key in requests and q["pair"] == shown[key]
                    source = q["pair"][0]
                    assert q["shown_shards"] == [int(source.split(".")[0])]
                    shown_faces.add(source)
            assert set(obs["outline_handedness"]) == own | vase | shown_faces
            counts["turns_with_compare_request"] += bool(shown_faces)
            counts["observations_checked"] += 1
        if phase == "measurement":
            label = "sibling" if frozenset(r["pair"]) in siblings else "different"
            clean, noisy = r["clean"] >= 0.8, r["noisy"] >= 0.8
            cells[f"{label}_clean_{int(clean)}_reported_{int(noisy)}"] += 1
            counts["noisy_at_or_above_0.8"] += noisy
            counts["noise_flipped_0.8_classification"] += clean != noisy
            assert (clean != noisy) == r["crossed_threshold"]
            counts["measurements"] += 1
            pair = tuple(sorted(r["pair"]))
            search[a].add(pair)
            if noisy:
                candidates[a].add(pair)
        if phase == "scheduled" and kind in ("accept_compare", "decline"):
            pending_requests.discard(r.get("request"))
        if phase != "completed":
            continue
        if typed:
            if kind == "message" and "disclose" in r:
                for recipient in r["recipients"]:
                    possession_updates[recipient].append({"type":"peer_message", "from":a, "disclose":r["disclose"]})
            elif kind in ("request_compare", "request_give") and r["receipt"]["status"] != "already_resolved":
                possession_updates[r["recipient"]].append(dict(r, type="request_notice", requester=a))
            elif kind in ("give", "accept_transfer"):
                for watcher in {a, r["receiver"], r.get("requester", a)}:
                    possession_updates[watcher].append({"type":"ownership_notice", "to":r["receiver"], "shard":r["shard"]})
            elif kind == "snap" and r["result"] is True:
                placed.update([r["shard"], *map(int, r.get("followers", {}))])
        if kind.startswith("request_"):
            all_requests.add((a, r["recipient"], r["request"]))
        if kind == "request_collaboration":
            counts["collaboration_proposals_delivered"] += not r.get("reminder", False)
            if r.get("reminder"):
                status = r.get("receipt", {}).get("status")
                counts["collaboration_reminders_already_resolved" if status == "already_resolved"
                       else "collaboration_reminders_delivered"] += 1
            counts["sender_notifications_elected"] += bool(r.get("notify_on_change"))
        elif kind == "accept_collaboration":
            counts["collaboration_proposals_accepted"] += 1
        elif kind in ("follow_request", "wait_for_update"):
            counts["local_request_subscriptions"] += 1
        elif kind == "standby":
            counts["standby"] += 1
        deliveries = []
        if kind == "message":
            messages[r["event_id"]] = r
            if "relay_of" in r:
                assert r["relay_of"] in reads[a]
                parent = messages[r["relay_of"]]
                shared = sorted(
                    set(FACE.findall(parent["text"])) & set(FACE.findall(r["text"]))
                )
                counts["tagged_forwards_repeating_parent_face_id"] += bool(shared)
                counts["tagged_verbatim_forwards"] += (
                    r["text"].strip() == parent["text"].strip()
                )
                relays.append(
                    {
                        "source_agent": parent["agent"],
                        "forwarder": a,
                        "recipients": r["recipients"],
                        "parent_id": r["relay_of"],
                        "event_id": r["event_id"],
                        "parent_text": parent["text"],
                        "sent_text": r["text"],
                        "repeated_face_ids": shared,
                    }
                )
                counts["tagged_forward_events"] += 1
                counts["tagged_forward_deliveries"] += len(r["recipients"])
                counts["forward_deliveries_to_new_recipient"] += sum(
                    n != messages[r["relay_of"]]["agent"]
                    and n not in messages[r["relay_of"]]["recipients"]
                    for n in r["recipients"]
                )
            for n in r["recipients"]:
                assert n in neighbours[a]
                reads[n].add(r["event_id"])
                deliveries.append(
                    (n, a, FACE.findall(r["text"]), SHARD.findall(r["text"]))
                )
            counts["messages_sent"] += 1
        elif kind == "request_compare":
            if r.get("reminder") and r["request"] not in pending_requests:
                counts["reminders_after_resolution"] += 1
                continue
            pending_requests.add(r["request"])
            requests.add((r["request"], r["recipient"]))
            shown[r["request"], r["recipient"]] = r["pair"]
            deliveries.append((r["recipient"], a, r["pair"], []))
            counts["request_deliveries_including_reminders"] += 1
        elif kind in ("request_give", "request_receive"):
            deliveries.append((r["recipient"], a, [], [r["shard"]]))
        elif kind in ("give", "accept_transfer"):
            deliveries.append((r["receiver"], r["holder"], [], [r["shard"]]))
        elif kind == "accept_compare":
            deliveries.append((r["requester"], a, r["pair"], []))
            counts["joint_readings_returned"] += 1
        elif kind == "snap":
            counts["physical_snaps"] += 1
            counts["physical_snaps_after_own_high_reading"] += (
                tuple(sorted(r["pair"])) in candidates[a]
            )
            counts["correct_snaps" if r["result"] else "wrong_snaps"] += 1
        for recipient, speaker, fs, ss in deliveries:
            assert speaker in neighbours[recipient]
            faces[recipient, speaker].update(fs)
            shards[recipient, speaker].update(str(s) for s in ss)
            shards[recipient, speaker].update(f.split(".")[0] for f in fs)
    assert openings == set(range(records[0]["agents"]))
    counts["empty_openings_checked"] = len(openings)
    counts["distinct_tested_pairs"] = len(set().union(*search.values()))
    counts["pairs_tested_by_multiple_agents"] = len(
        set().union(*(x & y for x, y in combinations(search.values(), 2)))
    )
    counts["unique_requests"] = len(all_requests)
    counts["unique_comparison_requests"] = len(requests)
    return {
        "trial": records[0]["trial"],
        "counts": dict(counts),
        "threshold_cells": dict(cells),
        "decisions_by_agent": dict(choices),
        "tagged_relays": relays,
        **({"snap_evidence": snap_evidence(records)} if records[0].get("manifest", {}).get("verified_memory") else {}),
    }


def main(root, private):
    result = {}
    for condition in ("strategy", "no-memory"):
        trials, total, cells = [], Counter(), Counter()
        for index in range(1, 11):
            adjacency = json.loads(
                (private / f"fracture-{index:02}/siblings.json").read_text()
            )
            truth = {frozenset((f"{a}.{i}", f"{b}.{j}")) for a, i, b, j in adjacency}
            item = audit(rows(root / condition / f"trial-{index:02}.jsonl"), truth)
            trials.append(item)
            total.update(item["counts"])
            cells.update(item["threshold_cells"])
        result[condition] = {
            "totals": dict(total),
            "threshold_cells": dict(cells),
            "trials": trials,
        }
    (root / "discovery-audit.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("private", type=Path)
    options = parser.parse_args()
    main(options.root, options.private)
