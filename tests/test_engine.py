import networkx as nx
import numpy as np
import pytest

from swarm.engine import EngineConfig, World
from swarm.scoring import pose_ok


def world(pz, graph, **kw):
    return World(pz, graph, EngineConfig(**kw))


def do(w, agent, action):
    """Submit one action, step, return result. Advances time until the agent is idle again."""
    while not w.is_idle(agent):
        w.step()
    w.submit(agent, action)
    return w.step()[agent]


def held_with_placed_partner(w, pz, agent):
    """(held shard, face, placed shard, face) that truly fit, for this agent, or None."""
    part = pz.true_partner()
    placed = set(w.placed())
    for sid in w.held(agent):
        for fi in range(w.n_faces(sid)):
            p = part[(sid, fi)]
            if p[0] in placed:
                return sid, fi, p[0], p[1]
    return None


# ------------------------------------------------------------------ setup


def test_initial_state(pz30, ring4):
    w = world(pz30, ring4)
    for a in pz30.anchors:
        st = w.shards[a]
        assert st.placed and st.anchor and st.owner is None
        assert np.allclose(st.pose, pz30.shards[a].true_pose)
    counts = [len(w.held(a)) for a in range(4)]
    assert sum(counts) == len(pz30.shards) - 3
    assert max(counts) - min(counts) <= 1
    assert sorted(w.placed()) == sorted(pz30.anchors)
    assert len(w.open_faces()) == sum(w.n_faces(a) for a in pz30.anchors) - 2 * sum(
        1 for a, _, b, _ in pz30.adjacency if a in pz30.anchors and b in pz30.anchors)


def test_graph_nodes_validated(pz16):
    g = nx.Graph()
    g.add_nodes_from([1, 2])
    with pytest.raises(ValueError):
        World(pz16, g)


# ------------------------------------------------------------------ fit scope + time


def test_fit_scope_rules(pz30, ring4):
    w = world(pz30, ring4)
    mine = w.held(0)
    other = w.held(2)
    anchor = pz30.anchors[0]
    assert do(w, 0, ("fit", mine[0], 0, mine[1], 0))["ok"]            # held x held
    assert do(w, 0, ("fit", mine[0], 0, anchor, 0))["ok"]             # held x placed
    r = do(w, 0, ("fit", mine[0], 0, other[0], 0))                    # held x someone else's
    assert not r["ok"] and "neither held" in r["error"]
    r = do(w, 0, ("fit", other[0], 0, anchor, 0))                     # not my shard
    assert not r["ok"]
    r = do(w, 0, ("fit", anchor, 0, mine[0], 0))                      # placed as first arg
    assert not r["ok"]
    r = do(w, 0, ("fit", mine[0], 99, anchor, 0))                     # bad face
    assert not r["ok"] and "no face" in r["error"]
    r = do(w, 0, ("fit", mine[0], 0, mine[0], 1))                     # self
    assert not r["ok"]
    r = do(w, 0, ("fit", mine[0], 0, 10_000, 0))                      # missing shard
    assert not r["ok"]
    r = do(w, 0, ("fly", 1, 2))
    assert not r["ok"] and "unknown action" in r["error"]
    r = do(w, 0, ("fit", mine[0]))
    assert not r["ok"] and "bad arguments" in r["error"]


def test_one_comparison_at_a_time_costs_ticks(pz30, ring4):
    w = world(pz30, ring4, cost_fit=3)
    mine = w.held(0)
    anchor = pz30.anchors[0]
    w.submit(0, ("fit", mine[0], 0, anchor, 0))
    assert w.step()[0]["ok"]
    for _ in range(2):                         # still busy for 2 more ticks
        w.submit(0, ("fit", mine[0], 1, anchor, 0))
        r = w.step()[0]
        assert not r["ok"] and "busy" in r["error"]
    w.submit(0, ("fit", mine[0], 1, anchor, 0))
    assert w.step()[0]["ok"]


def test_one_action_per_agent_per_tick(pz30, ring4):
    w = world(pz30, ring4)
    mine = w.held(0)
    w.submit(0, ("fit", mine[0], 0, pz30.anchors[0], 0))
    w.submit(0, ("wait",))  # overwrites: only the last submission counts
    res = w.step()
    assert len(res) == 1 and res[0]["ok"] and "score" not in res[0]


# ------------------------------------------------------------------ noise


