"""Private, chronological record of a player's submitted commands and their public outcomes."""

from collections import defaultdict
import json


class ActionHistory:
    def __init__(self):
        self.turns = defaultdict(list)
        self.by_id = {}

    def record(self, kind, event):
        if kind == "request_status" and event.get("decision_id") in self.by_id:
            entry = self.by_id[event["decision_id"]]
            entry["events"].append({k:event[k] for k in ("request","status","time","reason") if k in event})
            return
        if kind not in {"decision", "model_error", "cost_review", "completed", "rejected", "message_rejected"}:
            return
        agent = event["agent"]
        if kind in {"decision", "model_error"}:
            command = {k: v for k, v in event.get("reply", {}).items() if k != "_audit"}
            row = {"command": command, "events": []}
            if kind == "model_error":
                row["events"].append({"status": "model_error", "reason": event["error"]})
            self.turns[agent].append((event["time"], row))
            self.by_id[event["decision_id"]] = row
            return
        if kind == "cost_review":
            row = self.by_id[event["decision_id"]]
            row["events"].append({"status": "approved" if event["approved"] else "cancelled",
                                  "quoted_seconds": {k: v["seconds"] for k, v in event["quote"].items()}})
        elif kind == "completed":
            row = self.by_id[event["decision_id"]]
            # Only the chosen operands, returned feedback and publicly incurred costs.
            fields = ("kind", "pair", "shard", "request", "recipients", "result", "duration")
            outcome = {k: event[k] for k in fields if k in event}
            outcome["kind"] = event.get("agent_action", event["kind"])
            row["events"].append(event.get("receipt", outcome))
        else:
            error = {"status": kind, "reason": event["reason"]}
            if "code" in event:
                error.update(code=event["code"], decision_id=event["decision_id"])
            self.turns[agent][-1][1]["events"].append(error)

    def view(self, agent):
        catalog, indices, runs, starts = [], {}, [], []
        expected_start = 0.0
        measured, attempted = set(), set()
        fits = snaps = 0
        for turn, (start, row) in enumerate(self.turns[agent], 1):
            key = json.dumps(row, sort_keys=True, separators=(",", ":"))
            if key not in indices:
                indices[key] = len(catalog)
                catalog.append(json.loads(key))
            index = indices[key]
            if runs and runs[-1][0] == index:
                runs[-1][1] += 1
            else:
                runs.append([index, 1])
            if start != expected_start:
                starts.append([turn, start])
            expected_start = start + max((e.get("duration", 0) for e in row["events"]), default=0)
            for e in row["events"]:
                if e.get("kind") in ("fit", "inspect_edges", "accept_compare"):
                    measured.add(tuple(sorted(e["pair"])))
                    fits += 1
                if e.get("kind") == "snap":
                    attempted.add(tuple(e["pair"]))
                    snaps += 1
        return {"turns": len(self.turns[agent]), "comparisons": fits, "distinct_compared_pairs": len(measured),
                "snap_attempts": snaps, "distinct_snap_pairs": len(attempted),
                "records": catalog, "order": runs, "start_exceptions_s": starts}

    @classmethod
    def from_events(cls, events):
        history = cls()
        for event in events:
            history.record(event["type"], event)
        return history
