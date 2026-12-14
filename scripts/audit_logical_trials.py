"""Check logical trial logs and report which puzzle mechanisms were exercised."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path


def audit_trial(path):
    pending = Counter()
    plans = {}
    placed = set()
    counts = Counter()
    final = None

    for raw in path.read_text().splitlines():
        row = json.loads(raw)
        kind = row.pop("type")
        if kind == "header":
            placed.update(row["anchors"])
            anchors = len(placed)
            horizon = (row.get("manifest") or {}).get("workbench_horizon_s")
        elif kind == "interrupted":
            plan = plans.pop(row["event_id"], None)
            if plan is None or row["time"] != horizon or not plan["start"] <= horizon < plan["end"] or plan["decision_id"] != row["decision_id"]:
                raise ValueError(f"{path}: invalid interruption")
            pending[json.dumps(plan, sort_keys=True)] -= 1
            counts["interrupted"] += 1
        elif kind in ("scheduled", "completed"):
            complete = kind == "completed"
            result = row.pop("result", None) if complete else None
            action = row["kind"]
            if complete and "receipt" in row:
                from swarm.action_contract import receipt, receipt_validator
                actual = row.pop("receipt")
                receipt_validator().validate(actual)
                if action in ("fit", "snap", "join", "check", "split"):
                    added = 1 + len(row.get("followers", {})) if action == "snap" and result else 0
                    if actual != receipt(row, result, added):
                        raise ValueError(f"{path}: receipt differs from completed physical action")
            key = json.dumps(row, sort_keys=True)
            if not complete:
                if horizon is not None:
                    plans[row["event_id"]] = row
                pending[key] += 1
                continue
            if pending[key] <= 0:
                raise ValueError(f"{path}: completion without matching scheduled event")
            plans.pop(row.get("event_id"), None)
            pending[key] -= 1
            if row["end"] < row["start"]:
                raise ValueError(f"{path}: negative duration")
            if "duration" in row and not math.isclose(row["end"] - row["start"], row["duration"]):
                raise ValueError(f"{path}: action duration disagrees with its timestamps")
            counts[f"{action}_completed"] += 1
            if action == "fit":
                if type(result) not in (int, float) or not 0 <= result <= 1:
                    raise ValueError(f"{path}: fit result outside [0, 1]")
            elif action == "snap":
                source, target = (int(face.split(".")[0]) for face in row["pair"])
                if type(result) is not bool or source in placed or target not in placed:
                    raise ValueError(f"{path}: snap violates placement state or lacks a Boolean")
                if result:
                    counts["snap_correct"] += 1
                    placed.add(source)
                    placed.update(map(int, row.get("followers", {})))
                else:
                    counts["snap_wrong"] += 1
        elif kind in ("model_error", "rejected"):
            counts[kind] += 1
        elif kind == "final":
            final = row
    if final is None or final["correct"] != len(placed) - anchors:
        raise ValueError(f"{path}: terminal placement count disagrees with completed snaps")
    return counts, sum(pending.values())


def audit(folder):
    counts = Counter()
    unfinished = 0
    trials = sorted(folder.glob("trial-*.jsonl"))
    if not trials:
        raise ValueError(f"{folder}: no trial logs found")
    for path in trials:
        checks, outstanding = audit_trial(path)
        counts.update(checks)
        unfinished += outstanding
    snaps = counts["snap_completed"]
    warnings = []
    if counts["fit_completed"] == 0:
        warnings.append("No exploratory fits occurred. These trials provide no evidence about noisy comparisons.")
    if counts["snap_wrong"] == 0:
        warnings.append("No wrong snaps occurred. These trials provide no evidence about live recovery from a wrong snap.")
    if unfinished:
        warnings.append("Some scheduled actions or messages have no completion record.")
    return {"trials": len(trials), "fit_attempts": counts["fit_completed"],
            "snap_attempts": snaps, "wrong_snaps": counts["snap_wrong"],
            "snap_error_rate": counts["snap_wrong"] / snaps if snaps else None,
            "messages_delivered": counts["message_completed"], "rejected_choices": counts["rejected"],
            "model_errors": counts["model_error"], "unfinished_events": unfinished, "warnings": warnings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    print(json.dumps(audit(parser.parse_args().folder), indent=2))
