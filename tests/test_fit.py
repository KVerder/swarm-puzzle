import numpy as np
import pytest

from swarm import geometry as G
from swarm.asset import Face
from swarm.fit import match_faces, score_from_match
from swarm.scoring import TOL_ROT, TOL_TRANS


def _true_rel(pz, a, b):
    return G.inv_pose(pz.shards[a].true_pose) @ pz.shards[b].true_pose


def test_true_pairs_recover_true_relative_pose(pz30):
    for a, i, b, j in pz30.adjacency:
        m = match_faces(pz30.shards[a].faces[i], pz30.shards[b].faces[j])
        dt, dr = G.pose_distance(m.rel_pose, _true_rel(pz30, a, b), 0)
        assert m.geo_rms < 1e-4, (a, i, b, j, m.geo_rms)
        assert dt < TOL_TRANS / 2 and dr < TOL_ROT / 2, (a, i, b, j, dt, dr)
        assert score_from_match(m) > 0.5


def test_scores_symmetric(pz16):
    for a, i, b, j in pz16.adjacency[:15]:
        s1 = score_from_match(match_faces(pz16.shards[a].faces[i], pz16.shards[b].faces[j]))
        s2 = score_from_match(match_faces(pz16.shards[b].faces[j], pz16.shards[a].faces[i]))
        assert s1 == pytest.approx(s2, abs=0.05)


def test_true_pairs_outscore_false_pairs(pz30):
    """Noise-free ranking: every true pair beats the 99th percentile of false pairs; AUC>0.99."""
    rng = np.random.default_rng(0)
    partner = pz30.true_partner()
    faces = [(s.id, k) for s in pz30.shards for k in range(len(s.faces))]
    true_s = [score_from_match(match_faces(pz30.shards[a].faces[i], pz30.shards[b].faces[j]))
              for a, i, b, j in pz30.adjacency]
    false_s = []
    while len(false_s) < 300:
        x, y = rng.choice(len(faces), 2, replace=False)
        (a, i), (b, j) = faces[x], faces[y]
        if a == b or partner[(a, i)] == (b, j):
            continue
        false_s.append(score_from_match(match_faces(pz30.shards[a].faces[i], pz30.shards[b].faces[j])))
    true_s, false_s = np.array(true_s), np.array(false_s)
    auc = (true_s[:, None] > false_s[None, :]).mean()
    assert auc > 0.99
    assert true_s.min() > np.percentile(false_s, 99)


def test_texture_off_is_geometry_only(pz30):
    a, i, b, j = pz30.adjacency[0]
    m = match_faces(pz30.shards[a].faces[i], pz30.shards[b].faces[j])
    assert score_from_match(m, use_texture=False) == pytest.approx(np.exp(-m.geo_rms / 1e-3) * m.area_ratio)
    assert m.tex_diff is not None and m.tex_diff < 0.03  # seam colours agree for true pairs


def _transform_face(f: Face, T: np.ndarray) -> Face:
    return Face(f.plane_key, f.tris, G.apply_dir(T, f.normal), G.apply(T, f.centroid), f.area,
                G.apply(T, f.seg0), G.apply(T, f.seg1), G.apply(T, f.samples), G.apply(T, f.csamples),
                f.colours)


def test_fit_invariant_to_local_frame(pz30):
    """Scores depend only on shard geometry, not on the (random) local frame."""
    rng = np.random.default_rng(1)
    for a, i, b, j in pz30.adjacency[:10]:
        fa, fb = pz30.shards[a].faces[i], pz30.shards[b].faces[j]
        T = G.make_pose(G.random_rotation(rng), rng.normal(size=3) * 0.1)
        s1 = score_from_match(match_faces(fa, fb))
        s2 = score_from_match(match_faces(fa, _transform_face(fb, T)))
        assert s1 == pytest.approx(s2, abs=0.02)
        # and the recovered pose composes correctly with the frame change
        m1, m2 = match_faces(fa, fb), match_faces(fa, _transform_face(fb, T))
        dt, dr = G.pose_distance(m2.rel_pose @ T, m1.rel_pose, 0)
        assert dt < 2e-4 and dr < 5e-3


def test_fit_does_not_read_truth():
    """Static check: fit.py and engine scoring paths must not touch true poses or adjacency."""
    import inspect

    import swarm.fit as fit
    src = inspect.getsource(fit)
    for banned in ("true_pose", "adjacency", "true_partner"):
        assert banned not in src


def test_area_gate_and_factor(pz30):
    from swarm.fit import AREA_GATE, fit_score, quick_reject
    faces = [f for s in pz30.shards for f in s.faces]
    small = min(faces, key=lambda f: f.area)
    big = max(faces, key=lambda f: f.area)
    assert quick_reject(small, big) and fit_score(small, big) == 0.0
    # gate never rejects a true pair
    for a, i, b, j in pz30.adjacency:
        assert not quick_reject(pz30.shards[a].faces[i], pz30.shards[b].faces[j])
    assert AREA_GATE == 0.5
