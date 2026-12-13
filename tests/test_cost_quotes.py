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
