"""Run agents against the physical table for a fixed amount of physical time, and record video.

- `run_physical`: like `baselines.run`, but every action's duration comes from the physics
  (`World.timer = PhysicalTable`), and an agent receives an action's result only when the
  motion is finished (no reading a fit score before the faces have been held together).
  The final score counts only shards that are physically on the vase when time runs out.
- `Recorder`: sped-up video (10x, at most 1 minute, 60 fps), frames rendered in parallel
  after the run; overlays the clock, counts and the communication graph, where every message
  is a bead running from sender to receiver (visual only: messages arrive the next tick).
"""
from __future__ import annotations

import subprocess

import numpy as np
import pybullet as pb

from .engine import World
from .physics import PhysicalTable
from .scoring import pose_ok, score_state


def physical_poses(world: World, table: PhysicalTable) -> dict:
    """Poses (vase frame) of the shards physically on the vase, anchors included. Uses the pose
    each shard was placed at: the engine clears it on remove, before the hand gets there."""
    return {sid: table.vase_T[sid] for sid, st in table.status.items() if st == "vase"}


def count_physical(world: World, table: PhysicalTable) -> tuple[int, int]:
    ok = bad = 0
    for sid in table.physically_placed():
        if pose_ok(table.vase_T[sid], world.pz.shards[sid].true_pose):
            ok += 1
        else:
            bad += 1
    return ok, bad


def run_physical(world: World, agents, table: PhysicalTable, seconds: float = 60.0, logger=None,
                 recorder=None, stop_when_idle: int = 20, decide=None):
    world.timer = table
    max_ticks = int(round(seconds / table.c.tick_s))
    policy = (lambda a: agents[a]) if isinstance(agents, dict) else (lambda a: agents)
    pending: dict[int, dict] = {}
    idle = 0
    n_free = len(world.pz.shards) - len(world.pz.anchors)
    if recorder:
        recorder.attach(world)
        recorder.frame(world)
    while world.tick < max_ticks:
        for a in list(pending):                 # results arrive when the motion is over
            if world.is_idle(a):
                obs = getattr(policy(a), "observe", None)
                if obs:
                    obs(a, pending[a])
                del pending[a]
        for a in world.agents:
            hook = getattr(policy(a), "before_tick", None)
            if hook:
                hook(world, a)
        sent = len(world._pending_msgs)
        submitted = 0
        ready = [a for a in world.agents if world.is_idle(a) and a not in pending]
        decisions = decide(world, ready) if decide else ((a, policy(a).act(world, a)) for a in ready)
        for a, act in decisions:
            if act is not None:
                world.submit(a, act)
                submitted += 1
        pending.update(world.step())
        n_ev = len(table.place_events)
        before = set(table.physically_placed()) if logger else set()
        table.advance(world)
        if logger:
            logger.after_step()
            for sid in sorted(before.difference(table.physically_placed())):
                logger.write({"type": "eval", "tick": world.tick, "event": "lifted", "shard": sid})
            for tk, sid in table.place_events[n_ev:]:   # analysis-only: physically landed
                logger.write({"type": "eval", "tick": tk, "event": "landed", "shard": sid,
                              "correct": bool(pose_ok(table.vase_T[sid], world.pz.shards[sid].true_pose))})
        moving = any(h.segs for h in table.hands.values())
        if len(table.physically_placed()) == n_free and not moving:
            break
        busy = any(not world.is_idle(a) for a in world.agents)
        idle = 0 if (submitted or sent or busy or moving or pending) else idle + 1
        if idle >= stop_when_idle:
            break
    final = score_state(world.pz, physical_poses(world, table))
    ok, bad = count_physical(world, table)
    final.update(physical_correct=ok, physical_wrong=bad, seconds=world.tick * table.c.tick_s,
                 extensions=table.n_extend, max_track_err_mm=round(table.max_track_err * 1000, 2))
    if logger:
        logger.final(final, {"physical_events": 2})
    return final


