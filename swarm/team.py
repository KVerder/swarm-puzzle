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
        messaging_revision=2,
        capability_revision=2,
        notebook_revision=2,
        search_assistance=assistance,
        communication=communication,
        request_lifetime_s=lifetime,
        movement_revision=4,
        scoring_revision=2,
    )


def current_protocol(**options):
    """Explicit opt-in for new games. Keep the historical protocol replayable."""
    return dict(protocol(**options), admission_revision=2, interface_revision=3, notebook_revision=3, handoff_revision=1,
                decision_revision=2, brief_revision=1)


def matched_profile(assistance, notebook_revision):
    profile = current_protocol(assistance=assistance)
    del profile["communication"]  # assigned independently in each cell
    profile["notebook_revision"] = notebook_revision
    return profile


class AdmissionError(ValueError):
    """Recoverable failure of a previously advertised action."""

    code = "stale_observation"


class Conflict(AdmissionError):
    code = "resource_conflict"


def normalize(command):
    """JSON Schema allows 1.0 for integer fields. Keep raw packets intact."""
    return {
        k: int(v)
        if k in {"offset", "request", "to", "neighbour", "relay_of"}
        and isinstance(v, float)
        and v.is_integer()
        else v
        for k, v in command.items()
    }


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
    carrier: int | None = None

    @property
    def participants(self):
        return {self.actor, self.sender} if self.carrier is None else {self.carrier}


class Rendezvous:
    def __init__(self, table, inbox, write, lifetime):
        self.table, self.inbox, self.write = table, inbox, write
        self.lifetime = lifetime
        self.bookings = {}
        self.expires = {}

    @property
    def waiting(self):
        waiting = set()
        for booking in self.bookings.values():
            waiting.update(booking.participants)
            if booking.carrier is not None and self.table.now < booking.ready:
                waiting.add(booking.actor)
        return waiting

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
            raise AdmissionError("request no longer pending")
        sender = q["requester"]
        carrier = None
        if command["action"] == "accept_transfer" and getattr(self.table, "handoffs", False):
            carrier = q["holder"]
        booking = Booking(actor, sender, command, identity, now + 0.05, carrier)
        # Registration uses the accepting player's turn, but cannot prevent
        # simultaneous offers in opposite directions from being accepted.
        if rid in self.bookings or any(booking.participants & b.participants for b in self.bookings.values()):
            raise Conflict("participant already committed")
        self.bookings[rid] = booking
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
            if b.ready > now or busy.intersection(b.participants):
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
            event["participants"] = sorted(b.participants)
            commit(self.table, candidate)
            self.bookings.pop(rid)
            self.expires.pop(rid)
            self.notify(q, "started", now, decision_id=b.decision_id)
            start(event, result, b.decision_id)


def clock_rule(seconds):
    return f" The shared puzzle clock stops at {seconds:g} seconds. Parallel movements overlap. Only finished placements count."


def planning_goal(meta, size, neighbours):
    """Public, reproducible team instructions. No answer files or hidden graph edges."""
    from .assembly_protocol import GOAL, SINGLE_GOAL, team_goal

    goal = {key: meta[key] for key in protocol() if key != "messaging_revision" or key in meta}
    goal.update(
        action_history_revision=1,
        action_contract_revision=1,
        inspection_action="inspect_edges",
        verified_memory=meta["verified_memory"],
        group_size=size,
        neighbours=sorted(neighbours),
        fit_noise=meta.get("fit_noise", 0.1),
    )
    if "decision_revision" in meta:
        goal["decision_revision"] = meta["decision_revision"]
    if "handoff_revision" in meta:
        goal["handoff_revision"] = meta["handoff_revision"]
    if "interface_revision" in meta:
        goal["interface_revision"] = meta["interface_revision"]
    if meta.get("blind_silent") and meta["communication"] == "silent":
        goal["neighbours"] = []
    if "brief_revision" in meta:
        from . import team_brief
        goal.update(brief_revision=meta["brief_revision"], scoring=team_brief.objective(meta),
                    memory_condition=team_brief.memory(meta))
        for key in ("single_attempt", "team_series_length", "iteration"):
            if key in meta and (key != "iteration" or not meta.get("single_attempt")):
                goal[key] = meta[key]
        return goal
    if meta.get("single_attempt"):
        goal.update(single_attempt=True, scoring=meta.get("objective", SINGLE_GOAL))
    elif meta.get("team_series_length"):
        length = meta["team_series_length"]
        goal.update(
            team_series_length=length,
            single_attempt=False,
            iteration=meta["iteration"],
            scoring=team_goal(length),
        )
    else:
        goal.update(iteration=meta["iteration"], scoring=GOAL, memory_condition=meta["condition"])
    if "workbench_horizon_s" in meta:
        goal["scoring"] += clock_rule(meta["workbench_horizon_s"])
    if "workbench_memory" in meta:
        goal["memory_condition"] = ("Carry your private strategy across games." if meta["workbench_memory"]
                                    else "Your notebook starts empty each game.")
    return goal


def player_goal(header, agent):
    meta = header.get("manifest", {})
    if meta.get("scheduler_revision") != 2:
        return None
    neighbours = [v if u == agent else u for u, v in header["edges"] if agent in (u, v)]
    return planning_goal(meta, header["agents"], neighbours)


def collect(pending, modern):
    """Finish all model I/O before touching simulator state for this epoch."""
    proposals = []
    for agent, held, exposed, observation, job in pending:
        try:
            reply = job.result()
            if modern:
                reply = normalize(reply)
        except (OSError, ValueError) as error:
            proposals.append((agent, held, exposed, observation, None, error))
        else:
            proposals.append((agent, held, exposed, observation, reply, None))
    return tuple(proposals)
