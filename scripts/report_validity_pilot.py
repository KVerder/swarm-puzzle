"""Summarize observed matched cells, including missing or failed games."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean

from scripts.validity_baselines import COHORTS, POLICIES
from scripts.validity_metrics import summarize
from swarm.study import digest

FIELDS = (
    "trial",
    "policy",
    "fixture",
    "correct",
    "total",
    "complete",
    "progress",
    "solve_seconds",
    "milestones_s",
    "elapsed_sim_seconds",
    "compute_seconds",
    "stop",
    "exposure_ok",
    "opportunities",
    "decoded",
    "executable",
    "action_mix",
    "usage",
    "unknown",
    "additions_per_1000_tokens",
    "rejections",
    "failure_kinds",
    "suspended",
    "request_states",
    "requests",
    "latency_mean_s",
    "max_prompt_tokens",
    "largest_actor_share",
    "messages",
    "state",
    "trajectory",
    "study_hash",
)


def write_jsonl(path, items):
    temp = path.with_suffix(".tmp")
    with temp.open("w") as stream:
        for item in items:
            print(json.dumps(item), file=stream)
    temp.replace(path)


def pairing_key(folder, score, number, policy):
    """Match every non-policy condition, including both seeds and protocol revisions."""
    with (folder / "game/trial.jsonl").open() as stream:
        meta = json.loads(stream.readline())["manifest"]
    pinned = (folder / "study.json").read_bytes()
    if (digest(pinned) != score["study_hash"] or meta["study_hash"] != score["study_hash"]
            or score["fixture"] != meta["digest"] or score["trial"] != number
            or meta["iteration"] != number or (meta["policy"] or "model") != policy
            or score["policy"] != policy):
        raise ValueError("score identity differs from the study or trial")
    conditions = {k: v for k, v in meta.items() if k not in ("policy", "study_hash")}
    return digest(json.dumps(conditions, sort_keys=True).encode())


def classify_pair(model, control):
    if not model or not control:
        return "missing"
    if model["pairing_key"] != control["pairing_key"]:
        return "mismatched"
    if not (model["exposure_ok"] and control["exposure_ok"]):
        return "ineligible"
    return "control_only_solved" if control["complete"] and not model["complete"] else "other_eligible"


def report(runs, fixtures, output):
    output.mkdir(parents=True, exist_ok=True)
    records, behavior, failures = [], [], []
    lines = [
        "# Matched baseline outcomes",
        "",
        (
            "Each row covers ten planned independent fractures. Counts reflect completed files at report generation. "
            "Eligible counts require a solve or the assigned opportunities with no model failure or suspension."
        ),
        "",
        "| Players × shards | Controller | Scored / planned | Eligible | Solved | Mean attached |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for agents, shards in COHORTS:
        cohort = f"{agents}x{shards}"
        for policy in POLICIES:
            scores = []
            for number in range(1, 11):
                folder = runs / "baselines" / cohort / f"{number:02}" / policy
                if (folder / "failure.json").exists():
                    failures.append(
                        dict(
                            cohort=cohort,
                            trial=number,
                            policy=policy,
                            **json.loads((folder / "failure.json").read_bytes()),
                        )
                    )
                if not (folder / "score.json").is_file():
                    continue
                s = json.loads((folder / "score.json").read_bytes())
                scores.append(s)
                records.append(dict(cohort=cohort, pairing_key=pairing_key(folder, s, number, policy),
                                    **{key: s[key] for key in FIELDS}))
                detail = summarize(
                    folder, fixtures / str(shards) / "private" / f"fracture-{number:02}"
                )
                behavior.append(
                    dict(cohort=cohort, trial=number, policy=policy, **detail)
                )
            eligible = sum(s["exposure_ok"] for s in scores)
            solved = sum(s["complete"] for s in scores)
            progress = f"{mean(s['progress'] for s in scores):.1%}" if scores else "—"
            lines.append(
                f"| {cohort} | {policy} | {len(scores)} / 10 | {eligible} | {solved} | {progress} |"
            )
    primary = [s for s in records if s["cohort"] == "1x10" and s["policy"] == "model"]
    control = {
        s["trial"]: s
        for s in records
        if s["cohort"] == "1x10" and s["policy"] == "dimensions"
    }
    models = {s["trial"]: s for s in primary}
    pairs = Counter(classify_pair(models.get(i), control.get(i)) for i in range(1, 11))
    losses = pairs["control_only_solved"]
    mix = Counter()
    for s in primary:
        mix.update(s["action_mix"])
    lines.extend(
        [
            "",
            "## Elementary solo comparison",
            "",
            (
                f"The dimensions control solved {sum(s['complete'] for s in control.values())}/{len(control)} observed fractures. "
                f"Mistral finished {sum(s['complete'] for s in primary)}/{len(primary)} observed fractures. "
                f"There are {losses} matched fractures where the control solved and Mistral exhausted a valid allowance with an unfinished vase."
            ),
            "",
            f"Excluded pairs include {pairs['missing']} missing, {pairs['mismatched']} mismatched and "
            f"{pairs['ineligible']} ineligible.",
            "",
            "Model command counts across these games follow.",
            "",
            "```json",
            json.dumps(mix),
            "```",
        ]
    )
    if losses >= 5:
        lines += [
            "",
            "The 60-run topology pilot is on hold. Even winning all remaining elementary solo pairs would leave Mistral without a majority of paired wins against the dimensions control.",
        ]
    conf = []
    conf_failures = [
        json.loads(path.read_bytes()) for path in sorted((runs / "confounds-model").glob("*/*/failure.json"))
    ]
    for p in sorted((runs / "confounds-model").glob("*/*/score.json")):
        s = json.loads(p.read_bytes())
        conf.append(
            dict(
                block=p.parent.parent.name,
                condition=p.parent.name,
                **{k: s[k] for k in FIELDS},
            )
        )
    lines += [
        "",
        "## Data coverage",
        "",
        (
            f"Scored baseline cells: {len(records)}/200. Recorded pre-game failures: {len(failures)}. "
            f"Scored live apparatus cells: {len(conf)}/22. Recorded early apparatus failures: {len(conf_failures)}."
        ),
        "",
        (
            "[Per-game scores](baseline-scores.jsonl) · [Behavior and delivered messages](baseline-behavior.jsonl) · "
            "[Model apparatus checks](apparatus-model.jsonl) · [Early failures](baseline-failures.jsonl)"
        ),
    ]
    write_jsonl(output / "baseline-scores.jsonl", records)
    write_jsonl(output / "baseline-behavior.jsonl", behavior)
    write_jsonl(output / "baseline-failures.jsonl", failures)
    write_jsonl(output / "apparatus-model.jsonl", conf + conf_failures)
    tmp = output / "BASELINES.tmp"
    tmp.write_text("\n".join(lines) + "\n")
    tmp.replace(output / "BASELINES.md")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("runs", "fixtures", "out"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    report(args.runs, args.fixtures, args.out)
