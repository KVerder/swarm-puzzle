"""Physical time (swarm/physics.py, swarm/physrun.py): motion-based durations, results only after
the motion, exact placement, gives across the table, determinism and exact replay."""
import networkx as nx
import numpy as np
import pytest

from swarm.baselines import OracleAgent
from swarm.engine import EngineConfig, World
from swarm.physics import PhysicalTable, PhysicsConfig, minjerk_duration, minjerk_s
from swarm.physrun import count_physical, run_physical
from swarm.pooling import PoolAgent
from swarm.runlog import RunLogger, replay


def table(pz, g, **kw):
    w = World(pz, g, EngineConfig(seed=1, noise_sigma=0.1))
    return w, PhysicalTable(w, PhysicsConfig(seed=1, **kw))


def test_minjerk_limits():
    c = PhysicsConfig()
    for L in (0.01, 0.1, 0.5, 1.0):
        T = minjerk_duration(L, 0.0, c)
        tt = np.linspace(0, 1, 2001)
        s = np.array([minjerk_s(x) for x in tt]) * L
        v = np.gradient(s, tt * T)
        acc = np.gradient(v, tt * T)
        f = c.speed_factor
        assert v.max() <= c.hand_speed * f * 1.01 and np.abs(acc).max() <= c.hand_accel * f * f * 1.02
    assert minjerk_duration(0.5, 0, c) > minjerk_duration(0.1, 0, c)
    assert minjerk_duration(0.0, np.pi, c) == pytest.approx(1.875 * np.pi / (c.rot_speed * c.speed_factor))
    human = PhysicsConfig(speed_factor=1.0)       # 2x speed halves every motion
    for L in (0.02, 0.3, 0.9):
        assert minjerk_duration(L, 1.0, c) == pytest.approx(minjerk_duration(L, 1.0, human) / 2)


def test_initial_scene(pz30):
    w, tb = table(pz30, nx.cycle_graph(4))
    try:
        for sid, st in w.shards.items():
            p, q = tb.live_pose(sid)
            if st.anchor:
                ep, eq = tb.engine_pose_world(sid)
                assert np.allclose(p, ep, atol=1e-6) and tb.status[sid] == "vase"
            else:
                assert -0.005 < p[2] < 0.15                       # resting on the table
                st_pos = tb.hands[st.owner].station
                assert np.linalg.norm(p[:2] - st_pos[:2]) < 0.35  # near its owner's station
                assert tb.status[sid] == "loose"
    finally:
        tb.close()


def test_fit_duration_follows_distance(pz30):
    w, tb = table(pz30, nx.empty_graph(2))
    w.timer = tb
    try:
        a = w.held(0)[0]
        anc = pz30.anchors[1]
        w.submit(0, ("fit", a, 0, anc, 0))
        w.step()
        first = w.astate[0].busy_until - 0          # fetch from table + carry to the vase
        while not w.is_idle(0):
            tb.advance(w)
            w.step()
        tb.advance(w)
        t1 = w.tick
        w.submit(0, ("fit", a, 1, anc, 0))          # same shard, already at the vase
        w.step()
        second = w.astate[0].busy_until - t1
        assert first > second >= 1
        assert first * tb.c.tick_s > tb.c.t_check + tb.c.t_grasp
        while not w.is_idle(0):
            tb.advance(w)
            w.step()
        tb.advance(w)
        # held at its test pose: the grip constraint tracks the target
        sid, pos, _ = tb.hands[0].track
        assert sid == a and np.linalg.norm(tb.live_pose(a)[0] - pos) < tb.c.track_tol
    finally:
        tb.close()


class Probe:
    """Records when results arrive relative to the agent's busy period."""

    def __init__(self, action):
        self.action, self.done, self.log = action, False, []

    def act(self, w, me):
        if self.done:
            return None
        self.done = True
        self.sent = w.tick
        return self.action

    def observe(self, me, r):
        self.log.append(r)


def test_results_arrive_after_motion(pz30):
    w, tb = table(pz30, nx.empty_graph(1))
    try:
        a = w.held(0)[0]
        probe = Probe(("fit", a, 0, pz30.anchors[0], 0))
        seen = []
        orig = probe.observe
        probe.observe = lambda me, r: (seen.append(w.tick), orig(me, r))
        run_physical(w, {0: probe}, tb, seconds=8)
        busy = [h for h in w.history if "busy" in h][0]["busy"]["0"]
        assert seen and seen[0] >= busy > probe.sent + 1
        assert "score" in probe.log[0]
    finally:
        tb.close()