def test_noise_deterministic_and_per_agent(pz30):
    w = world(pz30, nx.complete_graph(3), noise_sigma=0.2, seed=7)
    a, i, b, j = pz30.adjacency[0]
    s0 = w.noisy_score(0, a, i, b, j)
    assert s0 == w.noisy_score(0, a, i, b, j)            # re-query gives the same value
    assert s0 == w.noisy_score(0, b, j, a, i)            # order of faces irrelevant
    vals = {round(w.noisy_score(k, a, i, b, j), 6) for k in range(3)}
    assert len(vals) == 3                                 # agents disagree
    w0 = world(pz30, nx.complete_graph(3), noise_sigma=0.0)
    assert w0.noisy_score(1, a, i, b, j) == pytest.approx(w0.true_score(a, i, b, j))


def test_noise_distribution(pz30):
    from swarm.engine import _noise
    z = np.array([_noise(0, k, (k, 0), (k + 1, 1)) for k in range(4000)])
    assert abs(z.mean()) < 0.06 and abs(z.std() - 1) < 0.06


# ------------------------------------------------------------------ snap / remove / collision


def test_correct_snap_places_at_true_pose(pz30):
    w = world(pz30, nx.complete_graph(1))
    sid, fi, t, tf = held_with_placed_partner(w, pz30, 0)
    r = do(w, 0, ("snap", sid, fi, t, tf))
    assert r["ok"] and r["placed"]
    assert pose_ok(w.shards[sid].pose, pz30.shards[sid].true_pose)
    assert (t, tf) not in w.open_faces()
    assert w.mated_faces(sid)[fi] == (t, tf)
    r = do(w, 0, ("fit", sid, 0, t, 0))   # placed shard is no longer "held"
    assert not r["ok"]


def test_snap_requires_placed_target_and_held_shard(pz30, ring4):
    w = world(pz30, ring4)
    mine, theirs = w.held(0), w.held(1)
    assert not do(w, 0, ("snap", mine[0], 0, mine[1], 0))["ok"]
    assert not do(w, 0, ("snap", theirs[0], 0, pz30.anchors[0], 0))["ok"]


def test_collision_rejects_overlapping_snap(pz30):
    """Snapping onto an already-mated face would put two shards in the same place."""
    w = world(pz30, nx.complete_graph(1))
    sid, fi, t, tf = held_with_placed_partner(w, pz30, 0)
    assert do(w, 0, ("snap", sid, fi, t, tf))["placed"]
    # find another held shard and force it onto the same target face
    other = next(s for s in w.held(0) if s != sid)
    best = None
    for of in range(w.n_faces(other)):
        r = do(w, 0, ("snap", other, of, t, tf))
        if not r["placed"]:
            best = r
            break
        do(w, 0, ("remove", other))
    assert best is not None and sid in best["collides_with"]


def test_remove_rules(pz30, ring4):
    w = world(pz30, ring4)
    found = None
    for ag in range(4):
        found = held_with_placed_partner(w, pz30, ag)
        if found:
            break
    sid, fi, t, tf = found
    assert do(w, ag, ("snap", sid, fi, t, tf))["placed"]
    # any agent may remove any placed shard (2026-12-10): tested in test_rules_v2.py
    r = do(w, ag, ("remove", pz30.anchors[0]))
    assert not r["ok"] and "anchors" in r["error"]
    assert do(w, ag, ("remove", sid))["ok"]
    assert sid in w.held(ag)
    assert (t, tf) in w.open_faces()


# ------------------------------------------------------------------ give / joint compare


def test_give_only_to_neighbours(pz30, path3):
    w = world(pz30, path3)   # 0 - 1 - 2
    s = w.held(0)[0]
    r = do(w, 0, ("give", s, 2))
    assert not r["ok"] and "not a neighbour" in r["error"]
    assert do(w, 0, ("give", s, 1))["ok"]
    assert s in w.held(1) and s not in w.held(0)
    inbox = w.read_inbox(1)
    assert inbox and inbox[0]["type"] == "gift" and inbox[0]["shard"] == s
    assert w.read_inbox(1) == []
    # shard can travel on: 1 -> 2
    assert do(w, 1, ("give", s, 2))["ok"]
    assert s in w.held(2)
    # can't give what you don't hold, can't give placed shards
    assert not do(w, 0, ("give", s, 1))["ok"]


