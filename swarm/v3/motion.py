"""Private, deterministic handling time for V3's simulated-seconds experiment.

A table plans independent, actor-local movements from the same opening state.
Only commit plans that finish by the cutoff. Keep the plan and even its end
time out of prompts until completion, since a failed placement travels back.

Units are metres, radians and integer microseconds. Poses use the piece's
assembled centroid as local origin, with local axes parallel to the finished
vase. The jig supports arbitrary orientations and each seat has indexed
landing pads. This is a kinematic cost model with no collision or grip solver.
"""

import hmac
import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy.spatial.transform import Rotation

from swarm.motion import duration

if TYPE_CHECKING:
    from .puzzle import Puzzle

Point = tuple[float, float, float]
Quaternion = tuple[float, float, float, float]
IDENTITY: Quaternion = (0.0, 0.0, 0.0, 1.0)

INSPECT_US = 120_000
PICKUP_US = 300_000
TEST_US = 200_000
RELEASE_US = 200_000


@dataclass(frozen=True)
class Pose:
    center: Point
    quat: Quaternion


@dataclass(frozen=True)
class Move:
    actor: int
    kind: str
    generation: int
    start_hand: Point
    end_hand: Point
    phases: tuple[tuple[str, int], ...]
    path: tuple[Point, ...] = ()
    angle_rad: float = 0.0
    poses: tuple[tuple[int, Pose], ...] = ()

    @property
    def duration_us(self) -> int:
        return sum(t for _, t in self.phases)

    def to_dict(self) -> dict:
        """Private replay record. 'path' is outbound. For a return, reverse it."""
        return {
            "actor": self.actor,
            "kind": self.kind,
            "generation": self.generation,
            "start_hand": list(self.start_hand),
            "end_hand": list(self.end_hand),
            "duration_us": self.duration_us,
            "phases": [{"name": k, "us": v} for k, v in self.phases],
            "path": [list(x) for x in self.path],
            "angle_rad": self.angle_rad,
            "poses": [
                {"piece": p, "center": list(q.center), "quat": list(q.quat)} for p, q in self.poses
            ],
        }


def _time_us(a: Point, b: Point, angle: float = 0.0) -> int:
    # V2 minimum-jerk speed and acceleration limits. Use a separate stop at
    # each corner. Rotation and translation during the carry may overlap.
    return math.ceil(duration(math.dist(a, b), angle) * 1_000_000)


def _orientation(key: bytes) -> Quaternion:
    """Uniform random rotation from three independently addressed 53-bit fractions."""
    u, v, w = ((int.from_bytes(key[i : i + 8], "big") >> 11) / 2**53 for i in (0, 8, 16))
    a, b = math.sqrt(1 - u), math.sqrt(u)
    return (
        a * math.sin(math.tau * v),
        a * math.cos(math.tau * v),
        b * math.sin(math.tau * w),
        b * math.cos(math.tau * w),
    )


def _align(source, target) -> Rotation:
    """Rotate a candidate face to oppose the target normal, with minimal twist."""
    a, b = np.asarray(source, dtype=float), -np.asarray(target, dtype=float)
    axis = np.cross(a, b)
    sine = np.linalg.norm(axis)
    cosine = float(a @ b)
    if sine > 1e-12:
        return Rotation.from_rotvec(axis * (math.atan2(sine, cosine) / sine))
    if cosine >= 0:
        return Rotation.identity()
    # The normals are antipodal. Resolve the otherwise free axis deterministically.
    axis = np.cross(a, np.eye(3)[np.argmin(np.abs(a))])
    return Rotation.from_rotvec(axis * (math.pi / np.linalg.norm(axis)))