def test_oracle_places_exactly_and_replays(pz30, tmp_path):
    w, tb = table(pz30, nx.cycle_graph(3))
    path = tmp_path / "phys.jsonl"
    lg = RunLogger(path, w, {"agent": "oracle"})
    try:
        final = run_physical(w, OracleAgent(pz30), tb, seconds=25, logger=lg)
        lg.close()
        placed = tb.physically_placed()
        assert len(placed) >= 6 and final["physical_wrong"] == 0
        assert count_physical(w, tb) == (final["physical_correct"], 0)
        for sid in placed:                           # physically exactly at the engine's pose
            p, q = tb.live_pose(sid)
            ep, _ = tb.engine_pose_world(sid)
            assert np.allclose(p, ep, atol=1e-6)
        # far slower than the fixed tick costs: physical time binds
        assert final["seconds"] <= 25.0 + 1e-9
    finally:
        tb.close()
    w2, ok, notes = replay(path, pz30)
    assert ok, notes
    assert w2.state_digest() == w.state_digest()


def test_give_moves_shard_to_receiver(pz30):
    w, tb = table(pz30, nx.path_graph(2))
    w.timer = tb
    try:
        sid = w.held(0)[0]
        w.submit(0, ("give", sid, 1))
        w.step()
        assert w.holds(1, sid)
        for _ in range(80):
            tb.advance(w)
            w.step()
        p, _ = tb.live_pose(sid)
        assert tb.status[sid] == "loose"
        assert np.linalg.norm(p[:2] - tb.hands[1].station[:2]) < np.linalg.norm(p[:2] - tb.hands[0].station[:2])
    finally:
        tb.close()


def test_physical_run_deterministic(pz30):
    def go():
        w, tb = table(pz30, nx.complete_graph(3))
        ag = {a: PoolAgent(sigma_hat=0.1, seed=a, batch=8) for a in range(3)}
        f = run_physical(w, ag, tb, seconds=12)
        busy = [h.get("busy") for h in w.history]
        out = (w.state_digest(), busy, f["physical_correct"], [tuple(np.round(tb.live_pose(s)[0], 9))
                                                              for s in sorted(tb.body)])
        tb.close()
        return out
    assert go() == go()


# ------------------------------------------------------------ regressions from code review


def _until_idle(w, tb, a, extra=0):
    while not w.is_idle(a):
        tb.advance(w)
        w.step()
    for _ in range(extra):
        tb.advance(w)
        w.step()


def test_remove_in_physical_run(pz30):
    """Review: remove crashed (engine clears the pose before the hand gets there), and counting
    a shard that is removed in the engine but still on the vase crashed."""
    w, tb = table(pz30, nx.empty_graph(1))
    w.timer = tb
    try:
        P = pz30.true_partner()
        sid, fi, (t, tf) = next((s, f, v) for (s, f), v in P.items() if w.holds(0, s) and v[0] in pz30.anchors)
        w.submit(0, ("snap", sid, fi, t, tf))
        w.step()
        _until_idle(w, tb, 0, extra=1)
        assert tb.status[sid] == "vase" and count_physical(w, tb) == (1, 0)
        w.submit(0, ("remove", sid))
        w.step()                            # engine: removed; physically still on the vase
        assert not w.is_placed(sid) and w.shards[sid].pose is None and tb.status[sid] == "vase"
        assert count_physical(w, tb) == (1, 0)
        from swarm.physrun import physical_poses
        assert sid in physical_poses(w, tb)
        _until_idle(w, tb, 0, extra=10)
        assert tb.status[sid] == "loose" and count_physical(w, tb) == (0, 0)
        assert np.linalg.norm(tb.live_pose(sid)[0][:2] - tb.hands[0].station[:2]) < 0.4
    finally:
        tb.close()


def test_joint_compare_result_waits_for_the_check(pz30):
    """Review: the requester's reading reached its inbox at acceptance, seconds before the
    physical check."""
    w, tb = table(pz30, nx.path_graph(2))
    w.timer = tb
    try:
        x = w.held(0)[0]
        anc = pz30.anchors[1]
        w.submit(0, ("request_compare", x, 0, 1, anc, 0))
        w.step()
        tb.advance(w)
        rid = [m for m in w.read_inbox(1) if m["type"] == "compare_request"][0]["rid"]
        w.submit(1, ("accept_compare", rid))
        w.step()
        tb.advance(w)
        end = w.astate[0].busy_until
        assert end > w.tick + 5
        got = []
        while w.tick < end:
            got += [m for m in w.read_inbox(0) if m["type"] == "compare_result"]
            assert not got
            tb.advance(w)
            w.step()
        got = [m for m in w.read_inbox(0) if m["type"] == "compare_result"]
        assert len(got) == 1
    finally:
        tb.close()