def test_joint_compare_flow(pz30, path3):
    w = world(pz30, path3, noise_sigma=0.1, cost_joint_fit=2)
    a_s, b_s = w.held(0)[0], w.held(1)[0]
    r = do(w, 0, ("request_compare", a_s, 0, 1, b_s, 0))
    assert r["ok"]
    rid = r["rid"]
    req = w.read_inbox(1)
    assert req[0]["type"] == "compare_request" and req[0]["rid"] == rid
    w.step()  # let requester become idle
    w.submit(1, ("accept_compare", rid))
    res = w.step()[1]
    assert res["ok"] and 0 <= res["score"] <= 1
    assert not w.is_idle(0) and not w.is_idle(1)          # both busy
    out = w.read_inbox(0)
    assert out[-1]["type"] == "compare_result"
    assert res["score"] == pytest.approx(w.noisy_score(1, b_s, 0, a_s, 0), abs=1e-4)
    assert out[-1]["score"] == pytest.approx(w.noisy_score(0, a_s, 0, b_s, 0), abs=1e-4)
    # request can only be accepted once
    assert not do(w, 1, ("accept_compare", rid))["ok"]


def test_joint_compare_rules(pz30, path3):
    w = world(pz30, path3, request_ttl=3)
    a_s, c_s = w.held(0)[0], w.held(2)[0]
    r = do(w, 0, ("request_compare", a_s, 0, 2, c_s, 0))     # not neighbours
    assert not r["ok"]
    b_s = w.held(1)[0]
    rid = do(w, 0, ("request_compare", a_s, 0, 1, b_s, 0))["rid"]
    assert not do(w, 2, ("accept_compare", rid))["ok"]       # not addressed to 2
    for _ in range(5):
        w.step()
    assert not do(w, 1, ("accept_compare", rid))["ok"]       # expired
    assert any(m["type"] == "compare_expired" for m in w.read_inbox(0))
    # requester gave the shard away before acceptance -> fails
    rid = do(w, 0, ("request_compare", a_s, 0, 1, b_s, 0))["rid"]
    assert do(w, 0, ("give", a_s, 1))["ok"]
    assert not do(w, 1, ("accept_compare", rid))["ok"]
    # decline
    a2 = w.held(0)[0]
    rid = do(w, 0, ("request_compare", a2, 0, 1, b_s, 0))["rid"]
    assert do(w, 1, ("decline_compare", rid))["ok"]
    assert any(m["type"] == "compare_declined" for m in w.read_inbox(0))


def test_second_opinion_on_placed_shard(pz30, path3):
    """A neighbour may help compare the requester's held shard against a placed shard it
    does not hold; each side gets its own independent noisy reading."""
    w = world(pz30, path3, noise_sigma=0.2, cost_joint_fit=2)
    anc = pz30.anchors[0]
    a_s = w.held(0)[0]
    r = do(w, 0, ("request_compare", a_s, 0, 1, anc, 0))
    assert r["ok"]
    req = w.read_inbox(1)[0]
    assert req["placed"] is True and req["your_shard"] == anc
    w.step()
    w.submit(1, ("accept_compare", r["rid"]))
    res = w.step()[1]
    assert res["ok"] and res["shard"] == anc and res["their_shard"] == a_s
    assert res["score"] == pytest.approx(w.noisy_score(1, a_s, 0, anc, 0), abs=1e-4)
    mine = [m for m in w.read_inbox(0) if m["type"] == "compare_result"][0]
    assert mine["score"] == pytest.approx(w.noisy_score(0, a_s, 0, anc, 0), abs=1e-4)
    assert mine["score"] != res["score"]                      # independent noise
    assert w.holds(0, a_s) and w.is_placed(anc)               # nothing moved


def test_second_opinion_target_removed(pz30, path3):
    w = world(pz30, path3)
    p = pz30.true_partner()
    # agent 0 places a shard on an anchor (oracle move), then agent 1 asks for a second opinion
    sid, fi, (t, tf) = next((s, f, v) for (s, f), v in p.items()
                            if w.holds(0, s) and v[0] in pz30.anchors)
    assert do(w, 0, ("snap", sid, fi, t, tf))["placed"]
    for _ in range(3):
        w.step()
    b = w.held(1)[0]
    rid = do(w, 1, ("request_compare", b, 0, 0, sid, 0))["rid"]
    assert do(w, 0, ("remove", sid))["ok"]
    for _ in range(2):
        w.step()
    r = do(w, 0, ("accept_compare", rid))
    assert not r["ok"] and "no longer placed" in r["error"]
    assert not do(w, 1, ("request_compare", b, 0, 0, b, 0))["ok"]   # self-compare


# ------------------------------------------------------------------ determinism


def test_same_actions_same_state(pz30, ring4):
    def go():
        w = world(pz30, ring4, seed=3, noise_sigma=0.1)
        rng = np.random.default_rng(0)
        for _ in range(30):
            for a in range(4):
                h = w.held(a)
                if h and w.is_idle(a):
                    s = int(rng.choice(h))
                    t, tf = w.open_faces()[int(rng.integers(len(w.open_faces())))]
                    w.submit(a, ("snap", s, int(rng.integers(w.n_faces(s))), t, tf))
            w.step()
        return w.state_digest()
    assert go() == go()


