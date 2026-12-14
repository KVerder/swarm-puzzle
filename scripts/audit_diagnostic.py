"""Independently replay an individual workbench trial and publish its evidence."""

import argparse
from collections import Counter
import json
from pathlib import Path
import tarfile

from scripts.audit_solo_series import verify_predictions
from scripts.audit_assembly import check_motion, verify_calls
from scripts.audit_discovery import audit
from scripts.check_paired_trials import replay, rows


def audit_game(root, private, group, score, previous_total):
    label = f"{score['trial']:02}"
    asset = private / f"fracture-{label}"
    public = json.loads((root / f"observations-{label}.json").read_text())
    log = group / f"trial-{label}.jsonl"
    events = rows(log)
    plans = json.loads((group / f"before-{label}.json").read_text())
    reflections = json.loads((group / f"strategy-{label}.json").read_text())
    if events[0]["manifest"].get("pre_action_prediction"):
        verify_predictions(events)
    recovered = []
    if (group / f"unscored-transport-{label}.json").exists():
        from scripts.team_audit import verify_ledger
        recovered = verify_ledger(group / "calls.jsonl", events, plans, reflections)
    verify_calls(events, plans, reflections, score, previous_total, recovered)
    h, counts, digest = replay(log, asset, public, [r["strategy"] for r in plans], None)
    private_truth = json.loads((asset / "siblings.json").read_text())
    siblings = {frozenset((f"{a}.{i}", f"{b}.{j}")) for a, i, b, j in private_truth}
    trace = audit(events, siblings)
    motion = check_motion(root, private, label, events)
    pairs = Counter()
    actions = Counter()
    feedback_visible = 0
    for e in events:
        if e["type"] == "decision":
            a = e["reply"]
            actions[a.get("action", "unparsed")] += 1
            if a.get("action") in ("fit", "inspect_edges"):
                key = (a.get("source"), a.get("target"))
                pairs[key] += 1
                feedback_visible += any(
                    [x, y] == list(key)
                    for x, y, _ in e["observation"]["own_fit_readings"]
                )
    return dict(
        score=score, replay=counts, terminal_digest=digest, network=h["edges"],
        held_shards=dict(Counter(h["ownership"].values())), discovery=trace, motion=motion,
        selected_actions=actions, most_selected_fit_pairs=pairs.most_common(10),
        chosen_fits_with_prior_reading=feedback_visible,
    )


def run(root, private, group, dest):
    scores = rows(group / "scores.jsonl")
    dest.mkdir(parents=True, exist_ok=True)
    previous_total = 0
    for score in scores:
        report = audit_game(root, private, group, score, previous_total)
        name = "diagnostic-audit" if len(scores) == 1 else f"audit-{score['trial']:02}"
        (dest / f"{name}.json").write_text(json.dumps(report, indent=2))
        previous_total = score["cumulative_tokens"]
    with tarfile.open(dest / "trial-log.tar.gz", "w:gz") as t:
        for f in sorted(group.rglob("*")):
            if f.is_file() and f.suffix in (".jsonl", ".json", ".md", ".txt"):
                t.add(f, arcname=f.relative_to(group))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("root", "private", "group", "dest"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    run(args.root, args.private, args.group, args.dest)