def test_put_down_shard_is_targeted_on_the_table(pz30):
    """Review: after putting b down, a held x held fit aimed at b's old in-hand position."""
    w, tb = table(pz30, nx.empty_graph(1))
    w.timer = tb
    try:
        a, b = w.held(0)[:2]
        w.submit(0, ("fit", b, 0, pz30.anchors[1], 0))     # b ends up in the hand at the vase
        w.step()
        _until_idle(w, tb, 0)
        assert tb.hands[0].holding == b
        w.submit(0, ("fit", a, 0, b, 0))                   # puts b down, brings a to it
        w.step()
        _until_idle(w, tb, 0, extra=3)
        pa = tb.live_pose(a)[0]
        pb_ = tb.live_pose(b)[0]
        assert np.linalg.norm(pa - pb_) < 0.25 and pa[2] < 0.25
    finally:
        tb.close()


def test_viewer_export_replays_physical_log(pz30, tmp_path):
    """Review: the viewer export replayed physical logs with fixed tick costs."""
    import importlib.util
    from pathlib import Path
    w, tb = table(pz30, nx.complete_graph(3))
    path = tmp_path / "p.jsonl"
    lg = RunLogger(path, w, {})
    try:
        run_physical(w, {a: PoolAgent(sigma_hat=0.1, seed=a, batch=8) for a in range(3)}, tb, seconds=15, logger=lg)
        lg.close()
    finally:
        tb.close()
    from swarm.asset import save_puzzle
    pdir = tmp_path / "pz"
    save_puzzle(pz30, pdir)
    spec = importlib.util.spec_from_file_location("ev", Path(__file__).parents[1] / "scripts/export_viewer.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    out = tmp_path / "v.html"
    ev.export(path, pdir, out)
    import json
    import re
    from swarm.runlog import read_log
    n_snaps = sum(1 for r in read_log(path) if r["type"] == "eval" and r["event"] == "placed")
    m = re.search(r'"events": (\[.*?\])\}', out.read_text())
    assert m is not None and n_snaps > 0
    events = json.loads(m.group(1))
    assert sum(e["pose"] is not None for e in events) == n_snaps


def test_textured_shards_use_original_uvs(pz30, vase):
    """High-res rendering: skin corners get the original model's UVs (inside the texture),
    break faces map to the clay strip; normals are unit length."""
    w, tb = table(pz30, nx.empty_graph(1))
    tb.close()
    tb.vase = vase
    tex_h = vase.texture.shape[0]
    clay_v = 1.0 - (tex_h + 8) / (tex_h + 16)
    remap = lambda v: 1.0 - (1.0 - v) * tex_h / (tex_h + 16)   # noqa: E731
    s = pz30.shards[4]
    V, uv, nrm = tb._skin_uv_normals(s, remap, clay_v)
    assert V.shape == (3 * len(s.mesh.faces), 3) and uv.shape == (len(V), 2)
    assert np.allclose(np.linalg.norm(nrm, axis=1), 1, atol=1e-6)
    cut = np.zeros(len(s.mesh.faces), bool)
    for f in s.faces:
        cut[f.tris] = True
    uv3 = uv.reshape(-1, 3, 2)
    assert np.allclose(uv3[cut, :, 1], clay_v)                        # break faces: clay strip
    skin_v = uv3[~cut, :, 1]
    assert (skin_v >= remap(0) - 1e-9).all() and (skin_v <= 1 + 1e-9).all()
    # skin colours sampled through the UVs match the puzzle's own per-triangle colours
    H, W = vase.texture.shape[:2]
    c_uv = uv3[~cut].mean(1)
    x = np.clip((c_uv[:, 0] * (W - 1)).round().astype(int), 0, W - 1)
    y = np.clip(((1 - c_uv[:, 1]) * (H + 16) - 0.5).round().astype(int), 0, H - 1)
    got = vase.texture[y, x, :3].astype(float)
    ref = s.face_colours[~cut].astype(float)
    assert np.median(np.abs(got - ref).sum(1)) < 60


def test_recorder_speed_cap_and_parallel_render(pz30, tmp_path):
    """Video: 10x speed (or faster, so a run never exceeds max_len_s), 60 fps, frames rendered
    by worker processes after the run, in order."""
    import subprocess
    from swarm.asset import save_puzzle
    from swarm.physrun import Recorder
    pdir = tmp_path / "pz"
    save_puzzle(pz30, pdir)
    w, tb = table(pz30, nx.cycle_graph(3))
    try:
        assert Recorder(tb, tmp_path / "a.mp4", pdir, cap_s=600).speed == 10
        assert Recorder(tb, tmp_path / "b.mp4", pdir, cap_s=1200).speed == 20      # 1200 s -> 60 s of video
        rec = Recorder(tb, tmp_path / "v.mp4", pdir, cap_s=600, workers=2, size=(320, 180))
        assert rec.every == 40                                                     # 240 Hz * 10 / 60
        run_physical(w, {a: PoolAgent(sigma_hat=0.1, seed=a, batch=8) for a in range(3)}, tb, seconds=6, recorder=rec)
        n = len(rec.snaps)
        rec.close()
    finally:
        tb.close()
    assert n == pytest.approx(6 * 6 + 1, abs=2)                                  # 6 frames per physical second
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames,r_frame_rate",
                          "-of", "csv=p=0", str(tmp_path / "v.mp4")], capture_output=True, text=True).stdout.strip()
    rate, frames = out.split(",")
    assert rate == "60/1" and int(frames) == n
    assert rec.last.shape == (180, 320, 3)