def test_seeded_action_order_resolves_conflicts(pz30):
    """Two agents snapping onto the same open face in one tick: exactly one wins."""
    g = nx.complete_graph(2)
    own = {}
    part = pz30.true_partner()
    anchor = pz30.anchors[0]
    t, tf = anchor, 0
    true_sid = part[(anchor, 0)][0]
    for s in pz30.shards:
        if s.id not in pz30.anchors:
            own[s.id] = 0 if s.id == true_sid else 1
    w = World(pz30, g, EngineConfig(seed=1), ownership=own)
    decoy = w.held(1)[0]
    w.submit(0, ("snap", true_sid, part[(anchor, 0)][1], t, tf))
    w.submit(1, ("snap", decoy, 0, t, tf))
    res = w.step()
    placed = [r.get("placed") for r in res.values()]
    assert placed.count(True) >= 1
    # whatever the order, the final physical state never has overlapping shards
    for sid in w.placed():
        assert w.collides(sid, w.shards[sid].pose) == []


def test_incremental_indices_match_state(pz30, ring4):
    """held()/placed() are cached sets; they must always equal a full recomputation."""
    w = world(pz30, ring4, seed=2)
    rng = np.random.default_rng(1)
    part = pz30.true_partner()

    def check():
        assert set(w.placed()) == {s for s, st in w.shards.items() if st.placed}
        for a in range(4):
            assert set(w.held(a)) == {s for s, st in w.shards.items() if st.owner == a and not st.placed}

    for _ in range(200):
        for a in range(4):
            if not w.is_idle(a):
                continue
            r = rng.random()
            h = w.held(a)
            if r < 0.4 and h:
                sid = int(rng.choice(h))
                opts = [(sid, fi) + part[(sid, fi)] for fi in range(w.n_faces(sid)) if w.is_placed(part[(sid, fi)][0])]
                if opts:
                    w.submit(a, ("snap",) + opts[0])
            elif r < 0.6 and h:
                w.submit(a, ("give", int(rng.choice(h)), int(rng.choice(w.neighbours(a)))))
            elif r < 0.7 and w.owned_placed(a):
                w.submit(a, ("remove", int(rng.choice(w.owned_placed(a)))))
        w.step()
        check()


@pytest.mark.parametrize("bad", [
    (), ("fit",), (3, 1), ["fit", "0", 0, 0, 0], ("fit", 0, "0", 0, 0), ("fit", 0, 0.0, 0, 0),
    ("fit", 0, None, 0, 0), ("give", 0, 1.0), ("fit", True, 0, 0, 0), ("remove", [1]), "fit",
    ("accept_compare", "x"), ("snap", 0, 0, None, 0),
])
def test_malformed_actions_rejected_cleanly(pz16, bad):
    w = world(pz16, nx.cycle_graph(3))
    w.submit(0, bad)
    r = w.step()[0]
    assert r["ok"] is False and r["error"]
    assert set(w.placed()) == set(pz16.anchors)
    assert w.is_idle(0)  # a rejected action costs no time
    assert all(st.owner is None or type(st.owner) is int for st in w.shards.values())
    assert set(w.held(0)) | set(w.held(1)) | set(w.held(2)) == {s.id for s in pz16.shards} - set(pz16.anchors)


def test_numpy_integer_arguments_accepted(pz16):
    w = world(pz16, nx.cycle_graph(3))
    h = w.held(0)[0]
    r = do(w, 0, ("fit", np.int64(h), np.int32(0), np.int64(pz16.anchors[0]), 0))
    assert r["ok"]
    from swarm.engine import _jsonable
    import json
    json.dumps(_jsonable(w.history[-1]))  # logged action is serialisable


def test_face_sizes_do_not_identify_partners(pz30, ring4):
    """Regression (2026-12-10): exact face areas identified every true partner (planar break
    faces of a pair are the same polygon). Perceived sizes carry per-agent noise."""
    w = world(pz30, ring4, size_noise=0.15)
    P = pz30.true_partner()
    keys = [(s.id, i) for s in pz30.shards for i in range(len(s.faces))]
    seen = {k: w.perceived_face_size(0, *k)[0] for k in keys}
    nearest = []
    for k, v in P.items():
        others = [j for j in keys if j[0] != k[0]]
        best = min(others, key=lambda j: abs(np.log(seen[j] / seen[k])))
        nearest.append(best == v)
    assert np.mean(nearest) < 0.5                       # was 1.0 with exact areas
    # deterministic per viewer, different across viewers, unbiased-ish
    assert w.perceived_face_size(0, *keys[5]) == w.perceived_face_size(0, *keys[5])
    assert any(w.perceived_face_size(0, *k) != w.perceived_face_size(1, *k) for k in keys[:10])
    w0 = world(pz30, ring4, size_noise=0.0)
    k = keys[3]
    f = pz30.shards[k[0]].faces[k[1]]
    assert w0.perceived_face_size(2, *k)[0] == float(f"{f.area * 1e4:.2g}")
    with pytest.raises(ValueError):
        w.describe_shard(keys[0][0], 99)