class Recorder:
    """Video of a physical run, sped up and rendered in parallel.

    Playback speed = max(min_speed, run cap / max_len_s): default 10x, and never longer than
    `max_len_s` (60 s) for a run of up to `cap_s` physical seconds. Output is `fps` (60) frames
    per second of video, so one frame per speed/fps physical seconds (1/6 s at 10x); frames in
    between are dropped. During the run only cheap snapshots are stored (shard and hand poses,
    overlay counts); `close()` renders them in `workers` processes, each with its own copy of
    the scene, and pipes them to ffmpeg in order.

    Two views side by side: the whole table with the communication graph (messages are beads
    running along the edges; a bead takes `bead_screen_s` of video time) and a vase close-up."""

    def __init__(self, table: PhysicalTable, path, puzzle_dir, vase_path=None, cap_s=600.0, max_len_s=60.0,
                 min_speed=10.0, fps=60, workers=None, size=(1600, 720), title="", bead_screen_s=0.4):
        import os
        import shutil
        if shutil.which("ffmpeg") is None:
            raise RuntimeError("Recorder needs ffmpeg on PATH (or run with --no-video)")
        self.tb, self.path, self.title = table, str(path), title
        self.speed = max(min_speed, cap_s / max_len_s)
        self.fps = fps
        self.every = max(1, int(round(table.c.sim_hz * self.speed / fps)))   # substeps per frame
        self.bead_s = bead_screen_s * self.speed                                # physical seconds
        self.workers = workers or max(1, (os.cpu_count() or 2) - 2)
        self.scene = dict(puzzle_dir=str(puzzle_dir), vase_path=vase_path, n_agents=len(table.hands),
                          edges=[list(e) for e in table.w.graph.edges], seed=table.w.cfg.seed,
                          physics=dict(table.c.__dict__), size=list(size))
        self.snaps: list[dict] = []
        self.beads: list = []
        self.n_hist = 0
        self.counts = {"fit": 0, "accept_compare": 0, "give": 0, "msg": 0, "msg_tokens": 0}
        self.last = None

    def attach(self, world: World):
        self.tb.frame_every = self.every
        self.tb.frame_hook = lambda: self.frame(world)

    def frame(self, world: World):
        """Store a snapshot (called from inside the physics loop)."""
        t = self.tb.t
        for h in world.history[self.n_hist:]:
            if "message" in h and h["result"].get("ok"):
                self.counts["msg"] += 1
                self.counts["msg_tokens"] += h["result"]["cost"]
                for r in h["result"]["recipients"]:
                    self.beads.append((h["agent"], r, t))
            elif "action" in h and h["result"].get("ok") and h["action"][0] in self.counts:
                self.counts[h["action"][0]] += 1
        self.n_hist = len(world.history)
        self.beads = [b for b in self.beads if t - b[2] <= self.bead_s]
        ok, bad = count_physical(world, self.tb)
        n_free = len(world.pz.shards) - len(world.pz.anchors)
        poses = np.array([np.concatenate(self.tb.live_pose(sid)) for sid in sorted(self.tb.body)], np.float32)
        hands = np.array([getattr(self.tb.hands[a], "hand_now", self.tb.hands[a].hand) for a in sorted(self.tb.hands)],
                         np.float32)
        lines = [f"{self.title}   (video {self.speed:g}x real time)",
                 f"t = {t:5.1f} s",
                 f"on the vase: {ok} correct, {bad} wrong  (of {n_free})",
                 f"fits {self.counts['fit']}   second opinions {self.counts['accept_compare']}   "
                 f"gives {self.counts['give']}",
                 f"messages {self.counts['msg']}  ({self.counts['msg_tokens']} tokens)"]
        beads = [(u, v, (t - t0) / self.bead_s) for u, v, t0 in self.beads]
        self.snaps.append({"poses": poses, "hands": hands, "lines": lines, "beads": beads})

    def close(self):
        """Render all snapshots in parallel and encode the video."""
        self.last = encode_snapshots(self.path, self.scene, self.fps, self.workers, self.snaps)
        self.n_frames = len(self.snaps)
        self.snaps = []


def encode_snapshots(path, scene, fps, workers, snapshots):
    """Render recorded poses in the standard table and vase views."""
    from concurrent.futures import ProcessPoolExecutor

    width, height = scene["size"]
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
         f"{width}x{height}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "23", str(path)], stdin=subprocess.PIPE)
    last = None
    try:
        with ProcessPoolExecutor(workers, initializer=_render_init, initargs=(scene,)) as pool:
            for frame in pool.map(_render_frame, snapshots, chunksize=4):
                proc.stdin.write(frame)
                last = frame
    finally:
        proc.stdin.close()
        code = proc.wait()
    if code:
        raise RuntimeError(f"ffmpeg exited with code {code} while encoding")
    return np.frombuffer(last, np.uint8).reshape(height, width, 3) if last is not None else None


# ---- render workers (one scene per process)
_R: dict = {}


