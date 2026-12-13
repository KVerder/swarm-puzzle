from copy import deepcopy
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from swarm.motion import duration, aligned_face_pose, snap_motion


def test_manual_centimetre_formula_matches_planner():
    for cm, radians in [(0, 0), (1, 0), (10, 0), (100, 0), (.1, 2.9), (0, .001)]:
        price = max(.015625*cm, (.005774*cm)**.5, .15625*abs(radians), .05) if cm or radians else 0
        assert duration(cm/100, radians) == pytest.approx(price)


def test_counterfactual_costs_use_no_hidden_assembled_poses():
    points = np.array([[0.,0.,0.],[.02,0.,0.],[0.,.06,0.]])
    geo = {"s0_V": points}
    faces = {}
    for shard, sign in ((0, 1), (1, -1)):
        faces[f"{shard}.0"] = {"centroid_m":points.mean(axis=0), "normal":[0,0,sign]}
        for suffix,verts in (("seg0",points),("seg1",np.roll(points, 1, axis=0))):
            geo[f"s{shard}_f0_{suffix}"] = verts
    identity = [0.,0.,0.,1.]
    initial = {0:[.2,0.,.06,*identity]}
    target = [.03,.05,.11,*Rotation.from_euler("z",.63).as_quat()]
    pair = ["0.0","1.0"]
    assert np.allclose(aligned_face_pose(geo,faces,pair,target), target)
    before = deepcopy(initial)
    for correct in (True, False):
        result = snap_motion(geo,faces,pair,initial,[.3,0,.1],correct,.2,visible_target=target)
        assert result["duration"] == sum(x["duration"] for x in result["segments"])
    assert initial == before


def test_cancel_costs_zero_and_exact_verifier_runs_only_after_approval(pz16, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import io
    import json
    import time
    from types import SimpleNamespace
    from scripts import logical_pilot as pilot
    from swarm.asset import save_puzzle

    assets = tmp_path / "fixture"
    assets.mkdir()
    save_puzzle(pz16, assets)
    public_path = tmp_path / "public.json"
    pilot.prepare(assets, tmp_path / "siblings.json", public_path)
    public = json.loads(public_path.read_text())
    with np.load(assets / "puzzle.npz") as archive:
        geo = {k:archive[k] for k in archive.files if k.endswith(("_pose","_V","_seg0","_seg1"))}
    verifier = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO("false\n"))
    offers = []
    def choose(host, obs, timeout):
        return {"action":"snap", "source":obs["held"][0][0], "target":obs["on_vase"][0][0]}
    def approve(host, packet):
        assert verifier.stdin.getvalue() == ""
        view = json.loads(packet["messages"][1]["content"])
        assert set(view["cost_quote"]) == {"if_correct","if_wrong"}
        offers.append(view["cost_quote"])
        return {"execute":len(offers) == 2}
    monkeypatch.setattr(pilot, "ask", choose)
    monkeypatch.setattr(pilot, "review_quote", approve)
    manifest = {"full_actions":True, "motion_revision":3, "assembly_revision":2, "request_revision":2,
                "inventory_visibility":"communicated", "cost_quote_revision":1, "action_history_revision":1,
                "single_attempt":True, "solo_diagnostic":True}
    output = io.StringIO()
    with ThreadPoolExecutor(1) as pool:
        score = pilot.trial(public,geo,verifier,"",0,1,2,pool,output,time.monotonic()+60,manifest=manifest)
    assert len(verifier.stdin.getvalue().splitlines()) == 1
    assert len(offers) == 2 and offers[0] == offers[1]
    events = [json.loads(l) for l in output.getvalue().splitlines()]
    paid = [e for e in events if e["type"] == "completed"]
    assert len(paid) == 1 and paid[0]["result"] is False
    assert paid[0]["duration"] == offers[1]["if_wrong"]["seconds"]
    assert score["elapsed_sim_seconds"] == round(paid[0]["duration"], 3)
