"""Deterministic travel times and poses for the logical table."""
import math

import numpy as np
from scipy.spatial.transform import Rotation

R_WV = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
HAND_SPEED = 0.6
HAND_ACCEL = 2.5
ROT_SPEED = 6.0
SPEED_FACTOR = 2.0


def duration(distance, angle, speed=HAND_SPEED * SPEED_FACTOR,
             acceleration=HAND_ACCEL * SPEED_FACTOR ** 2, rotation=ROT_SPEED * SPEED_FACTOR):
    """Minimum-jerk timing subject to peak linear and angular motion limits."""
    if distance <= 1e-9 and angle <= 1e-9:
        return 0.0
    return max(1.875 * distance / speed, math.sqrt(5.774 * distance / acceleration),
               1.875 * angle / rotation, 0.05)


def station_layout(count, ownership, seed, geometry):
    rng = np.random.default_rng(seed)
    stations = {}
    spots = {}
    for agent in range(count):
        theta = math.tau * agent / count
        radial = np.array([math.cos(theta), math.sin(theta), 0.])
        tangent = np.array([-radial[1], radial[0], 0.])
        station = 0.58 * radial
        stations[agent] = (station + [0, 0, 0.15]).tolist()
        capacity = sum(a == agent for a in ownership.values()) + 4
        cols = max(3, math.ceil(math.sqrt(capacity * 1.5)))
        rows = math.ceil(capacity / cols)
        spots[agent] = [station + tangent * (j - (cols - 1) / 2) * 0.10
                        + radial * (i - (rows - 1) / 2) * 0.10
                        for i in range(rows) for j in range(cols)]
    used = []
    initial = {}
    for shard, agent in sorted(ownership.items()):
        point = next((p for p in spots[agent] if all(np.linalg.norm(p - q) > 0.05 for q in used)), None)
        if point is None:
            raise ValueError("logical table has no unused bench spot")
        used.append(point)
        orientation = Rotation.random(random_state=rng)
        height = 0.005 - orientation.apply(geometry[f"s{shard}_V"])[:, 2].min()
        initial[shard] = [*(point + [0, 0, height]), *orientation.as_quat()]
    return stations, initial


def placed_pose(geometry, shard):
    pose = geometry[f"s{shard}_pose"]
    return [*(R_WV @ pose[:3, 3]), *Rotation.from_matrix(R_WV @ pose[:3, :3]).as_quat()]


def snap_motion(geometry, descriptors, pair, initial, hand, match, check_seconds):
    a, b = pair
    source, target = (int(face.split(".")[0]) for face in pair)
    start = np.asarray(initial[source][:3])
    start_rot = Rotation.from_quat(initial[source][3:])
    target_pose = placed_pose(geometry, target)
    target_rot = Rotation.from_quat(target_pose[3:])
    normal = target_rot.apply(descriptors[b]["normal"])
    if match:
        final = placed_pose(geometry, source)
        end, end_rot = np.asarray(final[:3]), Rotation.from_quat(final[3:])
    else:
        align, _ = Rotation.align_vectors([-normal], [start_rot.apply(descriptors[a]["normal"])])
        end_rot = align * start_rot
        end = (np.asarray(target_pose[:3]) + target_rot.apply(descriptors[b]["centroid_m"])
               + 0.002 * normal - end_rot.apply(descriptors[a]["centroid_m"]))
        end[2] = max(end[2], 0.005 - end_rot.apply(geometry[f"s{source}_V"])[:, 2].min())
    approach = end + 0.03 * normal
    points = np.array([start, start + [0, 0, 0.08], approach + [0, 0, 0.02], approach, end])
    reach = float(np.linalg.norm(start - hand))
    carry = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
    turn = float((start_rot.inv() * end_rot).magnitude())
    reach_s, carry_s = duration(reach, 0), duration(carry, turn)
    segments = [{"duration": reach_s, "points": [list(hand), start.tolist()]}]
    segments.append({"duration": 0.30, "points": [start.tolist()]})
    segments.append({"duration": carry_s, "points": points.tolist(),
                     "rotation": [start_rot.as_quat().tolist(), end_rot.as_quat().tolist()]})
    segments.append({"duration": check_seconds, "points": [end.tolist()]})
    if not match:
        segments.append({"duration": carry_s, "points": points[::-1].tolist(),
                         "rotation": [end_rot.as_quat().tolist(), start_rot.as_quat().tolist()]})
    segments.append({"duration": 0.20, "points": [(end if match else start).tolist()]})
    return {"duration": sum(s["duration"] for s in segments), "reach_m": reach, "carry_m": carry,
            "rotation_rad": turn, "segments": segments, "end_hand": (end if match else start).tolist()}
