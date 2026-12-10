"""Refined rule agent (swarm/rules.py): runs, communicates, every rule can be switched off,
verification removes a wrong placement, offers end with a give to the best bidder, replay."""
import networkx as nx
import numpy as np

from swarm.analysis import timeline
from swarm.baselines import run
from swarm.engine import EngineConfig, World
from swarm.rules import ALL_RULES, RuleAgent, canon
from swarm.runlog import RunLogger, replay


def test_canon_and_likelihood(pz30):
    assert canon(5, 1, 2, 0) == canon(2, 0, 5, 1) == (2, 0, 5, 1)
    w = World(pz30, nx.path_graph(2), EngineConfig(seed=1))
    ag = RuleAgent(seed=0)
    P = pz30.true_partner()
    (a, fa), (b, fb) = next(iter(P.items()))
    L = ag.likelihood(w, 0, a, [b])
    assert 0 < L <= 1 and L >= 0.3          # partner faces are near-identical in perceived size


def _run(pz, g, tmp_path, rules=None, ticks=500, sigma=0.2, name="r"):
    w = World(pz, g, EngineConfig(seed=3, noise_sigma=sigma))
    kw = {} if rules is None else {"rules": rules}
    ag = {a: RuleAgent(sigma_hat=sigma, seed=a, **kw) for a in g.nodes}
    path = tmp_path / f"{name}.jsonl"
    lg = RunLogger(path, w, {})
    run(w, ag, ticks, lg)
    lg.close()
    return w, path


def test_all_rules_run_and_replay(pz30, tmp_path):
    w, path = _run(pz30, nx.cycle_graph(4), tmp_path)
    tl = timeline(path)
    kinds = {h["action"][0] for h in w.history if "action" in h and h["result"]["ok"]}
    assert {"fit", "snap", "check"} <= kinds
    assert tl["messages_sent"] > 0
    assert tl["final_correct"] >= 15 and tl["final_wrong"] <= 2
    _, ok, notes = replay(path, pz30)
    assert ok, notes


def test_rules_switch_off(pz30, tmp_path):
    only_vase = {r: r == "vase" for r in ALL_RULES}
    w, path = _run(pz30, nx.cycle_graph(4), tmp_path, rules=only_vase, ticks=300, name="v")
    kinds = {h["action"][0] for h in w.history if "action" in h and h["result"]["ok"]}
    assert "snap" in kinds and not kinds & {"check", "join", "give", "accept_compare"}
    no_vase = {r: r != "vase" for r in ALL_RULES}
    w2, _ = _run(pz30, nx.cycle_graph(4), tmp_path, rules=no_vase, ticks=150, name="nv")
    assert not any("action" in h and h["action"][0] == "snap" for h in w2.history)


def test_verification_removes_a_wrong_placement(pz30):
    w = World(pz30, nx.path_graph(2), EngineConfig(seed=4, noise_sigma=0.2))
    P = pz30.true_partner()
    wrong = None
    for x in w.held(0):
        for fx in range(w.n_faces(x)):
            for (t, tf) in w.open_faces():
                if P.get((x, fx)) != (t, tf):
                    w2 = World(pz30, nx.path_graph(2), EngineConfig(seed=4))
                    w2.submit(0, ("snap", x, fx, t, tf))
                    if w2.step()[0].get("placed"):
                        wrong = (x, fx, t, tf)
                        break
            if wrong:
                break
        if wrong:
            break
    assert wrong is not None
    ag = RuleAgent(sigma_hat=0.2, seed=0)
    ag._last = ("snap", wrong)
    w.submit(0, ("snap", *wrong))
    ag.observe(0, w.step()[0])
    acts = []
    for _ in range(40):
        if w.is_idle(0):
            ag.before_tick(w, 0)
            a = ag.act(w, 0)
            if a is None:
                break
            acts.append(a[0])
            w.submit(0, a)
            ag.observe(0, w.step()[0])
            if a[0] == "remove":
                break
        else:
            w.step()
    assert acts[:2] == ["check", "remove"]
    assert not w.is_placed(wrong[0]) and canon(*wrong) in ag.bad


def test_offer_goes_to_best_bidder(pz30):
    g = nx.star_graph(2)                          # 0 is the hub; 1 and 2 are neighbours of 0
    w = World(pz30, g, EngineConfig(seed=5))
    ags = {a: RuleAgent(seed=a) for a in range(3)}
    sid = w.held(0)[0]
    ags[0].my_offers[sid] = {"deadline": w.tick + 5, "bids": {}}
    w.submit_message(0, "all", f"offer {sid}")
    w.step()
    for a in (1, 2):
        ags[a].before_tick(w, a)                  # both bid with their own likelihood
    w.step()
    ags[0].before_tick(w, 0)
    bids = ags[0].my_offers[sid]["bids"]
    assert bids and set(bids) <= {1, 2}
    best = max(sorted(bids), key=lambda b: bids[b])
    for _ in range(6):
        w.step()
    act = ags[0].act(w, 0)
    assert act == ("give", sid, best)
