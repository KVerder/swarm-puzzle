"""Addressable actions for a table of independently acting vase assemblers."""

import math

import networkx as nx
import numpy as np
from scipy.spatial.transform import Rotation

from swarm.team import AdmissionError, Conflict
from swarm.motion import duration, placed_pose, snap_motion

ACTIONS = (
    "fit",
    "snap",
    "join",
    "split",
    "check",
    "request_compare",
    "accept_compare",
    "decline",
    "give",
    "request_give",
    "request_receive",
    "accept_transfer",
    "message",
)

RULES = """Rebuild the vase. Score one point per correctly attached loose shard. Act every turn. You may repeat comparisons. Inventories are complete, in
ID order. Each face is a string shard.face. Held and on_vase rows are [ID, estimated area, estimated
perimeter]. Choose the action and its operands yourself. fit(source,target) compares any held face
to any face of a different owned shard or an open vase face. The reading is noisy by up to 0.10 on
a 0..1 scale. Your own repeat returns the same reading; another agent has independent noise.
snap(source,target) tries any free held face against any open vase face. The check is exact. Failure
returns the piece, success permanently places it. join(source,target) tests two free faces on
different owned bench assemblies. An exact join stays together until split(source shard).
check(source,target) inspects a listed bench or vase seam. give(source shard,neighbour) sends a
shard with its bench assembly. request_give(source shard,neighbour) offers yours;
request_receive(source shard,neighbour) asks for theirs. Use accept_transfer(request) or
decline(request) on an incoming proposal. request_compare(source,target,neighbour) asks about your
held source versus another owned, that neighbour's, or an open vase face. accept_compare(request)
takes the measurement and shares the helper's reading with the requester. Requests and messages
travel only along graph edges. message can carry any free text including a forwarded message.
Set to to a neighbour ID or "all". You can send a message alongside any action. An optional note
is private to this trial. Supply only the arguments used by your chosen action; source and target
are strings, neighbour and request are integers. There is no wait action."""

SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": list(ACTIONS)},
        "source": {"type": "string"},
        "target": {"type": "string"},
        "neighbour": {"type": "integer"},
        "request": {"type": "integer"},
        "message": {"type": "string"},
        "to": {"type": "string"},
        "note": {"type": "string"},
    },
    "required": ["action"],
}


def pose_matrix(pose):
    m = np.eye(4)
    m[:3, :3] = Rotation.from_quat(pose[3:]).as_matrix()
    m[:3, 3] = pose[:3]
    return m


def pose_list(matrix):
    return [*matrix[:3, 3], *Rotation.from_matrix(matrix[:3, :3]).as_quat()]


def carry_motion(start, end, hand):
    a, b = np.asarray(start[:3]), np.asarray(end[:3])
    path = np.array([a, a + [0, 0, 0.08], b + [0, 0, 0.08], b])
    length = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
    angle = (Rotation.from_quat(start[3:]).inv() * Rotation.from_quat(end[3:])).magnitude()
    reach = float(np.linalg.norm(a - hand))
    segments = [
        {"duration": duration(reach, 0), "points": [list(hand), a.tolist()]},
        {"duration": 0.3, "points": [a.tolist()]},
        {"duration": duration(length, angle), "points": path.tolist(), "rotation": [start[3:], end[3:]]},
        {"duration": 0.2, "points": [b.tolist()]},
    ]
    return {
        "duration": sum(s["duration"] for s in segments),
        "segments": segments,
        "reach_m": reach,
        "carry_m": length,
        "rotation_rad": angle,
        "end_hand": b.tolist(),
    }