def _render_init(scene):
    import colorsys

    import networkx as nx

    from .asset import load_puzzle, load_vase
    from .engine import EngineConfig
    from .physics import PhysicsConfig
    pz = load_puzzle(scene["puzzle_dir"])
    g = nx.Graph()
    g.add_nodes_from(range(scene["n_agents"]))
    g.add_edges_from(tuple(e) for e in scene["edges"])
    w = World(pz, g, EngineConfig(seed=scene["seed"]), ownership=scene.get("ownership"))
    vase = load_vase(scene["vase_path"]) if scene["vase_path"] else None
    tb = PhysicalTable(w, PhysicsConfig(**scene["physics"]), vase=vase)
    W, H = scene["size"]
    w1 = W * 9 // 16
    view = pb.computeViewMatrix([1.55, -1.55, 1.75], [0.0, 0.0, 0.05], [0, 0, 1])
    proj = pb.computeProjectionMatrixFOV(40, w1 / H, 0.05, 6)
    view2 = pb.computeViewMatrix([0.62, -0.62, 0.52], [0.0, 0.0, 0.2], [0, 0, 1])
    proj2 = pb.computeProjectionMatrixFOV(42, (W - w1) / H, 0.05, 6)
    V = np.array(view).reshape(4, 4).T
    P = np.array(proj).reshape(4, 4).T

    def project(p):
        c = P @ V @ np.array([p[0], p[1], p[2], 1.0])
        n = c[:3] / c[3]
        return (n[0] + 1) / 2 * w1, (1 - n[1]) / 2 * H
    n = scene["n_agents"]
    st = {a: project(h.station / np.linalg.norm(h.station) * (tb.c.station_radius + 0.3)) for a, h in tb.hands.items()}
    colour = {a: tuple(int(255 * x) for x in colorsys.hsv_to_rgb(a / max(n, 1), 0.75, 0.95)) for a in range(n)}
    _R.update(tb=tb, W=W, H=H, w1=w1, view=view, proj=proj, view2=view2, proj2=proj2, st=st, colour=colour,
              edges=scene["edges"], sids=sorted(tb.body), project=project)


def _render_frame(snap) -> bytes:
    from PIL import Image, ImageDraw
    R = _R
    tb, cid = R["tb"], R["tb"].cid
    for sid, row in zip(R["sids"], snap["poses"]):
        pb.resetBasePositionAndOrientation(tb.body[sid], row[:3].tolist(), row[3:].tolist(), physicsClientId=cid)
    for a, p in enumerate(snap["hands"]):
        pb.resetBasePositionAndOrientation(tb.marker[a], p.tolist(), [0, 0, 0, 1], physicsClientId=cid)

    def shot(w, view, proj):
        img = pb.getCameraImage(w, R["H"], view, proj, renderer=pb.ER_TINY_RENDERER,
                                lightDirection=[0.6, -0.8, 1.6], shadow=1, physicsClientId=cid)[2]
        return np.reshape(np.asarray(img, np.uint8), (R["H"], w, 4))[:, :, :3]
    # When every hand and shard is stationary the camera image stays identical.
    # Keep the pristine image separate from per-frame messages and HUD overlays.
    scene_key = (snap["poses"].tobytes(), snap["hands"].tobytes())
    if scene_key != R.get("camera_key"):
        R["camera_image"] = Image.fromarray(np.concatenate([
            shot(R["w1"], R["view"], R["proj"]),
            shot(R["W"] - R["w1"], R["view2"], R["proj2"])], axis=1))
        R["camera_key"] = scene_key
    im = R["camera_image"].copy()
    d = ImageDraw.Draw(im)
    d.line([(R["w1"], 0), (R["w1"], R["H"])], fill=(255, 255, 255), width=2)
    st = R["st"]
    for u, v in R["edges"]:
        d.line([st[u], st[v]], fill=(225, 225, 225), width=2)
    for agent, pair in snap.get("comparing", []):
        endpoints = []
        for face in pair:
            sid, fi = map(int, face.split("."))
            row = snap["poses"][R["sids"].index(sid)]
            centre, _ = tb.face_world(sid, fi, (row[:3], row[3:]))
            endpoints.append(R["project"](centre))
        colour = R["colour"][agent]
        d.line(endpoints, fill=colour, width=2)
        for x, y in endpoints:
            d.ellipse((x-5, y-5, x+5, y+5), outline=colour, width=3)
    for u, v, f in snap["beads"]:
        x = st[u][0] + f * (st[v][0] - st[u][0])
        y = st[u][1] + f * (st[v][1] - st[u][1])
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=R["colour"][u], outline=(30, 30, 30))
    for a, (x, y) in st.items():
        d.text((x - 4, y - 18), str(a), fill=(20, 20, 20))
    lines = snap["lines"]
    d.rectangle([8, 8, 560, 22 + 18 * len(lines)], fill=(255, 255, 255))
    for i, s in enumerate(lines):
        d.text((16, 14 + 18 * i), s, fill=(10, 10, 10))
    return np.asarray(im).tobytes()