# ------------------------------------------------------------ bench groups and checks (2026-12-10)


def _chain(pz):
    P = pz.true_partner()
    anchors = set(pz.anchors)
    for (a, fa_t), (t, tf) in P.items():
        if t in anchors and a not in anchors:
            for (x, fa_b), (b, fb) in P.items():
                if x == a and b not in anchors and b != a:
                    return t, tf, a, fa_t, fa_b, b, fb


def _run_actions(w, tb, agent, actions, settle=20):
    for act in actions:
        while not w.is_idle(agent):
            tb.advance(w)
            w.step()
        w.submit(agent, act)
        r = w.step()[agent]
        assert r["ok"], (act, r)
        tb.advance(w)
    for _ in range(settle):
        while not w.is_idle(agent):
            tb.advance(w)
            w.step()
        tb.advance(w)
        w.step()


def test_physical_join_group_snap_and_check(pz30):
    t, tf, a, fa_t, fa_b, b, fb = _chain(pz30)
    free = [s.id for s in pz30.shards if s.id not in pz30.anchors]
    own = {sid: (0 if sid in (a, b) else 1) for sid in free}
    w = World(pz30, nx.path_graph(2), EngineConfig(seed=1), ownership=own)
    tb = PhysicalTable(w, PhysicsConfig(seed=1))
    w.timer = tb
    try:
        _run_actions(w, tb, 0, [("join", a, fa_b, b, fb)])
        # b now rides on a: its live pose is a's pose composed with the engine's relative pose
        Ta = tb._T(tb.live_pose(a))
        Tb = tb._T(tb.live_pose(b))
        assert np.allclose(np.linalg.inv(Ta) @ Tb, w.groups[w.group_of[b]]["rel"][b], atol=1e-4)
        assert tb.status[b] == "bench" and b in tb.follow
        _run_actions(w, tb, 0, [("snap", a, fa_t, t, tf), ("check", a, fa_b, b, fb)])
        for x in (a, b):                                 # both landed exactly at their engine poses
            assert tb.status[x] == "vase"
            assert np.allclose(tb.live_pose(x)[0], tb.engine_pose_world(x)[0], atol=1e-6)
        assert count_physical(w, tb) == (2, 0)
        assert not tb.follow and not tb.pgrp
        chk = [h for h in w.history if "action" in h and h["action"][0] == "check"][-1]
        assert chk["result"]["score"] > 0.85
    finally:
        tb.close()


def test_physical_split_and_group_give(pz30):
    t, tf, a, fa_t, fa_b, b, fb = _chain(pz30)
    free = [s.id for s in pz30.shards if s.id not in pz30.anchors]
    own = {sid: (0 if sid in (a, b) else 1) for sid in free}
    w = World(pz30, nx.path_graph(2), EngineConfig(seed=2), ownership=own)
    tb = PhysicalTable(w, PhysicsConfig(seed=2))
    w.timer = tb
    try:
        _run_actions(w, tb, 0, [("join", a, fa_b, b, fb), ("give", b, 1)])
        assert w.holds(1, a) and w.holds(1, b)
        st1 = tb.hands[1].station[:2]
        for x in (a, b):                                 # the group travelled to agent 1's station
            assert np.linalg.norm(tb.live_pose(x)[0][:2] - st1) < 0.35
        _run_actions(w, tb, 1, [("split", a)])          # the root leaves: b becomes its own piece
        assert not w.groups and not tb.follow
        assert tb.status[b] == "loose" and tb.status[a] == "loose"
    finally:
        tb.close()