class TableActions:
    def __init__(
        self, owner, placed, geometry, descriptors, initial, hands, neighbours, trace_inspection=True
    ):
        self.owner, self.placed, self.geometry = owner, placed, geometry
        self.faces, self.poses, self.hands, self.neighbours = descriptors, initial, hands, neighbours
        self.trace_inspection = trace_inspection
        self.requests = {}
        self.next_request = 0
        self.bonds = nx.Graph()
        self.bonds.add_nodes_from(owner)
        self.notes = {a: "" for a in neighbours}
        self.stations = {a: np.array(p) for a, p in hands.items()}
        self.reserved_spots = {}

    def group(self, sid):
        return sorted(nx.node_connected_component(self.bonds, sid))

    def seams(self):
        return [data["pair"] for _, _, data in self.bonds.edges(data=True)]

    def neighbour_inventory(self, agent, reserved):
        return {"neighbour_faces": {
            str(n): sorted(f for f in self.faces if self.owner.get(int(f.split(".")[0])) == n
                           and int(f.split(".")[0]) not in self.placed | reserved)
            for n in self.neighbours[agent]
        }}

    def observed(self, agent, reserved, occupied, contacts):
        bench = self.seams()
        groups = [
            sorted(g)
            for g in nx.connected_components(self.bonds)
            if len(g) > 1 and min(g) not in self.placed and self.owner[min(g)] == agent
        ]
        return {
            "actions": list(ACTIONS),
            **self.neighbour_inventory(agent, reserved),
            "bench_groups": sorted(groups),
            "seams": sorted(
                [
                    p
                    for p in bench
                    if self.owner[int(p[0].split(".")[0])] == agent
                    and int(p[0].split(".")[0]) not in self.placed
                ]
                + contacts
            ),
            "requests": [q for q in self.requests.values() if q["recipient"] == agent],
            "note": self.notes[agent],
        }

    def placement(self, a, b, agent, result, bench):
        source, target = (int(f.split(".")[0]) for f in (a, b))
        geometry = self.geometry
        if getattr(self, "public_cost_quotes", False) or getattr(self, "visible_placement", False):
            target_pose = self.poses[target] if bench else placed_pose(geometry, target)
            motion = snap_motion(geometry, self.faces, [a, b], self.poses, self.hands[agent],
                                 result, 0.2, visible_target=target_pose)
            return self.with_followers(source, motion)
        if bench:
            # Express the actual target bench pose in the vase frame expected by snap_motion.
            frame = pose_matrix(placed_pose(geometry, target)) @ np.linalg.inv(geometry[f"s{target}_pose"])
            shift = (
                np.linalg.inv(frame)
                @ pose_matrix(self.poses[target])
                @ np.linalg.inv(geometry[f"s{target}_pose"])
            )
            geometry = {
                **geometry,
                **{f"s{s}_pose": shift @ geometry[f"s{s}_pose"] for s in (source, target)},
            }
        motion = snap_motion(geometry, self.faces, [a, b], self.poses, self.hands[agent], result, 0.2)
        return self.with_followers(source, motion)

    def with_followers(self, source, motion):
        base = np.linalg.inv(pose_matrix(self.poses[source]))
        followers = {
            str(s): (base @ pose_matrix(self.poses[s])).tolist() for s in self.group(source) if s != source
        }
        return {"shard": source, "motion": motion, "followers": followers}

    def transfer(self, source, receiver, actor, single=False):
        group = [source] if single else self.group(source)
        occupied = [p[:2] for s, p in self.poses.items() if s not in self.placed and s not in group]
        occupied.extend(self.reserved_spots.values())
        centre = self.stations[receiver][:2]
        # Place on the receiving bench with clearance from occupied and reserved spots.
        for radius in range(8):
            spots = max(1, 6 * radius)
            for i in range(spots):
                xy = centre + radius * 0.09 * np.array(
                    [math.cos(i * math.tau / spots), math.sin(i * math.tau / spots)]
                )
                if all(np.linalg.norm(xy - p) > 0.065 for p in occupied):
                    z = (
                        0.005
                        - Rotation.from_quat(self.poses[source][3:])
                        .apply(self.geometry[f"s{source}_V"])[:, 2]
                        .min()
                    )
                    end = [*xy, z, *self.poses[source][3:]]
                    self.reserved_spots[source] = xy
                    motion = carry_motion(self.poses[source], end, self.hands[actor])
                    if single:
                        return {"shard": source, "motion": motion, "followers": {}}
                    return self.with_followers(source, motion)
        raise Conflict("receiving bench has no free position")

    def settle(self, event):
        motion, source = event["motion"], event["shard"]
        self.hands[event["agent"]] = motion["end_hand"]
        for segment in reversed(motion["segments"]):
            if "rotation" in segment:
                self.poses[source] = [*segment["points"][-1], *segment["rotation"][-1]]
                break
        for s, rel in event.get("followers", {}).items():
            self.poses[int(s)] = pose_list(pose_matrix(self.poses[source]) @ rel)
        self.reserved_spots.pop(source, None)

    def plan(self, agent, reply, held, exposed, reserved, busy, contacts, verify, message_sent):
        """Validate a single authored action. Locks and state changes commit only after validation."""
        kind = reply.get("action")
        a, b = reply.get("source"), reply.get("target")
        n, rid = reply.get("neighbour"), reply.get("request")
        event = {"kind": kind, "agent": agent, "locks": [], "participants": [agent], "duration": 0.05}
        outcome = True

        def require(condition, reason):
            if not condition:
                raise ValueError(reason)

        def shard(value):
            require(
                isinstance(value, str) and value.isascii() and value.isdigit(), "source must be a shard ID"
            )
            return int(value)

        def loose(s, holder):
            return self.owner.get(s) == holder and s not in self.placed and s not in reserved

        def named_pair():
            require(
                isinstance(a, str) and isinstance(b, str) and a in self.faces and b in self.faces,
                "name two existing face IDs",
            )
            x, y = (int(f.split(".")[0]) for f in (a, b))
            require(x != y, "faces must belong to different shards")
            return x, y

        def neighbour():
            require(type(n) is int and n in self.neighbours[agent], "name one of your neighbours")

        busy_faces = {f for pair in self.seams() for f in pair}
        require(kind in ACTIONS, "select a listed action; waiting is unavailable")
        if kind == "message":
            require(message_sent, "supply nonempty text and a reachable recipient")
            event["kind"] = "communicate"
        elif kind in ("fit", "snap", "join", "request_compare", "check"):
            x, y = named_pair()
            event["pair"] = [a, b]
            if kind == "check":
                visible = self.observed(agent, reserved, set(), contacts)["seams"]
                require(any(set(p) == {a, b} for p in visible), "choose a visible attached seam")
                event["duration"] = 0.2
                if self.trace_inspection:
                    pose = placed_pose(self.geometry, x) if x in self.placed else self.poses[x]
                    end = (
                        pose[:3]
                        + Rotation.from_quat(pose[3:]).apply(self.faces[a]["centroid_m"])
                        + np.array([0, 0, 0.05])
                    )
                    distance = np.linalg.norm(end - self.hands[agent])
                    reach = duration(distance, 0)
                    event.update(
                        shard=x,
                        motion={
                            "duration": reach + 0.2,
                            "end_hand": end.tolist(),
                            "reach_m": distance,
                            "carry_m": 0.0,
                            "rotation_rad": 0.0,
                            "segments": [
                                {"duration": reach, "points": [self.hands[agent], end.tolist()]},
                                {"duration": 0.2, "points": [end.tolist()]},
                            ],
                        },
                    )
            else:
                require(a in held and loose(x, agent), "source face must be held and available")
                if kind == "request_compare":
                    neighbour()
                    require(
                        b in held or b in exposed or loose(y, n), "target unavailable for this comparison"
                    )
                    event.update(recipient=n, request_kind=kind)
                elif kind == "fit":
                    require(
                        (b in held or b in exposed) and y not in reserved and b not in reserved,
                        "fit target must be held or exposed and available",
                    )
                    event["duration"] = 0.2
                else:
                    bench = kind == "join"
                    require(a not in busy_faces and b not in busy_faces, "face already joined")
                    require(
                        (b in held and loose(y, agent) and y not in self.group(x)) if bench else b in exposed,
                        "choose a free face on a separate owned group for join, or on the vase for snap",
                    )
                    if b in reserved or y in reserved:
                        raise Conflict("target reserved")
                    locks = self.group(x) + (self.group(y) if bench else [b])
                    if any(k in reserved for k in locks):
                        raise Conflict("group reserved")
                    outcome = verify("snap", [a, b], agent)
                    event.update(self.placement(a, b, agent, outcome, bench), locks=locks)
        elif kind in ("give", "request_give", "request_receive", "split"):
            x = shard(a)
            event["shard"] = x
            if kind == "split":
                require(loose(x, agent) and len(self.group(x)) > 1, "choose one of your joined shards")
                event["locks"] = self.group(x)
                event["duration"] = 0.3 + duration(
                    np.linalg.norm(np.asarray(self.poses[x][:3]) - self.hands[agent]), 0
                )
                if self.trace_inspection:
                    event.update(self.transfer(x, agent, agent, single=True))
            else:
                neighbour()
                holder, receiver = (n, agent) if kind == "request_receive" else (agent, n)
                if not loose(x, holder):
                    raise AdmissionError("specified owner does not hold the available shard")
                event.update(holder=holder, receiver=receiver, recipient=n)
                if kind == "give":
                    event.update(self.transfer(x, receiver, agent), locks=self.group(x))
                else:
                    event["request_kind"] = kind
        else:
            require(
                type(rid) is int and rid in self.requests and self.requests[rid]["recipient"] == agent,
                "name one of your incoming request IDs",
            )
            q = self.requests[rid]
            event.update(request=rid, requester=q["requester"])
            if kind == "accept_compare":
                require(q["kind"] == "request_compare", "request is not a comparison")
                x, y = [int(f.split(".")[0]) for f in q["pair"]]
                require(
                    loose(x, q["requester"])
                    and (loose(y, q["requester"]) or loose(y, agent) or q["pair"][1] in exposed),
                    "requested pair is no longer available",
                )
                event.update(pair=q["pair"], duration=0.2)
            elif kind == "accept_transfer":
                require(q["kind"] in ("request_receive", "request_give", "request_piece"), "request is not a transfer")
                x = shard(a) if q["kind"] == "request_piece" else q["shard"]
                holder, receiver = q["holder"], q["receiver"]
                require(loose(x, holder), "requested shard is no longer held by its sender")
                require(holder == agent or holder not in busy, "sender is currently busy")
                if getattr(self, "handoffs", False):
                    require(not reserved.intersection(self.group(x)), "bench group is in motion")
                event.update(
                    shard=x,
                    holder=holder,
                    receiver=receiver,
                    locks=self.group(x),
                    participants=sorted({agent, holder}),
                    mover=holder,
                )
                event.update(self.transfer(x, receiver, holder))
            del self.requests[rid]
        if "motion" in event:
            event["duration"] = event["motion"]["duration"]
        if "request_kind" in event:
            event["request"] = self.next_request
            self.next_request += 1
        return event, outcome

    def complete(self, e, result, evidence, inbox, failures, occupied, measure):
        agent, kind = e["agent"], e["kind"]
        if "motion" in e:
            self.settle({**e, "agent": e.get("mover", agent)})
        if "request_kind" in e:
            q = {k: e[k] for k in ("pair", "shard", "holder", "receiver", "recipient", "request") if k in e}
            q.update(kind=kind, requester=agent)
            self.requests[e["request"]] = q
            inbox[e["recipient"]].append(q)
        elif kind in ("give", "accept_transfer"):
            for s in self.group(e["shard"]):
                self.owner[s] = e["receiver"]
            notice = {"received_shard": e["shard"], "from": e["holder"]}
            if getattr(self, "structured_receipts", False):
                notice = {"type": "ownership_notice", "status": "received", "shard": e["shard"],
                          "from": e["holder"], "to": e["receiver"]}
                if "request" in e:
                    notice["request"] = e["request"]
            inbox[e["receiver"]].append(notice)
        elif kind == "split":
            self.bonds.remove_edges_from(list(self.bonds.edges(e["shard"])))
        elif kind in ("fit", "accept_compare"):
            a, b = e["pair"]
            result = measure(agent, a, b)
            evidence[agent][a, b] = result
            if kind == "accept_compare":
                inbox[e["requester"]].append({"comparison_by": agent, "pair": [a, b], "reading": result})
        elif kind in ("snap", "join"):
            a, b = e["pair"]
            x, y = (int(f.split(".")[0]) for f in (a, b))
            if result and kind == "snap":
                self.placed.update(self.group(x))
                occupied.update((a, b))
            elif result:
                self.bonds.add_edge(x, y, pair=[a, b])
            elif kind == "snap":
                failures[agent].append([a, b])
        elif kind == "decline":
            inbox[e["requester"]].append({"declined": e["request"], "by": agent})
        inbox[agent].append(
            {k: e[k] for k in ("kind", "pair", "shard", "request") if k in e} | {"result": result}
        )
        return result
