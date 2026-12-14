"""Action identity and lifecycle for the scored discrete-event protocol."""

import math


def admit(record, index, decision_id):
    """Persist the same action identity, reservations and trajectory through completion."""
    start, end = record["start"], record["end"]
    if not math.isfinite(start) or not math.isfinite(end) or end < start:
        raise ValueError("invalid action interval")
    if record["kind"] == "message":
        record = {**record, "participants": [], "locks": [], "duration": end - start}
    if not math.isclose(end - start, record["duration"], abs_tol=1e-9):
        raise ValueError("action duration disagrees with its interval")
    if "motion" in record:
        if not record["participants"] or (record["motion"].get("carry_m", 0) > 0 and not record["locks"]):
            raise ValueError("physical movement must reserve participants and resources")
        duration = sum(segment["duration"] for segment in record["motion"]["segments"])
        if not math.isclose(duration, record["duration"], abs_tol=1e-9):
            raise ValueError("physical plan disagrees with action duration")
    return {**record, "event_id": index, "decision_id": decision_id}


def completed_actions(header, records):
    """Validate the complete lifecycle before rendering or auditing a current history."""
    completed = [r for r in records if r["type"] == "completed"]
    if (header.get("manifest") or {}).get("assembly_revision", 1) < 2:
        return completed
    pending, seen, decisions = {}, set(), set()
    rejected = {r["decision_id"] for r in records if r["type"]=="rejected" and "decision_id" in r}
    for row in records:
        phase = row["type"]
        if phase == "decision":
            decisions.add((row["decision_id"], row["agent"]))
        if phase == "interrupted":
            plan = pending.pop(row["event_id"], None)
            horizon = header["manifest"].get("workbench_horizon_s")
            if (not plan or horizon is None or row["time"] != horizon or not plan["start"] <= horizon < plan["end"]
                    or plan["decision_id"] != row["decision_id"]):
                raise ValueError("invalid interrupted action")
            continue
        if phase not in ("scheduled", "completed"):
            continue
        event_id = row["event_id"]
        completion_fields = ("type", "result", "receipt") if phase == "completed" else ("type", "result")
        payload = {k: v for k, v in row.items() if k not in completion_fields}
        if phase == "scheduled":
            if row["decision_id"] in rejected:
                raise ValueError("rejected command produced a side effect")
            if event_id in seen or (row["decision_id"], row["agent"]) not in decisions:
                raise ValueError("duplicate or unattributed event")
            seen.add(event_id)
            pending[event_id] = payload
        elif pending.pop(event_id, None) != payload:
            raise ValueError("completion differs from admitted action")
    if pending:
        raise ValueError("admitted action missing its completion")
    return completed
