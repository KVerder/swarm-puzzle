"""Public per-player views used by the threaded communication protocol."""
from collections import defaultdict
from copy import deepcopy
import json


HISTORY_KEY = ("Receipt templates replace decision_id and event_id with null. Each records row gives the "
               "template index then those IDs in event order, decision_id first. "
               "order and start_exceptions_s preserve chronology.")


RUN_KEY = (" With record_runs each row gives a template index and consecutive ID lists,"
           " one per turn in chronological order.")


def compact_history(history, *, runs=False):
    if "templates" in history or not history["records"]:
        return history
    templates, indices, instances = [], {}, []
    for record in history["records"]:
        template = deepcopy(record)
        ids = []
        for event in template["events"]:
            for field in ("decision_id", "event_id"):
                if field in event:
                    ids.append(event[field])
                    event[field] = None
        key = json.dumps(template, sort_keys=True, separators=(",", ":"))
        if key not in indices:
            indices[key] = len(templates)
            templates.append(template)
        instances.append([indices[key], *ids])
    if len(templates) == len(instances):
        return history
    packed = dict(history, templates=templates, records=instances)
    # One catalog entry per turn is common when receipts have unique IDs.
    # In that case a run already specifies every index in the order vector.
    if runs and history["order"] == [[i, 1] for i in range(len(instances))]:
        series = []
        for index, *ids in instances:
            if not series or series[-1][0] != index:
                series.append([index, []])
            series[-1][1].append(ids)
        candidate = dict(packed, record_runs=series)
        del candidate["records"], candidate["order"]
        if len(json.dumps(candidate, separators=(",", ":"))) < len(json.dumps(packed, separators=(",", ":"))):
            packed = candidate
    if len(json.dumps(packed, separators=(",", ":"))) >= len(json.dumps(history, separators=(",", ":"))):
        return history
    return packed


def expand_history(history):
    if "templates" not in history:
        return history
    if "record_runs" in history:
        history = history.copy()
        instances = [[index, *ids] for index, run in history.pop("record_runs") for ids in run]
        if len(instances) != history["turns"]:
            raise ValueError("history run length differs from turn count")
        history.update(records=instances, order=[[i, 1] for i in range(len(instances))])
    records = []
    for index, *ids in history["records"]:
        record = deepcopy(history["templates"][index])
        values = iter(ids)
        for event in record["events"]:
            for field in ("decision_id", "event_id"):
                if field in event:
                    event[field] = next(values)
        if list(values):
            raise ValueError("extra receipt IDs in compact history")
        records.append(record)
    return {**{k: v for k, v in history.items() if k != "templates"}, "records": records}


class Inbox(list):
    """The environment enriches receipts in place, so store delivery times separately."""
    def __init__(self, now):
        super().__init__()
        self.now = now
        self.times = []
        self.cursor = 0
        self._indexed = 0
        self._messages = []
        self._readings = []

    def append(self, item):
        super().append(item)
        self.times.append(self.now())

    def batch(self):
        return [dict(self[i], delivered_at_s=self.times[i], inbox_seq=i + 1)
                for i in range(self.cursor, len(self))]

    def _index(self):
        # The completion handler can turn an untyped delivery into a reading
        # in place. Index only at observation time, after that handler returns.
        for i in range(self._indexed, len(self)):
            item = self[i]
            if item.get("type") == "peer_message":
                self._messages.append(i)
            elif item.get("type") == "comparison_result":
                self._readings.append(item)
        self._indexed = len(self)

    def earlier_messages(self):
        self._index()
        return [dict(self[i], inbox_seq=i + 1, delivered_at_s=self.times[i])
                for i in self._messages if i < self.cursor]

    def readings(self):
        self._index()
        return self._readings.copy()


def comparison_options(faces, targets, neighbour, pending):
    """Partition sources by legal target set, including the independent targetless choice."""
    blocked = defaultdict(set)
    for q in pending:
        if q["kind"] == "request_compare" and q["recipient"] == neighbour:
            source, *other = q["pair"]
            blocked[source].add(other[0] if other else None)
    groups = defaultdict(list)
    for source in faces:
        groups[frozenset(blocked[source])].append(source)
    for excluded, sources in groups.items():
        yield sources, [t for t in targets if t not in excluded], None not in excluded


def durations_except(pending, *, whole_seconds=False):
    if whole_seconds:
        # The runner can enforce integer ranges, but not fractional bounds.
        blocked = {q["seconds"] for q in pending}
        start, choices = 1, []
        for stop in sorted(int(s) for s in blocked if isinstance(s, (int, float))) + [601]:
            if start < stop:
                choices.append({"type": "integer", "minimum": start, "maximum": stop - 1})
            start = stop + 1
        if "until_ended" not in blocked:
            choices.append({"const": "until_ended"})
        return {"anyOf": choices}

    bounds = sorted({q["seconds"] for q in pending if isinstance(q["seconds"], (int, float))})
    intervals = [{"type": "number", "exclusiveMinimum": lo, "exclusiveMaximum": hi}
                 for lo, hi in zip([0, *bounds], bounds)]
    last = bounds[-1] if bounds else 0
    if last < 600:
        intervals.append({"type": "number", "exclusiveMinimum": last, "maximum": 600})
    if not any(q["seconds"] == "until_ended" for q in pending):
        intervals.append({"const": "until_ended"})
    return {"anyOf": intervals}
