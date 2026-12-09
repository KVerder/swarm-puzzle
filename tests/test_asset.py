import networkx as nx
import numpy as np
import pytest
from scipy.stats import spearmanr

from swarm import geometry as G
from swarm.asset import build_puzzle, load_puzzle, save_puzzle


def test_vase_is_closed_volume(vase):
    assert vase.mesh.is_volume
    lo, hi = vase.mesh.bounds
    assert lo[1] == pytest.approx(0, abs=1e-9)                       # base on y=0
    assert abs(lo[0] + hi[0]) < 1e-9 and abs(lo[2] + hi[2]) < 1e-9   # centred on axis
    assert 0.43 < hi[1] < 0.45                                       # ~44 cm tall
    assert vase.texture.shape[:2] == (2048, 2048)


def test_texture_lookup_is_on_surface(vase):
    pts, _ = __import__("trimesh").sample.sample_surface(vase.mesh, 200, seed=0)
    col = vase.colour_at(np.asarray(pts))
    assert np.isfinite(col).all()
    assert np.isnan(vase.colour_at(np.array([[0.0, 0.2, 0.0]]))).all()  # vase interior air


@pytest.mark.parametrize("fixture", ["pz16", "pz30"])
def test_volume_conserved_and_shards_valid(fixture, request):
    pz = request.getfixturevalue(fixture)
    assert pz.params["shard_volume_sum"] == pytest.approx(pz.params["vase_volume"], rel=1e-6)
    for s in pz.shards:
        assert s.mesh.is_watertight, s.id
        assert s.volume > 0
        assert len(s.faces) >= 1


@pytest.mark.parametrize("fixture", ["pz16", "pz30"])
def test_every_face_has_exactly_one_partner(fixture, request):
    pz = request.getfixturevalue(fixture)
    assert pz.params["unmatched_faces"] == 0
    seen = {}
    for a, i, b, j in pz.adjacency:
        assert a < b
        for k in ((a, i), (b, j)):
            assert k not in seen, f"face {k} matched twice"
            seen[k] = True
    all_faces = {(s.id, k) for s in pz.shards for k in range(len(s.faces))}
    assert set(seen) == all_faces


@pytest.mark.parametrize("fixture", ["pz16", "pz30"])
def test_true_partner_faces_coincide_in_world(fixture, request):
    pz = request.getfixturevalue(fixture)
    for a, i, b, j in pz.adjacency:
        fa, fb = pz.shards[a].faces[i], pz.shards[b].faces[j]
        ca = G.apply(pz.shards[a].true_pose, fa.centroid[None])[0]
        cb = G.apply(pz.shards[b].true_pose, fb.centroid[None])[0]
        na = G.apply_dir(pz.shards[a].true_pose, fa.normal[None])[0]
        nb = G.apply_dir(pz.shards[b].true_pose, fb.normal[None])[0]
        assert np.linalg.norm(ca - cb) < 1e-5
        assert na @ nb < -0.999
        assert fa.area == pytest.approx(fb.area, rel=1e-3)


@pytest.mark.parametrize("fixture", ["pz16", "pz30"])
def test_solvable_adjacency_graph_connected(fixture, request):
    pz = request.getfixturevalue(fixture)
    g = nx.Graph()
    g.add_nodes_from(s.id for s in pz.shards)
    g.add_edges_from((a, b) for a, _, b, _ in pz.adjacency)
    assert nx.is_connected(g)


def test_anchors_spread_base_belly_rim(pz30, vase):
    assert len(set(pz30.anchors)) == 3
    h = [pz30.shards[a].true_pose[1, 3] for a in pz30.anchors]
    H = vase.mesh.bounds[1, 1]
    assert h[0] < 0.25 * H and 0.25 * H < h[1] < 0.75 * H and h[2] > 0.7 * H


def test_no_leakage_in_local_frames_or_ids(pz30):
    # local frames: origin at the shard centroid, random orientation
    for s in pz30.shards:
        assert np.linalg.norm(s.mesh.center_mass) < 1e-6
        assert not np.allclose(s.true_pose[:3, :3], np.eye(3), atol=0.05)
    # ids are shuffled: no correlation between id and height / azimuth
    ids = [s.id for s in pz30.shards]
    heights = [s.true_pose[1, 3] for s in pz30.shards]
    assert abs(spearmanr(ids, heights).statistic) < 0.6


def test_deterministic(vase, pz16):
    again = build_puzzle(vase, 16, 0.0, seed=3)
    assert again.adjacency == pz16.adjacency and again.anchors == pz16.anchors
    for a, b in zip(again.shards, pz16.shards):
        assert np.array_equal(a.true_pose, b.true_pose)
        assert np.array_equal(a.mesh.vertices, b.mesh.vertices)
    other = build_puzzle(vase, 16, 0.0, seed=4)
    assert other.adjacency != pz16.adjacency


