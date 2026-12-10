"""Run agents against the physical table for a fixed amount of physical time, and record video.

- `run_physical`: like `baselines.run`, but every action's duration comes from the physics
  (`World.timer = PhysicalTable`), and an agent receives an action's result only when the
  motion is finished (no reading a fit score before the faces have been held together).
  The final score counts only shards that are physically on the vase when time runs out.
- `Recorder`: renders at a fixed frame rate (default 60 fps, frames taken between physics
  substeps) with PyBullet's CPU renderer; overlays the clock, counts and the communication
  graph, where every message is drawn as a bead running from sender to receiver; pipes frames
  to ffmpeg. Beads take `bead_s` seconds on screen; that is visual only (messages are delivered
  the next tick, 0.1 s).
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
                 recorder=None, stop_when_idle: int = 20):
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
        for a in world.agents:
            if world.is_idle(a) and a not in pending:
                act = policy(a).act(world, a)
                if act is not None:
                    world.submit(a, act)
                    submitted += 1
        pending.update(world.step())
        n_ev = len(table.place_events)
        table.advance(world)
        if logger:
            logger.after_step()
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
        logger.final(final)
    return final


class Recorder:
    """Two views side by side: the whole table (left, with the communication graph) and a
    close-up of the vase (right)."""

    def __init__(self, table: PhysicalTable, path, size=(1600, 720), fps=60, title="", bead_s=0.6,
                 eye=(1.55, -1.55, 1.75), target=(0.0, 0.0, 0.05), fov=40,
                 eye2=(0.62, -0.62, 0.52), target2=(0.0, 0.0, 0.2), fov2=42):
        self.tb, self.W, self.H, self.title = table, size[0], size[1], title
        self.w1 = self.W * 9 // 16
        self.w2 = self.W - self.w1
        self.fps = fps
        if table.c.sim_hz % fps:
            raise ValueError(f"fps must divide the simulation rate {table.c.sim_hz} Hz")
        self.bead_s = bead_s
        self.beads: list = []            # (sender, receiver, start time)
        self.view = pb.computeViewMatrix(list(eye), list(target), [0, 0, 1])
        self.proj = pb.computeProjectionMatrixFOV(fov, self.w1 / self.H, 0.05, 6)
        self.view2 = pb.computeViewMatrix(list(eye2), list(target2), [0, 0, 1])
        self.proj2 = pb.computeProjectionMatrixFOV(fov2, self.w2 / self.H, 0.05, 6)
        self.n_hist = 0
        self.counts = {"fit": 0, "accept_compare": 0, "give": 0, "msg": 0, "msg_tokens": 0}
        import colorsys
        n = len(table.hands)
        self.colour = {a: tuple(int(255 * x) for x in colorsys.hsv_to_rgb(a / max(n, 1), 0.75, 0.95))
                       for a in table.hands}
        import shutil
        if shutil.which("ffmpeg") is None:
            raise RuntimeError("Recorder needs ffmpeg on PATH (or run with --no-video)")
        self.proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{self.W}x{self.H}", "-r", str(self.fps), "-i", "-", "-c:v", "libx264",
             "-pix_fmt", "yuv420p", "-crf", "23", str(path)], stdin=subprocess.PIPE)
        self.last = None

    def attach(self, world: World):
        """Take frames from inside the physics loop at self.fps."""
        self.tb.frame_every = self.tb.c.sim_hz // self.fps
        self.tb.frame_hook = lambda: self.frame(world)

    def _project(self, p):
        V = np.array(self.view).reshape(4, 4).T
        P = np.array(self.proj).reshape(4, 4).T
        c = P @ V @ np.array([p[0], p[1], p[2], 1.0])
        n = c[:3] / c[3]
        return (n[0] + 1) / 2 * self.w1, (1 - n[1]) / 2 * self.H

    def frame(self, world: World):
        from PIL import Image, ImageDraw
        for h in world.history[self.n_hist:]:
            if "message" in h and h["result"].get("ok"):
                self.counts["msg"] += 1
                self.counts["msg_tokens"] += h["result"]["cost"]
                for r in h["result"]["recipients"]:
                    self.beads.append((h["agent"], r, self.tb.t))
            elif "action" in h and h["result"].get("ok") and h["action"][0] in self.counts:
                self.counts[h["action"][0]] += 1
        self.n_hist = len(world.history)
        def shot(w, view, proj):
            img = pb.getCameraImage(w, self.H, view, proj, renderer=pb.ER_TINY_RENDERER,
                                    lightDirection=[0.6, -0.8, 1.6], shadow=1, physicsClientId=self.tb.cid)[2]
            return np.reshape(np.asarray(img, np.uint8), (self.H, w, 4))[:, :, :3]
        im = Image.fromarray(np.concatenate([shot(self.w1, self.view, self.proj),
                                             shot(self.w2, self.view2, self.proj2)], axis=1))
        d = ImageDraw.Draw(im)
        d.line([(self.w1, 0), (self.w1, self.H)], fill=(255, 255, 255), width=2)
        st = {a: self._project(h.station / np.linalg.norm(h.station) * (self.tb.c.station_radius + 0.3))
              for a, h in self.tb.hands.items()}
        for u, v in world.graph.edges:
            d.line([st[u], st[v]], fill=(225, 225, 225), width=2)
        live = []
        for u, v, t0 in self.beads:              # messages as beads running down the edges
            f = (self.tb.t - t0) / self.bead_s
            if f > 1:
                continue
            live.append((u, v, t0))
            x = st[u][0] + f * (st[v][0] - st[u][0])
            y = st[u][1] + f * (st[v][1] - st[u][1])
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=self.colour[u], outline=(30, 30, 30))
        self.beads = live
        for a, (x, y) in st.items():
            d.text((x - 4, y - 18), str(a), fill=(20, 20, 20))
        ok, bad = count_physical(world, self.tb)
        n_free = len(world.pz.shards) - len(world.pz.anchors)
        t = self.tb.t
        lines = [self.title,
                 f"t = {t:5.1f} s",
                 f"on the vase: {ok} correct, {bad} wrong  (of {n_free})",
                 f"fits {self.counts['fit']}   second opinions {self.counts['accept_compare']}   "
                 f"gives {self.counts['give']}",
                 f"messages {self.counts['msg']}  ({self.counts['msg_tokens']} tokens)"]
        d.rectangle([8, 8, 470, 22 + 18 * len(lines)], fill=(255, 255, 255))
        for i, s in enumerate(lines):
            d.text((16, 14 + 18 * i), s, fill=(10, 10, 10))
        arr = np.asarray(im)
        self.last = arr
        try:
            self.proc.stdin.write(arr.tobytes())
        except BrokenPipeError:
            raise RuntimeError(f"ffmpeg exited with code {self.proc.poll()} while recording") from None

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()