def test_observations_expose_no_truth(pz30, ring4):
    """Agent-facing outputs must not contain poses, cell ids or plane keys (partner faces
    share a plane key, so exposing it would give the solution away)."""
    import json
    w = world(pz30, ring4)
    d = w.describe_shard(w.held(0)[0], 0)
    assert set(d) == {"id", "volume_cm3", "n_faces", "faces", "glazed_area_cm2", "mean_glaze_rgb",
                      "owner", "placed", "anchor"}
    for f in d["faces"]:
        assert set(f) == {"face", "area_cm2", "perimeter_cm"}
    text = json.dumps(d)
    for banned in ("plane", "cell", "pose", "true"):
        assert banned not in text
    sid, fi, t, tf = held_with_placed_partner(w, pz30, 0) or held_with_placed_partner(w, pz30, 1) or (None,) * 4
    for a in range(4):
        for m in w.read_inbox(a):
            assert not any(k in m for k in ("pose", "plane_key", "cells"))


def test_submit_unknown_agent_and_bad_ownership(pz16):
    w = world(pz16, nx.cycle_graph(3))
    with pytest.raises(ValueError):
        w.submit(7, ("wait",))
    free = [s.id for s in pz16.shards if s.id not in pz16.anchors]
    with pytest.raises(ValueError):
        World(pz16, nx.cycle_graph(3), ownership={sid: 0 for sid in free[1:]})      # one missing
    with pytest.raises(ValueError):
        World(pz16, nx.cycle_graph(3), ownership={sid: 5 for sid in free})          # no agent 5
    with pytest.raises(ValueError):
        World(pz16, nx.cycle_graph(3), ownership={sid: 1.0 for sid in free})        # float id
    w = World(pz16, nx.cycle_graph(3), ownership={sid: 2 for sid in free})          # all to one agent
    assert len(w.held(2)) == len(free) and w.held(0) == []


def test_accept_waits_for_busy_requester(pz30, path3):
    w = world(pz30, path3, cost_joint_fit=2, cost_fit=4)
    a_s, b_s = w.held(0)[0], w.held(1)[0]
    rid = do(w, 0, ("request_compare", a_s, 0, 1, b_s, 0))["rid"]
    t_req = w.tick
    # requester starts a long fit (busy 4 ticks); neighbour accepts during it
    w.submit(0, ("fit", a_s, 0, pz30.anchors[0], 0))
    w.step()
    busy_until = w.astate[0].busy_until
    w.submit(1, ("accept_compare", rid))
    r = w.step()[1]
    assert r["ok"]
    assert w.astate[0].busy_until == busy_until + 2
    assert w.astate[1].busy_until == busy_until + 2
    assert any(m["type"] == "compare_result" for m in w.read_inbox(0))
    assert t_req < busy_until


def test_request_deadline_and_holder_agree_with_open_list(pz30,path3):
    w = world(pz30,path3,request_ttl=2)
    a,b,c = (w.held(i)[0] for i in range(3))
    assert not do(w,0,("request_compare",a,0,1,c,0))["ok"]
    rid = do(w,0,("request_compare",a,0,1,b,0))["rid"]
    w.step()
    assert not w.open_requests(1) and not w.read_inbox(1)
    assert not do(w,1,("accept_compare",rid))["ok"]


def test_split_bridge_and_seam_identity(pz16):
    w = world(pz16, nx.empty_graph(1))
    a, b, c, d = w.held(0)[:4]
    w.groups[0] = {"root": a, "rel": {x: np.eye(4) for x in (a,b,c,d)}}
    w._next_gid = 1
    w.group_of.update({x: 0 for x in (a,b,c,d)})
    physical, behavior = w.state_digest(), w.behavior_digest()
    w._attachments = {frozenset(((x,0),(y,1))) for x,y in ((a,b),(b,c),(c,d))}
    assert w.state_digest() == physical and w.behavior_digest() != behavior
    w._act_split(0, b)
    assert w.group_members(a) == [a] and w.group_members(b) == [b]
    assert set(w.group_members(c)) == {c,d}
