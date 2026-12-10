"""Physical time for the world engine: a PyBullet table scene in which every engine action is
carried out as a motion of real rigid bodies, and that motion decides how long the action takes.

Scene (z up, metres): a round table; the vase stands at the centre (anchors fixed at their true
pose; vase frame y-up -> world z-up); each agent has a workstation on a circle around it where
its shards start, dropped and settled under gravity. Every agent has one hand.

Timing model. On resolution, `on_action` plans the motion from the current physical positions
and returns how long the agent (and, for a joint compare, its partner) is busy:
- moving the hand or a carried shard follows a minimum-jerk profile, the standard model of
  human point-to-point reaching (Flash & Hogan 1985, J Neurosci 5:1688,
  https://doi.org/10.1523/JNEUROSCI.05-07-01688.1985); duration is the shortest one that respects
  peak speed, peak acceleration and peak rotation speed (`PhysicsConfig`);
- a fit = fetch the shard (putting down whatever is in the hand first), carry it to the other
  shard, hold the two faces together for `t_check`; a snap carries it to the solved pose and
  lets go; a give carries it to the neighbour's station; a joint compare makes the helper put
  down what it holds and bring its hand over, and both hold until the check is done.
Execution. Carried shards are dragged by a force-limited constraint along the planned path and
collide with the table (not with loose shards, which they pass over, nor with the vase pieces,
whose exact fit the engine's geometry decides). Loose shards collide with each other, the table
and the vase. If a held shard has not reached its target when the planned
time is up (blocked), the agent stays busy one more tick at a time (`World.extend_busy`, logged
and replayed), up to `max_extend_s`.
The engine stays the authority on game rules and placement; physics decides durations and what
is seen. Values in `PhysicsConfig` are assumptions [INFERENCE], not measurements.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pybullet as pb
from scipy.spatial.transform import Rotation as Rot

from .engine import World

# vase frame (y up) -> world (z up): rotate +90 deg about x
R_WV = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])

G_TABLE, G_LOOSE, G_VASE, G_CARRIED, G_GHOST = 1, 2, 4, 8, 16
MASK = {G_GHOST: 0,       # bench-group members follow their group's root and collide with nothing
        G_LOOSE: G_TABLE | G_LOOSE | G_VASE | G_CARRIED,
        G_VASE: G_LOOSE,
        G_CARRIED: G_TABLE}   # carried shards pass through loose ones: pushing piles around blocked
                              # nearly every motion in the first test (WORKLOG 2026-12-10)


@dataclass
class PhysicsConfig:
    tick_s: float = 0.1            # seconds of physical time per engine tick
    sim_hz: int = 240
    table_radius: float = 0.95
    station_radius: float = 0.58
    spot_spacing: float = 0.10
    hand_speed: float = 0.6        # m/s peak, human baseline [INFERENCE: unhurried reaching]
    hand_accel: float = 2.5        # m/s^2 peak, human baseline
    rot_speed: float = 6.0         # rad/s peak (wrist), human baseline
    speed_factor: float = 2.0      # hands move this many times faster than the human baseline
                                   # (user, 2026-12-10: 2x). Speeds scale by f, accelerations by
                                   # f^2, so every motion takes 1/f of the human time.
    t_grasp: float = 0.3           # s to pick a shard up
    t_release: float = 0.2         # s to put it down
    t_check: float = 0.8           # s holding two faces together to judge the fit
    t_inspect: float = 0.5         # s looking at a seam of attached pieces (check)
    t_glue: float = 0.4            # s fixing two pieces together on the bench (join)
    lift: float = 0.08             # m, lift off the table before travelling
    approach: float = 0.03         # m, final approach along the target face normal
    hover: float = 0.002           # m, gap kept between faces during a check
    density: float = 2000.0        # kg/m^3, fired clay
    max_force: float = 60.0        # N, grip constraint
    track_tol: float = 0.005       # m, a held shard counts as arrived within this
    max_extend_s: float = 2.0      # s, extra busy time allowed for a blocked motion
    seed: int = 0


def minjerk_duration(dist: float, angle: float, c: PhysicsConfig) -> float:
    """Shortest min-jerk duration with peak speed <= hand_speed (peak = 1.875 L/T), peak
    acceleration <= hand_accel (peak = 5.774 L/T^2) and peak rotation speed <= rot_speed."""
    if dist <= 1e-9 and angle <= 1e-9:
        return 0.0
    f = c.speed_factor
    return max(1.875 * dist / (c.hand_speed * f), math.sqrt(5.774 * dist / (c.hand_accel * f * f)),
               1.875 * angle / (c.rot_speed * f), 0.05)


def minjerk_s(tau: float) -> float:
    tau = min(max(tau, 0.0), 1.0)
    return tau ** 3 * (10 - 15 * tau + 6 * tau ** 2)


def _path_point(pts: np.ndarray, s: float) -> np.ndarray:
    """Point at arc-length fraction s along a polyline."""
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    L = seg.sum()
    if L < 1e-12:
        return pts[-1].copy()
    d = s * L
    for k, l in enumerate(seg):
        if d <= l or k == len(seg) - 1:
            u = 0.0 if l < 1e-12 else min(d / l, 1.0)
            return pts[k] + u * (pts[k + 1] - pts[k])
        d -= l
    return pts[-1].copy()


def _angle(q0, q1) -> float:
    return float((Rot.from_quat(q0).inv() * Rot.from_quat(q1)).magnitude())


def _slerp(q0, q1, s) -> np.ndarray:
    r0 = Rot.from_quat(q0)
    rel = (r0.inv() * Rot.from_quat(q1)).as_rotvec()
    return (r0 * Rot.from_rotvec(s * rel)).as_quat()


@dataclass
class Seg:
    t0: float
    t1: float
    kind: str                       # "hand" | "carry" | "event"
    sid: int | None = None
    pts: np.ndarray | None = None
    q0: np.ndarray | None = None
    q1: np.ndarray | None = None
    event: str | None = None        # grasp | release | place | unplace
    pose: tuple | None = None       # place: (pos, quat)
    started: bool = False


@dataclass
class HandState:
    station: np.ndarray
    hand: np.ndarray
    holding: int | None = None
    plan_end: float = 0.0
    segs: list = field(default_factory=list)
    track: tuple | None = None      # (sid, pos, quat) the held shard should be at
    extended: float = 0.0           # extension used for the current action


class PhysicalTable:
    def __init__(self, world: World, cfg: PhysicsConfig | None = None, gui: bool = False, vase=None):
        """`vase` (asset.load_vase of the original model): render shards with the model's own
        texture and smooth normals. Without it, flat per-triangle colours (palette)."""
        self.w = world
        self.vase = vase
        self.c = cfg or PhysicsConfig()
        self.pz = world.pz
        self.rng = np.random.default_rng(self.c.seed)
        self.cid = pb.connect(pb.GUI if gui else pb.DIRECT)
        self.t = 0.0
        self.substeps = int(round(self.c.tick_s * self.c.sim_hz))
        pb.setTimeStep(1.0 / self.c.sim_hz, physicsClientId=self.cid)
        pb.setGravity(0, 0, -9.81, physicsClientId=self.cid)
        self.body: dict[int, int] = {}
        self.mass: dict[int, float] = {}
        self.status: dict[int, str] = {}        # loose | carried | vase
        self.grip: dict[int, int] = {}          # sid -> constraint id
        self.home: dict[int, np.ndarray] = {}   # sid -> (x, y) spot on the table
        self.plan_pose: dict[int, tuple] = {}   # sid -> (pos, quat) after queued motions
        self.free_at: dict[int, float] = {}     # sid -> time it is let go by its last mover
        self.vase_T: dict[int, np.ndarray] = {}  # sid -> engine pose (vase frame) it was placed at;
                                                 # kept here because the engine clears it on remove
        self.place_events: list[tuple[int, int]] = []   # (tick, sid) when a shard physically lands
        self.n_extend = 0
        self.max_track_err = 0.0
        self.pgrp: dict[int, tuple] = {}      # plan time: sid -> (group root, pose in root frame)
        self.follow: dict[int, tuple] = {}    # live: non-root bench member -> (root, pose in root frame)
        self.frame_hook = None          # called every `frame_every` substeps (video frames)
        self.frame_every = 0
        self._sub = 0
        self._build_table()
        self._build_shards()
        n = world.n_agents
        self.hands: dict[int, HandState] = {}
        self._spots: dict[int, list] = {}
        for a in range(n):
            th = 2 * math.pi * a / n
            st = np.array([self.c.station_radius * math.cos(th), self.c.station_radius * math.sin(th), 0.0])
            self.hands[a] = HandState(station=st, hand=st + np.array([0, 0, 0.15]))
            self._spots[a] = self._station_spots(a, th)
        self._place_initial()
        self._settle(2.0)
        self._markers()

    # ------------------------------------------------------------ scene
    def _build_table(self):
        r = self.c.table_radius
        col = pb.createCollisionShape(pb.GEOM_CYLINDER, radius=r, height=0.04, physicsClientId=self.cid)
        vis = pb.createVisualShape(pb.GEOM_CYLINDER, radius=r, length=0.04, rgbaColor=[0.55, 0.42, 0.30, 1],
                                   physicsClientId=self.cid)
        self.table = pb.createMultiBody(0, col, vis, basePosition=[0, 0, -0.02], physicsClientId=self.cid)
        pb.setCollisionFilterGroupMask(self.table, -1, G_TABLE, 0xFF, physicsClientId=self.cid)
        pb.changeDynamics(self.table, -1, lateralFriction=0.8, physicsClientId=self.cid)

    def _palette(self):
        """Per-triangle glaze colours through a small palette texture (PyBullet meshes take one
        texture, not per-vertex colours). Colours quantised to 5 bits per channel."""
        import tempfile

        from PIL import Image
        cols = np.concatenate([s.face_colours for s in self.pz.shards]).astype(int) // 8
        keys = np.unique(cols[:, 0] * 1024 + cols[:, 1] * 32 + cols[:, 2])
        n = int(math.ceil(math.sqrt(len(keys))))
        tex = np.zeros((n, n, 3), np.uint8)
        for k, u in enumerate(keys):
            tex[k // n, k % n] = np.array([u // 1024, (u // 32) % 32, u % 32]) * 8 + 4
        self._tmp = tempfile.TemporaryDirectory()
        path = f"{self._tmp.name}/palette.png"
        Image.fromarray(tex).resize((n * 4, n * 4), Image.NEAREST).save(path)
        return pb.loadTexture(path, physicsClientId=self.cid), {int(u): k for k, u in enumerate(keys)}, n

    def _textured(self):
        """The original model's texture plus a clay strip (for break faces) below it."""
        import tempfile

        from PIL import Image

        from .asset import CLAY_RGB
        tex = self.vase.texture[:, :, :3]
        H, W = tex.shape[:2]
        strip = 16
        img = np.concatenate([tex, np.tile(np.array(CLAY_RGB, np.uint8), (strip, W, 1))], axis=0)
        self._tmp = tempfile.TemporaryDirectory()
        path = f"{self._tmp.name}/vase_texture.png"
        Image.fromarray(img).save(path)
        Ht = H + strip
        # original v (0 bottom .. 1 top of the HxW image) -> v in the taller image
        remap_v = lambda v: 1.0 - (1.0 - v) * H / Ht                     # noqa: E731
        clay_v = 1.0 - (H + strip / 2) / Ht
        return pb.loadTexture(path, physicsClientId=self.cid), remap_v, clay_v

    def _skin_uv_normals(self, s, remap_v, clay_v):
        """Per-corner UVs and normals (shard local frame) for unshared triangles. Skin
        triangles are pieces of original triangles: UVs and normals are interpolated from the
        original triangle that contains them. Break-face triangles: clay, flat normal."""
        import trimesh
        tm = self.vase.tex_mesh
        V = s.mesh.vertices[s.mesh.faces]                          # (n,3,3) local
        R, t = s.true_pose[:3, :3], s.true_pose[:3, 3]
        Vv = V @ R.T + t                                           # vase frame
        n = len(V)
        cut = np.zeros(n, bool)
        for f in s.faces:
            cut[f.tris] = True
        uv = np.zeros((n, 3, 2))
        nrm = np.zeros((n, 3, 3))
        fn = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
        fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        nrm[:] = fn[:, None, :]
        uv[:, :, 0] = 0.5
        uv[:, :, 1] = clay_v
        skin = np.where(~cut)[0]
        if len(skin):
            cp, dist, tri = trimesh.proximity.closest_point(tm, Vv[skin].mean(1))
            ok = dist < 1e-4
            skin, tri = skin[ok], tri[ok]
            F = tm.faces[tri]                                      # (k,3) original corners
            P = tm.vertices[F]                                     # (k,3,3)
            vn = np.asarray(tm.vertex_normals)[F]                  # (k,3,3)
            UV = self.vase.uv[F]                                   # (k,3,2)
            for c in range(3):
                bary = trimesh.triangles.points_to_barycentric(P, Vv[skin, c])
                u = (UV * bary[:, :, None]).sum(1)
                uv[skin, c, 0] = u[:, 0] % 1.0
                uv[skin, c, 1] = remap_v(u[:, 1] % 1.0)
                nv = (vn * bary[:, :, None]).sum(1) @ R             # vase -> local frame
                nrm[skin, c] = nv / (np.linalg.norm(nv, axis=1, keepdims=True) + 1e-12)
        return V.reshape(-1, 3), uv.reshape(-1, 2), nrm.reshape(-1, 3)

    def _build_shards(self):
        if self.vase is not None:
            tex, remap_v, clay_v = self._textured()
        else:
            tex, lut, n = self._palette()
        for s in self.pz.shards:
            if self.vase is not None:
                V, uv, nrm = self._skin_uv_normals(s, remap_v, clay_v)
            else:
                V = s.mesh.vertices[s.mesh.faces].reshape(-1, 3)
                q = s.face_colours.astype(int) // 8
                k = np.array([lut[int(a * 1024 + b * 32 + c)] for a, b, c in q])
                uv = np.repeat(np.stack([(k % n + 0.5) / n, 1 - (k // n + 0.5) / n], 1), 3, axis=0)
                fn = np.cross(V[1::3] - V[0::3], V[2::3] - V[0::3])
                fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
                nrm = np.repeat(fn, 3, axis=0)
            vis = pb.createVisualShape(pb.GEOM_MESH, vertices=V.tolist(), indices=list(range(len(V))),
                                       uvs=uv.tolist(), normals=nrm.tolist(), physicsClientId=self.cid)
            col = pb.createCollisionShape(pb.GEOM_MESH, vertices=s.mesh.vertices.tolist(), physicsClientId=self.cid)
            m = float(s.volume * self.c.density)
            b = pb.createMultiBody(m, col, vis, basePosition=[0, 0, -5 - s.id], physicsClientId=self.cid)
            pb.changeVisualShape(b, -1, textureUniqueId=tex, rgbaColor=[1, 1, 1, 1], physicsClientId=self.cid)
            pb.changeDynamics(b, -1, lateralFriction=0.7, physicsClientId=self.cid)
            self.body[s.id] = b
            self.mass[s.id] = m

    def _station_spots(self, a, th):
        """Grid of table spots in front of a station (tangential rows, radial columns)."""
        tang = np.array([-math.sin(th), math.cos(th), 0.0])
        rad = np.array([math.cos(th), math.sin(th), 0.0])
        st = self.c.station_radius * rad
        k = len(self.w.held(a)) + 4
        cols = max(3, int(math.ceil(math.sqrt(k * 1.5))))
        rows = int(math.ceil(k / cols))
        spots = []
        for i in range(rows):
            for j in range(cols):
                spots.append(st + tang * (j - (cols - 1) / 2) * self.c.spot_spacing
                             + rad * (i - (rows - 1) / 2) * self.c.spot_spacing)
        return spots

    def _free_spot(self, a) -> np.ndarray:
        used = [u for s, u in self.home.items() if self.status.get(s) != "vase"]
        for sp in self._spots[a]:
            if all(np.linalg.norm(sp[:2] - u[:2]) > 0.05 for u in used):
                return sp.copy()
        th = self.rng.uniform(0, 2 * math.pi)   # station full: next to it
        return self.hands[a].station + 0.2 * np.array([math.cos(th), math.sin(th), 0])

    def _set_group(self, sid, g):
        pb.setCollisionFilterGroupMask(self.body[sid], -1, g, MASK[g], physicsClientId=self.cid)

    def _place_initial(self):
        for sid, st in self.w.shards.items():
            b = self.body[sid]
            if st.placed:     # anchors
                self.vase_T[sid] = st.pose.copy()
                pos, quat = self.engine_pose_world(sid)
                pb.changeDynamics(b, -1, mass=0, physicsClientId=self.cid)
                pb.resetBasePositionAndOrientation(b, pos.tolist(), quat.tolist(), physicsClientId=self.cid)
                self._set_group(sid, G_VASE)
                self.status[sid] = "vase"
            else:
                sp = self._free_spot(st.owner)
                self.home[sid] = sp
                quat = Rot.random(random_state=int(self.rng.integers(2**31))).as_quat()
                pb.resetBasePositionAndOrientation(b, (sp + [0, 0, 0.07]).tolist(), quat.tolist(),
                                                   physicsClientId=self.cid)
                self._set_group(sid, G_LOOSE)
                self.status[sid] = "loose"
            self.free_at[sid] = 0.0

    def _settle(self, seconds):
        for _ in range(int(seconds * self.c.sim_hz)):
            pb.stepSimulation(physicsClientId=self.cid)

    def _markers(self):
        """Visual-only hand markers (no collision), one colour per agent."""
        import colorsys
        self.marker = {}
        n = len(self.hands)
        for a, h in self.hands.items():
            rgb = colorsys.hsv_to_rgb(a / max(n, 1), 0.75, 0.95)
            vis = pb.createVisualShape(pb.GEOM_SPHERE, radius=0.015, rgbaColor=[*rgb, 1], physicsClientId=self.cid)
            self.marker[a] = pb.createMultiBody(0, -1, vis, basePosition=h.hand.tolist(), physicsClientId=self.cid)
            dvis = pb.createVisualShape(pb.GEOM_CYLINDER, radius=0.03, length=0.002, rgbaColor=[*rgb, 1],
                                        physicsClientId=self.cid)
            out = h.station / max(np.linalg.norm(h.station), 1e-9) * (self.c.station_radius + 0.3)
            pb.createMultiBody(0, -1, dvis, basePosition=[out[0], out[1], 0.001], physicsClientId=self.cid)

    # ------------------------------------------------------------ poses
    def engine_pose_world(self, sid) -> tuple[np.ndarray, np.ndarray]:
        T = self.w.shards[sid].pose
        if T is None:                 # removed in the engine, maybe still on the vase physically
            T = self.vase_T[sid]
        return R_WV @ T[:3, 3], Rot.from_matrix(R_WV @ T[:3, :3]).as_quat()

    def live_pose(self, sid) -> tuple[np.ndarray, np.ndarray]:
        p, q = pb.getBasePositionAndOrientation(self.body[sid], physicsClientId=self.cid)
        return np.array(p), np.array(q)

    @staticmethod
    def _T(pq) -> np.ndarray:
        T = np.eye(4)
        T[:3, :3] = Rot.from_quat(pq[1]).as_matrix()
        T[:3, 3] = pq[0]
        return T

    @staticmethod
    def _PQ(T) -> tuple:
        return T[:3, 3].copy(), Rot.from_matrix(T[:3, :3]).as_quat()

    def _root(self, sid):
        return self.pgrp.get(sid, (sid, None))[0]

    def _pose(self, sid):
        r, rel = self.pgrp.get(sid, (sid, None))
        if r != sid:                                    # bench member: root pose o relative pose
            return self._PQ(self._T(self._pose(r)) @ rel)
        return self.plan_pose.get(sid) or self.live_pose(sid)

    def face_world(self, sid, fi, pose):
        f = self.pz.shards[sid].faces[fi]
        R = Rot.from_quat(pose[1]).as_matrix()
        return R @ f.centroid + pose[0], R @ f.normal

    def _test_pose(self, a, fa, target_pose, b, fb, lift=0.0):
        """Pose of shard a with face fa held against face fb of b (at target_pose): a is turned
        the least amount that makes the two face normals opposed; faces kept `hover` apart."""
        cb, nb = self.face_world(b, fb, target_pose)
        Ra = Rot.from_quat(self._pose(a)[1])
        f = self.pz.shards[a].faces[fa]
        v = Ra.apply(f.normal)
        align, _ = Rot.align_vectors([-nb], [v])
        R = align * Ra
        pos = cb + nb * self.c.hover - R.apply(f.centroid) + np.array([0, 0, lift])
        low = float((R.apply(self.pz.shards[a].mesh.vertices)[:, 2] + pos[2]).min())
        if low < 0.005:              # never into the table
            pos[2] += 0.005 - low
        return pos, R.as_quat(), nb

    # ------------------------------------------------------------ planning
    def _hand_to(self, a, t, p) -> float:
        h = self.hands[a]
        p = np.asarray(p, float)
        T = minjerk_duration(float(np.linalg.norm(p - h.hand)), 0.0, self.c)
        if T > 0:
            h.segs.append(Seg(t, t + T, "hand", pts=np.array([h.hand, p])))
        h.hand = p
        return t + T

    def _event(self, a, t, dur, event, sid, pose=None) -> float:
        self.hands[a].segs.append(Seg(t, t + dur, "event", sid=sid, event=event, pose=pose))
        return t + dur

    def _carry(self, a, t, sid, waypoints, q1) -> float:
        """Carry shard sid so that it ends at (waypoints[-1], q1); a bench member is moved by
        carrying its group root (all waypoints shifted by the final root offset)."""
        r, rel = self.pgrp.get(sid, (sid, None))
        if r != sid:
            Tr = self._T((np.asarray(waypoints[-1], float), np.asarray(q1))) @ np.linalg.inv(rel)
            off = Tr[:3, 3] - np.asarray(waypoints[-1], float)
            waypoints = [np.asarray(w, float) + off for w in waypoints]
            q1 = Rot.from_matrix(Tr[:3, :3]).as_quat()
            sid = r
        return self._carry_body(a, t, sid, waypoints, q1)

    def _carry_body(self, a, t, sid, waypoints, q1) -> float:
        p0, q0 = self._pose(sid)
        pts = np.array([p0] + [np.asarray(w, float) for w in waypoints])
        L = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
        T = minjerk_duration(L, _angle(q0, q1), self.c)
        self.hands[a].segs.append(Seg(t, t + T, "carry", sid=sid, pts=pts, q0=q0, q1=np.asarray(q1)))
        self.hands[a].hand = pts[-1]
        self.plan_pose[sid] = (pts[-1], np.asarray(q1))
        self.hands[a].track = (sid, pts[-1], np.asarray(q1))
        return t + T

    def _put_down(self, a, t) -> float:
        """Carry what the hand holds back to its spot on the table and let go."""
        h = self.hands[a]
        sid = h.holding
        if sid is None:
            return t
        p0 = self._pose(sid)[0]
        spot = self.home[sid] + np.array([0, 0, 0.05])
        t = self._carry(a, t, sid, [p0 + [0, 0, self.c.lift], spot + [0, 0, self.c.lift], spot], self._pose(sid)[1])
        t = self._event(a, t, self.c.t_release, "release", sid)
        h.holding = None
        h.track = None
        self.free_at[sid] = t
        self.plan_pose[sid] = (spot, self.plan_pose[sid][1])   # where it will lie (approx.)
        return t

    def _fetch(self, a, t, sid) -> float:
        h = self.hands[a]
        sid = self._root(sid)                           # a bench group is picked up by its root
        if h.holding == sid:
            return t
        t = self._put_down(a, t)
        t = max(t, self.free_at.get(sid, 0.0))
        t = self._hand_to(a, t, self._pose(sid)[0])
        t = self._event(a, t, self.c.t_grasp, "grasp", sid)
        h.holding = sid
        return t

    def _bring_face(self, a, t, sid, fa, b, fb) -> float:
        """Fetch sid and hold face fa against face fb of shard b (placed or on the table)."""
        t = self._fetch(a, t, sid)
        if self.w.is_placed(b):
            t = max(t, self.free_at.get(b, 0.0))     # b must physically be on the vase
            tp, lift = self.engine_pose_world(b), 0.0
        else:
            tp, lift = self._pose(b), 0.03
        pos, quat, nb = self._test_pose(sid, fa, tp, b, fb, lift)
        p0 = self._pose(sid)[0]
        app = pos + nb * self.c.approach
        return self._carry(a, t, sid, [p0 + [0, 0, self.c.lift], app + [0, 0, 0.02], app, pos], quat)

    def on_action(self, world: World, agent: int, action: tuple, res: dict) -> dict | None:
        now = world.tick * self.c.tick_s
        h = self.hands[agent]
        t = max(now, h.plan_end)
        h.extended = 0.0
        kind = action[0]
        busy: dict[int, float] = {}
        if kind == "fit":
            _, a, fa, b, fb = action
            t = self._bring_face(agent, t, a, fa, b, fb) + self.c.t_check
        elif kind == "snap":
            _, a, fa, b, fb = action
            if res.get("placed"):
                members = res.get("members", [a])
                for x in members:
                    self.vase_T[x] = world.shards[x].pose.copy()
                t = max(self._fetch(agent, t, a), self.free_at.get(b, 0.0))
                pos, quat = self.engine_pose_world(a)
                _, nb = self.face_world(b, fb, self.engine_pose_world(b))
                p0 = self._pose(a)[0]
                app = pos + nb * self.c.approach
                t = self._carry(agent, t, a, [p0 + [0, 0, self.c.lift], app + [0, 0, 0.02], app, pos], quat)
                root = self._root(a)
                for x in members:                       # the whole group lands
                    t = self._event(agent, t, self.c.t_release if x == a else 0.0, "place", x,
                                    self.engine_pose_world(x))
                    self.free_at[x] = t
                    self.plan_pose.pop(x, None)
                h.holding, h.track = None, None
                self.plan_pose.pop(root, None)
            else:   # collided: tried it, it does not go in
                t = self._bring_face(agent, t, a, fa, b, fb) + self.c.t_check / 2
        elif kind == "remove":
            sid = action[1]
            t = self._put_down(agent, t)
            t = max(t, self.free_at.get(sid, 0.0))
            t = self._hand_to(agent, t, self.engine_pose_world(sid)[0])
            t = self._event(agent, t, self.c.t_grasp, "unplace", sid)
            self.plan_pose[sid] = self.engine_pose_world(sid)
            h.holding = sid
            self.home[sid] = self._free_spot(agent)
            t = self._put_down(agent, t)
        elif kind == "give":
            _, sid, to = action
            t = self._fetch(agent, t, sid)
            self.home[self._root(sid)] = self._free_spot(to)
            t = self._put_down(agent, t)
        elif kind == "check":
            _, a, fa, b, fb = action
            tp = self.engine_pose_world(a) if world.is_placed(a) else self._pose(a)
            seam, _ = self.face_world(a, fa, tp)
            t = self._hand_to(agent, t, seam + np.array([0, 0, 0.05]))
            t += self.c.t_inspect
        elif kind == "join":
            _, a, fa, b, fb = action
            t = self._bring_face(agent, t, b, fb, a, fa) + self.c.t_check / 2
            if res.get("joined"):
                t += self.c.t_glue
                h.holding, h.track = None, None         # b's group now hangs on a's group
        elif kind == "split":
            sid = action[1]
            t = self._hand_to(agent, t, self._pose(sid)[0])
            t += self.c.t_grasp
        elif kind == "accept_compare":
            req = res["with"]
            x, fx, y, fy = res["their_shard"], res["their_face"], res["shard"], res["face"]
            hr = self.hands[req]
            t = self._put_down(agent, t)          # helper's hand must be free (and y back down)
            tr = max(now, hr.plan_end, self.free_at.get(y, 0.0) if not world.is_placed(y) else 0.0)
            tr = self._bring_face(req, tr, x, fx, y, fy)
            hr.extended = 0.0
            meet = self.plan_pose[x][0] + np.array([0, 0, 0.06])
            t = self._hand_to(agent, t, meet)
            end = max(t, tr) + self.c.t_check
            hr.plan_end = end
            busy[req] = end
            t = end
        else:                       # request/decline compare, wait: engine's fixed costs
            return None
        t = self._sync_groups(agent, t)
        h.plan_end = t
        busy[agent] = t
        tick = self.c.tick_s
        return {a: max(world.tick + 1, int(math.ceil(v / tick - 1e-9))) for a, v in busy.items()}

    def _sync_groups(self, agent, t) -> float:
        """Bring the plan-time group map up to the engine's (post-action) groups and schedule a
        regroup event at time t for every shard whose membership changed."""
        new = {}
        for grp in self.w.groups.values():
            for x, rel in grp["rel"].items():
                new[x] = (grp["root"], rel.copy())
        changed = {x: new.get(x) for x in set(new) | set(self.pgrp)
                   if (x in new) != (x in self.pgrp) or (x in new and (new[x][0] != self.pgrp[x][0]
                                                                     or not np.allclose(new[x][1], self.pgrp[x][1])))}
        if changed:
            for x, v in changed.items():           # a new root takes over the plan pose of its group
                if v is not None and v[0] == x and x not in self.plan_pose:
                    self.plan_pose[x] = self._pose(x)
            self.hands[agent].segs.append(Seg(t, t, "event", sid=next(iter(changed)), event="regroup", pose=changed))
            self.pgrp = new
        return t

    # ------------------------------------------------------------ execution
    def _grip(self, sid):
        p, q = self.live_pose(sid)
        if sid in self.grip:
            return
        self.grip[sid] = pb.createConstraint(self.body[sid], -1, -1, -1, pb.JOINT_FIXED, [0, 0, 0], [0, 0, 0],
                                             p.tolist(), childFrameOrientation=q.tolist(), physicsClientId=self.cid)
        pb.changeConstraint(self.grip[sid], p.tolist(), q.tolist(), maxForce=self.c.max_force, physicsClientId=self.cid)
        self._set_group(sid, G_CARRIED)
        self.status[sid] = "carried"

    def _ungrip(self, sid):
        cid = self.grip.pop(sid, None)
        if cid is not None:
            pb.removeConstraint(cid, physicsClientId=self.cid)

    def _start(self, a, s: Seg):
        s.started = True
        if s.kind == "carry":
            p, q = self.live_pose(s.sid)     # start from where the shard really is
            s.pts = s.pts.copy()
            s.pts[0] = p
            s.q0 = q
            if s.sid not in self.grip:
                self._grip(s.sid)
        elif s.kind == "event":
            b = self.body[s.sid]
            if s.event == "grasp":
                self._grip(s.sid)
            elif s.event == "unplace":
                pb.changeDynamics(b, -1, mass=self.mass[s.sid], physicsClientId=self.cid)
                self._grip(s.sid)
                self.vase_T.pop(s.sid, None)
            elif s.event == "release":
                self._ungrip(s.sid)
                self._set_group(s.sid, G_LOOSE)
                self.status[s.sid] = "loose"
            elif s.event == "regroup":
                for x, v in s.pose.items():
                    bx = self.body[x]
                    if v is None or v[0] == x:          # free piece or group root
                        self.follow.pop(x, None)
                        if self.status.get(x) in ("bench", "loose", "carried"):
                            pb.changeDynamics(bx, -1, mass=self.mass[x], physicsClientId=self.cid)
                            if x not in self.grip:
                                self._set_group(x, G_LOOSE)
                                self.status[x] = "loose"
                    else:                               # follows its group root rigidly
                        self._ungrip(x)
                        pb.changeDynamics(bx, -1, mass=0, physicsClientId=self.cid)
                        self._set_group(x, G_GHOST)
                        self.status[x] = "bench"
                        self.follow[x] = v
            elif s.event == "place":
                self.follow.pop(s.sid, None)
                self._ungrip(s.sid)
                pb.changeDynamics(b, -1, mass=0, physicsClientId=self.cid)
                pos, quat = s.pose
                pb.resetBasePositionAndOrientation(b, pos.tolist(), quat.tolist(), physicsClientId=self.cid)
                pb.resetBaseVelocity(b, [0, 0, 0], [0, 0, 0], physicsClientId=self.cid)
                self._set_group(s.sid, G_VASE)
                self.status[s.sid] = "vase"
                self.place_events.append((self.w.tick, s.sid))

    def _drive(self, a, s: Seg, t):
        h = self.hands[a]
        tau = (t - s.t0) / max(s.t1 - s.t0, 1e-9)
        u = minjerk_s(tau)
        p = _path_point(s.pts, u)
        if s.kind == "carry":
            q = _slerp(s.q0, s.q1, u)
            pb.changeConstraint(self.grip[s.sid], p.tolist(), q.tolist(), maxForce=self.c.max_force,
                                physicsClientId=self.cid)
        h.hand_now = p

    def advance(self, world: World) -> None:
        """Simulate one engine tick of physical time, then extend agents whose held shard
        has not arrived yet."""
        dt = 1.0 / self.c.sim_hz
        for _ in range(self.substeps):
            self.t += dt
            for a, h in self.hands.items():
                while h.segs and h.segs[0].t0 <= self.t:
                    s = h.segs[0]
                    if not s.started:
                        self._start(a, s)
                    if self.t >= s.t1:
                        if s.kind in ("carry", "hand"):
                            self._drive(a, s, s.t1)
                        h.segs.pop(0)
                        continue
                    if s.kind in ("carry", "hand"):
                        self._drive(a, s, self.t)
                    break
            for x, (r, rel) in self.follow.items():     # bench members ride on their root
                px, qx = self._PQ(self._T(self.live_pose(r)) @ rel)
                pb.resetBasePositionAndOrientation(self.body[x], px.tolist(), qx.tolist(), physicsClientId=self.cid)
            pb.stepSimulation(physicsClientId=self.cid)
            self._sub += 1
            if self.frame_hook is not None and self.frame_every and self._sub % self.frame_every == 0:
                self._update_markers()
                self.frame_hook()
        self._update_markers()
        for a, h in self.hands.items():
            if h.track is None or h.segs or world.astate[a].busy_until != world.tick:
                continue
            sid, pos, _ = h.track
            if self.status.get(sid) != "carried":
                continue
            err = float(np.linalg.norm(self.live_pose(sid)[0] - pos))
            self.max_track_err = max(self.max_track_err, err)
            if err > self.c.track_tol and h.extended < self.c.max_extend_s - 1e-9:
                h.extended += self.c.tick_s
                h.plan_end = max(h.plan_end, self.t + self.c.tick_s)
                self.n_extend += 1
                world.extend_busy(a, world.tick + 1, f"shard {sid} {err * 1000:.0f} mm from target")

    def _update_markers(self):
        for a, h in self.hands.items():
            if hasattr(h, "hand_now"):
                pb.resetBasePositionAndOrientation(self.marker[a], h.hand_now.tolist(), [0, 0, 0, 1],
                                                   physicsClientId=self.cid)

    def physically_placed(self) -> list[int]:
        return [sid for sid, st in self.status.items() if st == "vase" and not self.w.shards[sid].anchor]

    def close(self):
        pb.disconnect(physicsClientId=self.cid)
