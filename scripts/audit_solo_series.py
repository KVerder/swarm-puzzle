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

from scripts.audit_assembly import check_motion, verify_calls
from scripts.check_paired_trials import replay, rows
from swarm.skill_notes import skill_entry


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
        if first_bench_to_vase is None and action in {"fit", "snap"}:
            ranked = sorted((abs(math.log(max(.001, a) / max(.001, b)))
                             + abs(math.log(max(.001, p) / max(.001, q))), left, right)
                            for left, a, p in obs["held"] for right, b, q in obs["on_vase"])
            rank = next((i for i, (_, left, right) in enumerate(ranked, 1) if (left, right) == pair), None)
            if rank is not None:
                first_bench_to_vase = dict(pair=pair, public_size_mismatch_rank=rank,
                                           pairs=len(ranked), first_held=obs["held"][0][0],
                                           first_vase=obs["on_vase"][0][0])
        if action == "fit":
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
        if any(first[k] for k in ("own_fit_readings","own_failed_snaps","note","recent_events","seams")):
            raise ValueError("private game state leaked across reset")
        public_path = root / f"observations-{label}.json"
        fracture = hashlib.sha256(public_path.read_bytes()).hexdigest()
        if fracture != header["manifest"]["digest"] or any(r["fracture"] == fracture for r in ledger):
            raise ValueError("fracture reset did not produce distinct verified observations")
        _, counts, state_digest = replay(log, private / f"fracture-{label}", json.loads(public_path.read_bytes()), [plan], None)
        motion = check_motion(root, private, label, events)
        ledger.append(dict(score=score, fracture=fracture, manual_sha256=digest, final_state=state_digest,
                           prior_notebook_chars=len(planning["your_prior_summary"]),
                           reflection_event_fields=sorted({k for e in reflection["your_observed_outcomes"] for k in e}),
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
