"""Versioned team scheduling. Booking a partner never locks a subset of the pieces."""

from copy import copy
from dataclasses import dataclass
from math import inf


def protocol(*, assistance="optional", communication="full", lifetime=15.0):
    if assistance not in {"optional", "off"} or communication not in {"full", "silent", "messages"}:
        raise ValueError("unsupported study arm")
    if not 0.05 < lifetime < inf:
        raise ValueError("invalid request lifetime")
    return dict(
        scheduler_revision=2,
        capability_revision=2,
        notebook_revision=2,
        search_assistance=assistance,
        communication=communication,
        request_lifetime_s=lifetime,
        movement_revision=4,
        scoring_revision=2,
    )


def draft(table):
    """Copy planner writes only. Poses, bonds and inventories change on completion."""
    trial = copy(table)
    trial.requests = table.requests.copy()
    trial.reserved_spots = table.reserved_spots.copy()
    trial.agreements = table.agreements.copy()
    return trial


def commit(table, trial):
    table.requests = trial.requests
    table.reserved_spots = trial.reserved_spots
    table.agreements = trial.agreements
    table.next_request = trial.next_request


@dataclass(frozen=True)
class Booking:
    actor: int
    sender: int
    command: dict
    decision_id: str
    ready: float


class Rendezvous:
    def __init__(self, table, inbox, write, lifetime):
        self.table, self.inbox, self.write = table, inbox, write
        self.lifetime = lifetime
        self.bookings = {}
        self.expires = {}

    @property
    def waiting(self):
        return {a for b in self.bookings.values() for a in (b.actor, b.sender)}

    def notify(self, q, status, now, **details):
        row = dict(
            request=q["request"],
            requester=q["requester"],
            recipient=q["recipient"],
            status=status,
            time=now,
            **details,
        )
        self.write("request_status", **row)
        for actor in {q["requester"], q["recipient"]}:
            self.inbox[actor].append(dict(type="request_status", **row))

    def delivered(self, rid, now):
        self.expires[rid] = now + self.lifetime
        self.table.requests[rid]["expires_at"] = self.expires[rid]

    def book(self, actor, command, identity, now):
        rid = command["request"]
        q = self.table.requests.get(rid)
        if not q or q["recipient"] != actor:
            raise ValueError("request no longer pending")
        sender = q["requester"]
        if self.waiting.intersection((actor, sender)):
            raise ValueError("participant already committed")
        self.bookings[rid] = Booking(actor, sender, command, identity, now + 0.05)
        self.notify(q, "queued", now, decision_id=identity, target=command.get("target"))

    def close(self, rid, status, now, reason=""):
        q = self.table.requests.pop(rid)
        self.expires.pop(rid, None)
        booking = self.bookings.pop(rid, None)
        details = {"decision_id": booking.decision_id} if booking else {}
        self.notify(q, status, now, reason=reason, **details)

    def next_time(self, now):
        times = [b.ready for b in self.bookings.values() if b.ready > now]
        return min([*times, *self.expires.values()], default=inf)

    def advance(self, now, busy, reserved, exposed, contacts, verify, start):
        """Run before fresh proposals, even when the inference window has closed."""
        for rid, expiry in list(self.expires.items()):
            if rid not in self.table.requests:
                self.expires.pop(rid)
            elif expiry <= now:
                self.close(rid, "expired", now)
        for rid, b in list(self.bookings.items()):
            if b.ready > now or busy.intersection((b.actor, b.sender)):
                continue
            q = self.table.requests[rid]
            # A third actor may be inspecting the same public target. Wait for
            # its lock to clear before deciding whether that face is stale.
            operands = [*q.get("pair", []), b.command.get("target")]
            if any(f and (f in reserved or int(f.split(".")[0]) in reserved) for f in operands):
                continue
            if q.get("shard") in reserved:
                continue
            candidate = draft(self.table)
            try:
                event, result = candidate.plan(
                    b.actor, b.command, [], exposed, reserved, busy, contacts, verify, False
                )
            except ValueError as error:
                self.close(rid, "stale", now, str(error))
                continue
            event["participants"] = sorted({b.actor, b.sender})
            commit(self.table, candidate)
            self.bookings.pop(rid)
            self.expires.pop(rid)
            self.notify(q, "started", now, decision_id=b.decision_id)
            start(event, result, b.decision_id)
