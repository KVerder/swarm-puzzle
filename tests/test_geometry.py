import numpy as np
import pytest

from swarm import geometry as G


def test_random_rotation_is_proper_and_uniform():
    rng = np.random.default_rng(0)
    Rs = np.array([G.random_rotation(rng) for _ in range(3000)])
    for R in Rs[:50]:
        assert np.allclose(R @ R.T, np.eye(3), atol=1e-12) and np.linalg.det(R) == pytest.approx(1)
    # uniform (Haar) rotations: E[R] = 0 and the rotated x-axis is uniform on the sphere
    assert np.abs(Rs.mean(0)).max() < 0.05
    x = Rs[:, :, 0]
    assert np.abs(x.mean(0)).max() < 0.05 and np.allclose((x ** 2).mean(0), 1 / 3, atol=0.03)


def test_pose_inverse_and_apply():
    rng = np.random.default_rng(1)
    T = G.make_pose(G.random_rotation(rng), rng.normal(size=3))
    P = rng.normal(size=(10, 3))
    assert np.allclose(G.apply(G.inv_pose(T), G.apply(T, P)), P)
    assert np.allclose(T @ G.inv_pose(T), np.eye(4))
    dt, dr = G.pose_distance(T, T, 0)
    assert dt == pytest.approx(0) and dr == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("n", [[0, 0, 1], [1, 0, 0], [0.3, -0.5, 0.8], [0.95, 0.1, 0.0]])
def test_plane_basis_right_handed(n):
    n = np.array(n, float) / np.linalg.norm(n)
    u, v = G.plane_basis(n)
    assert np.allclose([u @ u, v @ v, u @ v, u @ n, v @ n], [1, 1, 0, 0, 0], atol=1e-12)
    assert np.allclose(np.cross(u, v), n)


def test_face_frames_put_faces_against_each_other():
    """relative_pose_from_2d with identity 2D transform: B's face centroid lands on A's and the
    normals end up opposed."""
    rng = np.random.default_rng(2)
    nA, nB = rng.normal(size=3), rng.normal(size=3)
    nA, nB = nA / np.linalg.norm(nA), nB / np.linalg.norm(nB)
    cA, cB = rng.normal(size=3), rng.normal(size=3)
    FA = G.face_frame(nA, cA)
    FB = G.face_frame(nB, cB, flip=True)
    rel = G.relative_pose_from_2d(FA, FB, np.eye(2), np.zeros(2))
    assert np.allclose(G.apply(rel, cB[None])[0], cA)
    assert np.allclose(G.apply_dir(rel, nB[None])[0], -nA)


def test_point_segment_distance():
    P = np.array([[0.5, 1.0], [2.0, 0.0], [-1.0, 0.0]])
    d, cp = G.point_segment_dist(P, np.array([[0.0, 0.0]]), np.array([[1.0, 0.0]]))
    assert np.allclose(d, [1.0, 1.0, 1.0])
    assert np.allclose(cp, [[0.5, 0], [1, 0], [0, 0]])


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_coordinate_grid_preserves_segment_projections(dtype):
    # Keep the original broadcast implementation as an independent oracle.
    rng = np.random.default_rng(42)
    for i in range(500):
        points = rng.normal(size=(i % 37 + 1, 2)).astype(dtype)
        a = rng.normal(size=(i % 19 + 2, 2)).astype(dtype)
        b = rng.normal(size=a.shape).astype(dtype)
        b[0] = a[0]
        a[1], b[1] = a[0], b[0]
        d = b - a
        length2 = np.maximum((d * d).sum(1), 1e-30)
        w = points[:, None, :] - a[None, :, :]
        t = np.clip((w * d[None]).sum(2) / length2[None], 0.0, 1.0)
        proj = a[None] + t[..., None] * d[None]
        dist2 = ((points[:, None, :] - proj) ** 2).sum(2)
        k, j = np.arange(len(points)), dist2.argmin(1)
        distance, closest = G.point_segment_dist(points, a, b)
        np.testing.assert_array_equal(distance, np.sqrt(dist2[k, j]))
        np.testing.assert_array_equal(closest, proj[k, j])
