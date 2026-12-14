"""Fuzz the engine with random (valid and invalid) actions from many agents and check
physical / bookkeeping invariants after every tick, then replay the log exactly."""
import networkx as nx
import numpy as np
import pytest

from swarm.engine import EngineConfig, World
from swarm.runlog import RunLogger, replay


def random_action(w: World, a: int, rng: np.random.Generator, part):
    n_shards = len(w.pz.shards)
    r = rng.random()
    held = w.held(a)
    placed = w.placed()
    nb = w.neighbours(a)
    any_shard = int(rng.integers(n_shards))
    if r < 0.05:
        return ("wait",)
    if r < 0.10:  # garbage
        return [("fly",), ("fit", 1), ("snap", -1, 0, 0, 0), ("give", any_shard, 999),
                ("accept_compare", 12345), ("remove", any_shard)][int(rng.integers(6))]
    if r < 0.35:
        s = int(rng.choice(held)) if held and rng.random() < 0.9 else any_shard
        t = int(rng.choice(placed + held)) if rng.random() < 0.9 else any_shard
        return ("fit", s, int(rng.integers(6)), t, int(rng.integers(6)))
    if r < 0.60:
        if held and rng.random() < 0.5:  # a true snap if possible
            sid = int(rng.choice(held))
            for fi in range(w.n_faces(sid)):
                p = part[(sid, fi)]
                if w.is_placed(p[0]):
                    return ("snap", sid, fi, p[0], p[1])
        s = int(rng.choice(held)) if held else any_shard
        t = int(rng.choice(placed))
        return ("snap", s, int(rng.integers(w.n_faces(s))), t, int(rng.integers(w.n_faces(t))))
    if r < 0.70:
        own = w.owned_placed(a)
        return ("remove", int(rng.choice(own)) if own and rng.random() < 0.8 else any_shard)
    if r < 0.82:
        to = int(rng.choice(nb)) if nb and rng.random() < 0.85 else int(rng.integers(w.n_agents))
        return ("give", int(rng.choice(held)) if held else any_shard, to)
    if r < 0.92:
        to = int(rng.choice(nb)) if nb else int(rng.integers(w.n_agents))
        theirs = w.held(to)
        return ("request_compare", int(rng.choice(held)) if held else any_shard, 0, to,
                int(rng.choice(theirs)) if theirs else any_shard, 0)
    if r < 0.99:   # bench groups and seam checks (2026-12-10 rules)
        k = rng.random()
        if k < 0.5 and len(held) >= 2:
            x, y = (int(v) for v in rng.choice(held, 2, replace=False))
            for fx in range(w.n_faces(x)):              # a true join if possible
                if part.get((x, fx), (None,))[0] == y and rng.random() < 0.7:
                    return ("join", x, fx, y, part[(x, fx)][1])
            return ("join", x, int(rng.integers(w.n_faces(x))), y, int(rng.integers(w.n_faces(y))))
        if k < 0.7:
            return ("split", int(rng.choice(held)) if held else any_shard)
        # Deliberately sample actual seams as well as arbitrary invalid pairs.
        if k < 0.88:
            seams = [(u,f,v,g) for u in placed for f,(v,g) in w.mated_faces(u).items()]
            if seams:
                return ("check", *seams[int(rng.integers(len(seams)))])
        pl = placed or [any_shard]
        u, v = int(rng.choice(pl)), int(rng.choice(pl))
        return ("check", u, int(rng.integers(6)), v, int(rng.integers(6)))
    inbox = [m for m in w.astate[a].inbox if m["type"] == "compare_request"]
    if inbox:
        m = inbox[int(rng.integers(len(inbox)))]
        return ("accept_compare" if rng.random() < 0.8 else "decline_compare", m["rid"])
    return ("wait",)


def check_invariants(w: World, initial_total: int):
    pz = w.pz
    # every shard: exactly one status; anchors fixed
    owners = {}
    for sid, st in w.shards.items():
        if st.anchor:
            assert st.placed and st.owner is None
            assert np.allclose(st.pose, pz.shards[sid].true_pose)
        else:
            assert st.owner is not None and 0 <= st.owner < w.n_agents
            assert (st.pose is not None) == st.placed
        owners[sid] = st.owner
    assert len(owners) == initial_total
    # cached indices agree with the state
    assert set(w.placed()) == {s for s, st in w.shards.items() if st.placed}
    for a in w.agents:
        assert set(w.held(a)) == {s for s, st in w.shards.items() if st.owner == a and not st.placed}
    # bench groups: members held by one agent, none placed, group_of consistent
    for g, grp in w.groups.items():
        mem = list(grp["rel"])
        assert len(mem) >= 2 and grp["root"] in mem
        assert len({w.shards[x].owner for x in mem}) == 1 and not any(w.shards[x].placed for x in mem)
        assert all(w.group_of[x] == g for x in mem)
        assert np.allclose(grp["rel"][grp["root"]], np.eye(4))
    assert set(w.group_of) == {x for grp in w.groups.values() for x in grp["rel"]}
    # no two placed shards overlap beyond tolerance
    for sid in w.placed():
        assert w.collides(sid, w.shards[sid].pose) == []


@pytest.mark.parametrize("graph_fn,seed,noise", [
    (lambda: nx.cycle_graph(5), 0, 0.0),
    (lambda: nx.star_graph(4), 1, 0.2),
    (lambda: nx.complete_graph(3), 2, 0.1),
    (lambda: nx.path_graph(4), 3, 0.3),
])
def test_fuzz_invariants_and_replay(tmp_path, pz16, graph_fn, seed, noise):
    g = graph_fn()
    w = World(pz16, g, EngineConfig(seed=seed, noise_sigma=noise, cost_fit=1, cost_snap=1, request_ttl=3,
                                    token_budget=3000))
    rng = np.random.default_rng(seed)
    part = pz16.true_partner()
    path = tmp_path / "fuzz.jsonl"
    lg = RunLogger(path, w)
    n_ok = n_err = 0
    for _ in range(120):
        for a in w.agents:
            if rng.random() < 0.85:
                w.submit(a, random_action(w, a, rng, part))
            if rng.random() < 0.3:  # mixed message traffic, some invalid
                to = ["all", int(rng.integers(w.n_agents)), "x", None][int(rng.integers(4))]
                w.submit_message(a, to, "m" * int(rng.integers(0, 700)))
        res = w.step()
        n_ok += sum(r["ok"] for r in res.values())
        assert w.tokens_used <= 3000
        n_err += sum(not r["ok"] for r in res.values())
        lg.after_step()
        check_invariants(w, len(pz16.shards))
    lg.final({})
    lg.close()
    assert n_ok > 50 and n_err > 20  # both paths exercised
    kinds = {h["action"][0] for h in w.history if "action" in h and h["result"]["ok"]}
    assert any("message" in h and h["result"]["ok"] for h in w.history)
    assert {"fit", "snap", "give", "request_compare", "join", "check"} <= kinds
    w2, ok, problems = replay(path, pz16)
    assert ok, problems[:5]
