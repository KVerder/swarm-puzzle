"""Publish the scored cohort, explicit denominators and verified replay evidence."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
from statistics import median
import tarfile

from scripts.audit_agent_prompts import audit_prompts
from scripts.check_paired_trials import rows


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def publish(root, dest):
    dest.mkdir(parents=True, exist_ok=True)
    audit = json.loads((root / "assembly-audit.json").read_text())
    replay = json.loads((root / "paired-replay.json").read_text())
    prompts = audit_prompts(root)
    summary = {"paired_compute_seconds": float((root / "wall-seconds.txt").read_text())}
    if summary["paired_compute_seconds"] > 1800:
        raise ValueError("batch exceeded compute budget")
    ledger = []
    for name in ("strategy", "no-memory"):
        group = root / name
        scores = rows(group / "scores.jsonl")
        if len(scores) != 10 or len(replay[name]) != 10 or len(audit[name]) != 10:
            raise ValueError("incomplete cohort")
        counts = Counter()
        checks = []
        traffic = Counter()
        completion_reasons = {phase: Counter() for phase in ("decisions", "plans", "reflections")}
        for trial, score in zip(audit[name], scores, strict=True):
            counts.update(trial["counts"])
            checks.extend(trial["paired_comparison_snap_seconds"])
            records = rows(group / f"trial-{score['trial']:02}.jsonl")
            if any(r["type"] == "model_error" for r in records):
                traffic["model_errors"] += sum(r["type"] == "model_error" for r in records)
            for r in records:
                if r["type"] == "completed" and r["kind"] == "message":
                    traffic["directed_message_deliveries"] += len(r["recipients"])
            for phase, prefix in (("plans", "before"), ("reflections", "strategy")):
                for packet in json.loads((group / f"{prefix}-{score['trial']:02}.json").read_text()):
                    completion_reasons[phase][packet["response"].get("done_reason", "unknown")] += 1
            incoming = 0
            for r in records:
                if r["type"] == "decision":
                    completion_reasons["decisions"][
                        r["reply"]["_audit"]["response"].get("done_reason", "unknown")
                    ] += 1
                    incoming += any(q["kind"] == "request_compare" for q in r["observation"]["requests"])
            row = {k: v for k, v in score.items() if k != "tokens"}
            row.update(
                condition=name,
                **score["tokens"],
                fits=trial["counts"].get("fit", 0),
                requests=trial["counts"].get("request_compare", 0),
                recipient_turns=incoming,
                accepts=trial["counts"].get("accept_compare", 0),
                snaps=trial["counts"].get("snap", 0),
                wrong_snaps=len(trial["wrong_snaps"]),
                verified_returns=trial["counts"].get("wrong_snap_pose_returns", 0),
                wrong_attempts_on_later_placed_shards=trial["wrong_attempts_on_later_placed_shards"],
            )
            ledger.append(row)
        wrong = sum(len(trial["wrong_snaps"]) for trial in audit[name])
        last = rows(group / "trial-10.jsonl")
        final_verbs = Counter(r["reply"].get("action", "unparsed") for r in last if r["type"] == "decision")
        last_rejections = Counter(r["reason"] for r in last if r["type"] == "rejected")
        usage = Counter()
        for s in scores:
            usage.update(s["tokens"])
        n_agents = last[0]["agents"]
        max_edges = n_agents * (n_agents - 1) // 2
        summary[name] = dict(
            agents=last[0]["agents"],
            edges=len(last[0]["edges"]),
            density=len(last[0]["edges"]) / max_edges if max_edges else 0.0,
            decisions=sum(s["decisions"] for s in scores),
            counts=dict(counts),
            traffic=dict(traffic),
            model_completion_reasons=completion_reasons,
            trials_solved=sum(s["solve_seconds"] is not None for s in scores),
            max_trial_compute_seconds=max(s["compute_seconds"] for s in scores),
            final_score=scores[-1],
            tokens=dict(usage),
            total_tokens=scores[-1]["cumulative_tokens"],
            wrong_snaps=wrong,
            snap_error_rate=wrong / counts["snap"] if counts["snap"] else None,
            final_raw_choices=dict(final_verbs),
            final_rejections=dict(last_rejections),
            valid_same_state_comparison_snap_pairs=len(checks),
            median_comparison_seconds=median(c[0] for c in checks) if checks else None,
            median_equivalent_snap_seconds=median(c[1] for c in checks) if checks else None,
        )
        shutil.copy2(group / "final-trial.mp4", dest / f"{name}-trial-10.mp4")
        shutil.copy2(group / "solve-times.png", dest / f"{name}-times.png")
    with (dest / "scores.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, lineterminator="\n", fieldnames=dict.fromkeys(key for row in ledger for key in row))
        writer.writeheader()
        writer.writerows(ledger)
    write(dest / "summary.json", summary)
    write(dest / "prompt-audit.json", prompts)
    for name in (
        "model.json",
        "fractures.jsonl",
        "assembly-audit.json",
        "paired-replay.json",
        "isolation.json",
    ):
        shutil.copy2(root / name, dest / name)
    if (root / "feasibility/baseline-results.json").exists():
        shutil.copy2(root / "feasibility/baseline-results.json", dest / "scripted-control.json")
    with tarfile.open(dest / "trial-logs.tar.gz", "w:gz", compresslevel=6) as archive:
        for pattern in (
            "model.json",
            "fractures.jsonl",
            "observations-*.json",
            "wall-seconds.txt",
            "strategy/skills/*/*.md",
            "no-memory/skills/*/*.md",
            "strategy/*.json",
            "strategy/*.jsonl",
            "no-memory/*.json",
            "no-memory/*.jsonl",
            "feasibility/baseline-10.jsonl.gz",
        ):
            for f in sorted(root.glob(pattern)):
                archive.add(f, arcname=f.relative_to(root))
    with tarfile.open(dest / "trial-logs.tar.gz") as archive:
        for group in ("strategy", "no-memory"):
            for trial in replay[group]:
                for name, digest in trial["log_sha256"].items():
                    if hashlib.sha256(archive.extractfile(f"{group}/{name}").read()).hexdigest() != digest:
                        raise ValueError("archive checksum mismatch")
        if any("siblings" in name for name in archive.getnames()):
            raise ValueError("private asset in archive")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    publish(args.root, args.destination)
