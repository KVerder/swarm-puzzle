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


def aligned_face_pose(geometry, descriptors, pair, target_pose):
    """Hypothetical mating pose from just the two local contours and the visible target pose."""
    def frame(face, sign):
        shard, index = face.split(".")
        desc = descriptors[face]
        centre = np.asarray(desc["centroid_m"])
        normal = sign * np.asarray(desc["normal"])
        prefix = f"s{shard}_f{index}_"
        vertices = np.vstack([geometry[prefix + "seg0"], geometry[prefix + "seg1"]]) - centre
        tangent = vertices[np.argmax(np.linalg.norm(vertices, axis=1))]
        tangent = tangent - np.dot(tangent, normal) * normal
        tangent /= np.linalg.norm(tangent)
        return centre, np.column_stack([tangent, np.cross(normal, tangent), normal])

    a, source_frame = frame(pair[0], 1)
    b, target_frame = frame(pair[1], -1)
    target_rotation = Rotation.from_quat(target_pose[3:])
    rotation = target_rotation * Rotation.from_matrix(target_frame @ source_frame.T)
    centre = np.asarray(target_pose[:3]) + target_rotation.apply(b) - rotation.apply(a)
    return [*centre, *rotation.as_quat()]


def snap_motion(geometry, descriptors, pair, initial, hand, match, check_seconds, *, visible_target=None):
    a, b = pair
    source, target = (int(face.split(".")[0]) for face in pair)
    start = np.asarray(initial[source][:3])
    start_rot = Rotation.from_quat(initial[source][3:])
    target_pose = placed_pose(geometry, target) if visible_target is None else visible_target
    target_rot = Rotation.from_quat(target_pose[3:])
    normal = target_rot.apply(descriptors[b]["normal"])
    if match:
        final = (placed_pose(geometry, source) if visible_target is None else
                 aligned_face_pose(geometry, descriptors, pair, target_pose))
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


def inspection_motion(poses, geometry, faces, hand, a, b, source_group, on_vase):
    """Estimate a local visual comparison from the actual source pose and the sightline to the target."""
    x, y = (int(v.split(".")[0]) for v in (a, b))
    # Lift and tilt the source locally toward the target for line-of-sight inspection.
    # Unlike a snap, no shard crosses the table and no seam is seated.
    start = poses[x]
    xyz = np.asarray(start[:3])
    r0 = Rotation.from_quat(start[3:])
    target = placed_pose(geometry, y) if on_vase else poses[y]
    sight = np.asarray(target[:3]) + Rotation.from_quat(target[3:]).apply(faces[b]["centroid_m"]) - xyz
    direction = r0.apply(faces[a]["normal"])
    axis = np.cross(direction, sight)
    angle = 0.0
    if np.linalg.norm(axis) > 1e-9:
        angle = min(math.radians(18), math.atan2(np.linalg.norm(axis), np.dot(direction, sight)))
        tilt = Rotation.from_rotvec(angle * axis / np.linalg.norm(axis)) * r0
    else:
        tilt = r0
    # Clear the table for all vertices of the tilted assembly.
    vertices = []
    for shard in source_group:
        p = poses[shard]
        world = Rotation.from_quat(p[3:]).apply(geometry[f"s{shard}_V"]) + p[:3]
        vertices.extend(r0.inv().apply(world - xyz))
    lift = max(0.025, 0.006 - xyz[2] - tilt.apply(vertices)[:, 2].min())
    top = (xyz + [0, 0, lift]).tolist()
    reach = float(np.linalg.norm(xyz - hand))
    travel = duration(lift, angle)
    segments = [
        {"duration": duration(reach, 0), "points": [hand, start[:3]]},
        {"duration": travel, "points": [start[:3], top], "rotation": [start[3:], tilt.as_quat().tolist()]},
        {"duration": 0.12, "points": [top]},
        {"duration": travel, "points": [top, start[:3]], "rotation": [tilt.as_quat().tolist(), start[3:]]},
    ]
    return dict(
        segments=segments,
        duration=sum(s["duration"] for s in segments),
        reach_m=reach,
        carry_m=2 * lift,
        rotation_rad=2 * angle,
        end_hand=start[:3],
    )
