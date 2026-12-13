"""Verify a solo series and distinguish measured behaviour from the agent's self-report."""
import argparse
from collections import Counter
import hashlib
from itertools import groupby
import json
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
    counts = Counter()
    for event in events:
        if event["type"] != "decision":
            continue
        obs, selected = event["observation"], event["reply"]
        packet = selected["_audit"]
        raw = json.loads(packet["response"]["message"]["content"])
        if raw != {k: v for k, v in selected.items() if k != "_audit"}:
            raise ValueError("raw model reply and parsed decision differ")
        action = raw.get("action")
        pair = (raw.get("source"), raw.get("target"))
        commands.append((action, *pair))
        counts[action] += 1
        if raw.get("note"):
            notes.append(raw["note"])
        known = {frozenset((a, b)): v for a, b, v in obs["own_fit_readings"]}
        if action == "fit":
            distinct.add(frozenset(pair))
            if frozenset(pair) in known:
                prior_reads.append(known[frozenset(pair)])
        if action == "snap":
            snap_history.append({"pair": pair, "own_previous_reading": known.get(frozenset(pair))})
    return dict(actions=counts, distinct_fit_pairs_chosen=len(distinct),
                fits_chosen_with_known_reading=len(prior_reads),
                choices_with_note=len(notes), distinct_notes=len(set(notes)),
                longest_identical_command_streak=max((sum(1 for _ in g) for _, g in groupby(commands)), default=0),
                most_frequent_commands=Counter(commands).most_common(4),
                snap_choices=snap_history)


def run(root, private, dest):
    group = root / "model-games"
    manual = (group / "agent-README.md").read_text()
    digest = hashlib.sha256(manual.encode()).hexdigest()
    scores = rows(group / "scores.jsonl")
    ledger, previous_total, notebook = [], 0, ""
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
