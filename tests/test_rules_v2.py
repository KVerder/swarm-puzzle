"""Rule changes of 2026-12-10: low-noise seam check, remove by any agent, visibility of
neighbours' pieces, second opinions on one's own pair, bench groups (join / split / snap and
give a whole group)."""
import networkx as nx
import numpy as np
import pytest

from swarm.engine import EngineConfig, World
from swarm.runlog import RunLogger, replay
from swarm.scoring import pose_ok


def do(w, agent, action):
    while not w.is_idle(agent):
        w.step()
    w.submit(agent, action)
    return w.step()[agent]


def chain(pz):
    """(anchor t, tf) <- (a, fa_t) and (a, fa_b) <- (b, fb): a fits an anchor, b fits a."""
    P = pz.true_partner()
    anchors = set(pz.anchors)
    for (a, fa_t), (t, tf) in P.items():
        if t in anchors and a not in anchors:
            for (x, fa_b), (b, fb) in P.items():
                if x == a and b not in anchors and b != a:
                    return t, tf, a, fa_t, fa_b, b, fb
    raise AssertionError("no chain found")


def world_with(pz, g, give0, **kw):
    free = [s.id for s in pz.shards if s.id not in pz.anchors]
    own = {sid: (0 if sid in give0 else 1 + k % (g.number_of_nodes() - 1)) for k, sid in enumerate(free)}
    return World(pz, g, EngineConfig(**kw), ownership=own)


def test_check_is_low_noise_and_new_information(pz30):
    w = world_with(pz30, nx.path_graph(2), set(), noise_sigma=0.3, check_noise=0.02)
    P = pz30.true_partner()
    errs, diffs = [], []
    for (a, fa), (b, fb) in list(P.items())[:40]:
        true = w.true_score(a, fa, b, fb)
        errs.append(abs(w.check_score(0, a, fa, b, fb) - true))
        diffs.append(abs(w.check_score(0, a, fa, b, fb) - w.noisy_score(0, a, fa, b, fb)))
    assert np.mean(errs) < 0.03                      # σ 0.02 (clipped at 1)
    assert np.mean(diffs) > 0.05                     # different noise from the agent's fit reading
    t, tf, a, fa_t, fa_b, b, fb = chain(pz30)
    # needs two placed (or joined) shards
    r = do(w, 0, ("check", a, fa_t, t, tf))
    assert not r["ok"] and "placed" in r["error"]


def test_remove_by_any_agent(pz30):
    t, tf, a, fa_t, fa_b, b, fb = chain(pz30)
    w = world_with(pz30, nx.path_graph(3), {a})
    assert do(w, 0, ("snap", a, fa_t, t, tf))["placed"]
    r = do(w, 0, ("check", a, fa_t, t, tf))
    assert r["ok"] and r["score"] > 0.85             # a correct seam checks out
    assert do(w, 2, ("remove", a))["ok"]             # agent 2 removes agent 0's shard
    assert w.holds(2, a) and not w.is_placed(a)
    assert any(m["type"] == "removed_by" and m["by"] == 2 for m in w.read_inbox(0))
    assert not do(w, 1, ("remove", t))["ok"]         # anchors stay


def test_visibility_of_neighbour_holdings(pz30):
    w = World(pz30, nx.path_graph(3), EngineConfig(seed=1))
    vis = w.neighbour_holdings(1)
    assert set(vis) == {0, 2} and vis[0] == w.held(0) and vis[2] == w.held(2)
    assert set(w.neighbour_holdings(0)) == {1}


def test_join_then_snap_group_places_both_correctly(pz30):
    t, tf, a, fa_t, fa_b, b, fb = chain(pz30)
    w = world_with(pz30, nx.path_graph(2), {a, b})
    r = do(w, 0, ("join", a, fa_b, b, fb))
    assert r["ok"] and r["joined"] and r["members"] == sorted([a, b])
    assert w.group_members(b) == sorted([a, b])
    assert do(w, 0, ("check", a, fa_b, b, fb))["score"] > 0.85     # joined seam can be checked
    assert not do(w, 0, ("join", a, fa_b, b, fb))["ok"]            # already one group
    r = do(w, 0, ("snap", b, fb, a, fa_b))                         # a is not placed: invalid
    assert not r["ok"]
    r = do(w, 0, ("snap", a, fa_t, t, tf))                         # snap the group via a
    assert r["placed"] and r["members"] == sorted([a, b])
    for x in (a, b):
        assert w.is_placed(x) and pose_ok(w.shards[x].pose, pz30.shards[x].true_pose)
    assert not w.groups and not w.group_of


def test_group_give_split_and_snap_via_non_root(pz30):
    t, tf, a, fa_t, fa_b, b, fb = chain(pz30)
    w = world_with(pz30, nx.path_graph(2), {a, b})
    assert do(w, 0, ("join", b, fb, a, fa_b))["joined"]            # b is the root this time
    r = do(w, 0, ("give", a, 1))                                  # the whole group moves
    assert r["ok"] and r["members"] == sorted([a, b]) and w.holds(1, a) and w.holds(1, b)
    assert do(w, 1, ("split", b))["ok"] and w.group_members(a) == [a] and not w.groups
    assert do(w, 1, ("join", b, fb, a, fa_b))["joined"]
    r = do(w, 1, ("snap", a, fa_t, t, tf))                        # a is not the root
    assert r["placed"]
    for x in (a, b):
        assert pose_ok(w.shards[x].pose, pz30.shards[x].true_pose)


def test_second_opinion_on_own_pair(pz30):
    t, tf, a, fa_t, fa_b, b, fb = chain(pz30)
    w = world_with(pz30, nx.path_graph(2), {a, b}, noise_sigma=0.2)
    rid = do(w, 0, ("request_compare", a, fa_b, 1, b, fb))["rid"]
    req = [m for m in w.read_inbox(1) if m["type"] == "compare_request"][0]
    assert req["kind"] == "own"
    res = do(w, 1, ("accept_compare", rid))
    assert res["ok"] and res["score"] == pytest.approx(w.noisy_score(1, b, fb, a, fa_b), abs=1e-4)


def test_groups_replay_exactly(pz30, tmp_path):
    t, tf, a, fa_t, fa_b, b, fb = chain(pz30)
    w = world_with(pz30, nx.path_graph(2), {a, b}, seed=5)
    path = tmp_path / "g.jsonl"
    lg = RunLogger(path, w, {})
    for act in [("join", a, fa_b, b, fb), ("give", b, 1)]:
        ag = 0
        while not w.is_idle(ag):
            w.step()
            lg.after_step()
        w.submit(ag, act)
        w.step()
        lg.after_step()
    for _ in range(3):
        w.step()
        lg.after_step()
    w.submit(1, ("snap", a, fa_t, t, tf))
    w.step()
    lg.after_step()
    lg.final({})
    lg.close()
    w2, ok, notes = replay(path, pz30)
    assert ok, notes
    assert w2.state_digest() == w.state_digest()