def test_save_load_roundtrip(tmp_path, pz16):
    save_puzzle(pz16, tmp_path / "p")
    p2 = load_puzzle(tmp_path / "p")
    assert p2.adjacency == pz16.adjacency and p2.anchors == pz16.anchors and p2.params == pz16.params
    for a, b in zip(p2.shards, pz16.shards):
        assert np.array_equal(a.mesh.vertices, b.mesh.vertices)
        assert np.array_equal(a.face_colours, b.face_colours)
        for fa, fb in zip(a.faces, b.faces):
            assert np.array_equal(fa.samples, fb.samples)
            assert np.array_equal(fa.colours, fb.colours, equal_nan=True)


def test_heterogeneity_increases_size_spread(vase):
    def cv(pz):
        v = np.array([s.volume for s in pz.shards])
        return v.std() / v.mean()
    uni = build_puzzle(vase, 40, 0.0, seed=5)
    het = build_puzzle(vase, 40, 0.9, seed=5)
    assert cv(het) > 1.3 * cv(uni)


def test_shard_count_close_to_seed_count(pz30, pz16):
    # dust merging may remove a few pieces; component splitting may add some
    assert abs(pz30.params["n_shards"] - 30) <= 3
    assert abs(pz16.params["n_shards"] - 16) <= 2


def test_face_indices_do_not_leak_partner(vase):
    """Regression: fracture order made partner faces share an index ~2x chance."""
    pz = build_puzzle(vase, 100, 0.0, seed=11)
    nf = {s.id: len(s.faces) for s in pz.shards}
    same = np.mean([i == j for a, i, b, j in pz.adjacency])
    expected = np.mean([min(nf[a], nf[b]) / (nf[a] * nf[b]) for a, i, b, j in pz.adjacency])
    sd = np.sqrt(expected * (1 - expected) / len(pz.adjacency))
    assert abs(same - expected) < 3.5 * sd, (same, expected)


def test_face_tris_and_colours_consistent_after_shuffle(pz30):
    """Face.tris must point at triangles lying on the face plane, coloured clay."""
    from swarm.asset import CLAY_RGB
    for s in pz30.shards:
        V, F = s.mesh.vertices, s.mesh.faces
        for f in s.faces:
            d = np.abs((V[F[f.tris]] - f.centroid) @ f.normal)
            assert d.max() < 1e-5
            assert (s.face_colours[f.tris] == np.array(CLAY_RGB, np.uint8)).all()
            assert s.mesh.area_faces[f.tris].sum() == pytest.approx(f.area, rel=1e-6)


def test_true_pose_assembly_renders_like_original(vase, pz30):
    """BUILD_PLAN P0 check: all shards at their true poses look like the unbroken vase."""
    from swarm.render import DEFAULT_VIEWS, rasterise, scene_triangles
    tris, cols = scene_triangles(pz30, {s.id: s.true_pose for s in pz30.shards})
    orig = vase.mesh.vertices[vase.mesh.faces]
    ocol = np.full((len(orig), 3), 128.0)
    for v in DEFAULT_VIEWS:
        _, m1 = rasterise(tris, cols, v, 160)
        _, m2 = rasterise(orig, ocol, v, 160)
        iou = (m1 & m2).sum() / (m1 | m2).sum()
        assert iou > 0.999, (v, iou)


def test_texture_orientation_matches_trimesh(vase):
    """Our UV->texel lookup (glTF v flipped) must agree with trimesh's own conversion."""
    import trimesh
    sc = trimesh.load(vase_path())
    g = list(sc.geometry.values())[0]
    ref = g.visual.to_color().vertex_colors[:, :3].astype(float)
    idx = np.random.default_rng(0).choice(len(ref), 500, replace=False)
    ours = vase.colour_at(vase.tex_mesh.vertices[idx])
    assert np.abs(ours - ref[idx]).mean() < 2.0


def vase_path():
    from pathlib import Path
    return str(Path(__file__).resolve().parents[1] / "polyhaven-antique-ceramic-vase-01.glb")


def test_heterogeneity_does_not_change_shard_count(vase):
    """Regression: clustered seeds used to make crumbs that dust-merging removed, so h also
    changed the shard count (30 seeds -> 21-27 shards at h=0.5-0.9)."""
    cvs = []
    for h in (0.0, 0.5, 0.9):
        pz = build_puzzle(vase, 100, h, seed=2)
        assert abs(len(pz.shards) - 100) <= 3, (h, len(pz.shards))
        v = np.array([s.volume for s in pz.shards])
        cvs.append(v.std() / v.mean())
    assert cvs[0] < cvs[1] < cvs[2]