class Table:
    """Motion state only. The game owns legality, reservations and outcomes."""

    def __init__(
        self,
        puzzle: "Puzzle",
        hands: list[Point],
        poses: list[Pose],
        stations: list[float],
        slots: list[dict[int, int]],
    ):
        self.puzzle = puzzle
        self.hands = hands
        self.poses = poses
        self._stations = stations
        self._slots = slots
        self._generation = [0] * puzzle.players

    @classmethod
    def from_puzzle(cls, puzzle: "Puzzle", seed: int) -> "Table":
        key = seed.to_bytes(8, "big")

        def draw(purpose):
            return hmac.digest(key, f"v3/motion/{purpose}".encode("ascii"), "sha256")

        # The physical permutation is paired across all cells, independent of
        # the latent graph partition. Do not infer seats from actor IDs.
        order = sorted(range(puzzle.players), key=lambda i: draw(f"seat/{i}"))
        stations = [math.tau * order.index(i) / puzzle.players for i in range(puzzle.players)]
        hands = [(0.58 * math.cos(t), 0.58 * math.sin(t), 0.28) for t in stations]
        poses = [Pose(tuple(map(float, p)), IDENTITY) for p in puzzle.centers]
        loose = [p for p, owner in enumerate(puzzle.owner) if owner >= 0]
        slots = []
        for actor in range(puzzle.players):
            ordering = sorted(loose, key=lambda p: draw(f"slot/{actor}/{p}"))
            slots.append({p: j for j, p in enumerate(ordering)})
        table = cls(puzzle, hands, poses, stations, slots)
        for p in loose:
            center = table._pad(puzzle.owner[p], p)
            poses[p] = Pose(center, _orientation(draw(f"orientation/{p}")))
        return table

    def _pad(self, actor: int, piece: int, split: bool = False) -> Point:
        # Each source ID gets a distinct landing position per recipient.
        # Multiple simultaneous gifts require no lock on the receiver.
        row, col = divmod(self._slots[actor][piece], 3)
        r, t = 0.48 + row * 0.03 + (0.015 if split else 0.0), (col - 1) * 0.065
        theta = self._stations[actor]
        c, s = math.cos(theta), math.sin(theta)
        return (c * r - s * t, s * r + c * t, 0.16)

    def _fit(self, source: int, target: int, success: bool) -> tuple[Pose, Point]:
        """Pose of the source centroid at contact and a short approach point."""
        p = self.puzzle
        x, y = p.shard[source], p.shard[target]
        base = self.poses[y]
        rotation = Rotation.from_quat(base.quat)
        if success:
            # Exact mates use the same assembled-to-world transform.
            offset = np.subtract(p.centers[x], p.centers[y])
            end = np.asarray(base.center) + rotation.apply(offset)
            pose = Pose(tuple(map(float, end)), base.quat)
        else:
            # For a wrong pair, align only the two proposed faces. Do not
            # transport the source to its true position on the opposite side.
            incoming = rotation * _align(p.normals[source], p.normals[target])
            contact = base.center + rotation.apply(np.subtract(p.face_centers[target], p.centers[y]))
            end = contact - incoming.apply(np.subtract(p.face_centers[source], p.centers[x]))
            end[2] = max(0.005, end[2])
            pose = Pose(tuple(map(float, end)), tuple(map(float, incoming.as_quat())))
        approach = end + 0.03 * rotation.apply(p.normals[target])
        approach[2] = max(0.005, approach[2])
        return pose, tuple(map(float, approach))

    def plan(self, actor: int, work: dict, members: Iterable[int], success: bool = True) -> Move:
        """Plan already admitted physical work. Never mutate state or advance time."""
        kind = work["kind"]
        hand = self.hands[actor]
        generation = self._generation[actor]
        if kind == "inspect":
            # Stationary optical measurement. No reach, travel, or decision cost.
            return Move(actor, kind, generation, hand, hand, (("observe", INSPECT_US),))

        fit = kind in {"join", "snap"}
        if fit:
            piece = self.puzzle.shard[work["source"]]
            destination, approach = self._fit(work["source"], work["target"], success)
        elif kind in {"give", "split"} and success:
            piece = work["piece"]
            station = work["to"] if kind == "give" else actor
            center = self._pad(station, piece, kind == "split")
            destination, approach = Pose(center, self.poses[piece].quat), center
        else:
            raise ValueError("unrecognized or unadmitted physical work")
        group = tuple(sorted(members))
        if piece not in group or len(set(group)) != len(group) or (kind == "split" and len(group) != 1):
            raise ValueError("wrong moving group")

        start = self.poses[piece]
        end = destination.center
        turn = Rotation.from_quat(destination.quat) * Rotation.from_quat(start.quat).inv()
        angle = float(turn.magnitude())
        high = max(start.center[2], approach[2], end[2]) + 0.08
        lift = (start.center[0], start.center[1], high)
        over = (approach[0], approach[1], high)
        path = (start.center, lift, over, approach) + ((end,) if fit else ())
        carry_us = (
            _time_us(start.center, lift)
            + _time_us(lift, over, angle)
            + _time_us(over, approach)
            + _time_us(approach, end)
        )
        phases = [("reach", _time_us(hand, start.center)), ("pickup", PICKUP_US), ("carry", carry_us)]
        if fit:
            phases.append(("test", TEST_US))
        if not success:
            phases.append(("return", carry_us))
        phases.append(("release", RELEASE_US))

        poses = []
        if success:
            for p in group:
                if p == piece:
                    poses.append((p, destination))
                    continue
                held = self.poses[p]
                relative = np.subtract(held.center, start.center)
                center = end + turn.apply(relative)
                quat = (turn * Rotation.from_quat(held.quat)).as_quat()
                poses.append((p, Pose(tuple(map(float, center)), tuple(map(float, quat)))))
        return Move(
            actor,
            kind,
            generation,
            hand,
            end if success else start.center,
            tuple(phases),
            path,
            angle,
            tuple(poses),
        )

    def commit(self, move: Move) -> None:
        """Apply only after the scheduler reaches this plan's completion time."""
        if self._generation[move.actor] != move.generation:
            raise ValueError("stale motion plan")
        self._generation[move.actor] += 1
        self.hands[move.actor] = move.end_hand
        for p, pose in move.poses:
            self.poses[p] = pose
