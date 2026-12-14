"""Geometry helpers: rigid transforms, planar fracture faces, face-to-face alignment.

Conventions
- All lengths in metres, poses are 4x4 homogeneous matrices `world_from_local`.
- A fracture face is planar (Voronoi cut). It is described in its shard's local frame by
  its outward unit normal `n`, area centroid `c`, area, and boundary polyline segments.
"""
from __future__ import annotations

import numpy as np

# ---------------------------------------------------------------- transforms


def make_pose(R: np.ndarray, t: np.ndarray) -> np.ndarray:
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = t
    return T


def inv_pose(T: np.ndarray) -> np.ndarray:
    R, t = T[:3, :3], T[:3, 3]
    return make_pose(R.T, -R.T @ t)


def apply(T: np.ndarray, pts: np.ndarray) -> np.ndarray:
    return pts @ T[:3, :3].T + T[:3, 3]


def apply_dir(T: np.ndarray, v: np.ndarray) -> np.ndarray:
    return v @ T[:3, :3].T


def random_rotation(rng: np.random.Generator) -> np.ndarray:
    """Uniform random rotation (QR of a Gaussian matrix, sign-fixed)."""
    q, r = np.linalg.qr(rng.normal(size=(3, 3)))
    q = q * np.sign(np.diag(r))
    if np.linalg.det(q) < 0:
        q[:, 0] = -q[:, 0]
    return q


def pose_distance(A: np.ndarray, B: np.ndarray, radius: float = 0.0) -> tuple[float, float]:
    """(translation error m, rotation error rad). `radius` unused, kept for API symmetry."""
    dt = float(np.linalg.norm(A[:3, 3] - B[:3, 3]))
    Rrel = A[:3, :3].T @ B[:3, :3]
    c = np.clip((np.trace(Rrel) - 1) / 2, -1.0, 1.0)
    return dt, float(np.arccos(c))


def plane_basis(n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic orthonormal in-plane basis (u, v) with u x v = n."""
    n = n / np.linalg.norm(n)
    a = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return u, v


def face_frame(n: np.ndarray, c: np.ndarray, flip: bool = False) -> np.ndarray:
    """Pose of a face frame (x,y in plane, z = n or -n) in the shard local frame."""
    z = -n if flip else n
    u, v = plane_basis(z)
    return make_pose(np.column_stack([u, v, z]), c)


# ---------------------------------------------------------------- 2D polyline distance


def point_segment_dist(P: np.ndarray, S0: np.ndarray, S1: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For points P (k,2) and segments S0->S1 (s,2): min distance per point and closest point."""
    # Work on scalar coordinate grids. The former (points, segments, 2)
    # projections allocated and reduced both coordinates at every ICP step.
    dx, dy = (S1 - S0).T
    length2 = np.maximum(dx * dx + dy * dy, 1e-30)
    x, y = P.T
    x0, y0 = S0.T
    t = np.clip(((x[:, None] - x0) * dx + (y[:, None] - y0) * dy) / length2, 0., 1.)
    px = x0 + t * dx
    py = y0 + t * dy
    dist2 = (x[:, None] - px) ** 2 + (y[:, None] - py) ** 2
    j = dist2.argmin(1)
    k = np.arange(len(P))
    return np.sqrt(dist2[k, j]), np.column_stack((px[k, j], py[k, j]))


def _batch_min_dist(P: np.ndarray, S0: np.ndarray, S1: np.ndarray) -> np.ndarray:
    """P (n,k,2) against segments (s,2): min distance (n,k)."""
    d = S1 - S0
    L2 = np.maximum((d * d).sum(1), 1e-30)
    w = P[:, :, None, :] - S0[None, None]  # (n,k,s,2)
    t = np.clip(np.einsum("nksj,sj->nks", w, d) / L2, 0.0, 1.0)
    diff = w - t[..., None] * d[None, None]
    return np.sqrt((diff * diff).sum(-1).min(-1))


def rot2(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s], [s, c]])


def procrustes2(src: np.ndarray, dst: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Best rigid 2D (R, t) with R@src+t ~ dst."""
    ms, md = src.mean(0), dst.mean(0)
    H = (src - ms).T @ (dst - md)
    U, _, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1] *= -1
        R = Vt.T @ U.T
    return R, md - R @ ms


def align_faces_2d(
    PA: np.ndarray, SA: tuple[np.ndarray, np.ndarray],
    PB: np.ndarray, SB: tuple[np.ndarray, np.ndarray],
    n_angles: int = 72, icp_iters: int = 60, return_all: bool = False,
):
    """Find rigid (R,t) mapping B's 2D boundary onto A's.

    PA/PB: boundary sample points (k,2); SA/SB: boundary segments (s0, s1) arrays.
    Returns R, t, symmetric RMS point-to-polyline residual (m); with return_all, every
    refined candidate (R, t, rms) sorted by rms.
    """
    def sym_rms(R, t):
        PBt = PB @ R.T + t
        dAB, _ = point_segment_dist(PBt, SA[0], SA[1])
        # A's points against transformed B segments
        S0 = SB[0] @ R.T + t
        S1 = SB[1] @ R.T + t
        dBA, _ = point_segment_dist(PA, S0, S1)
        return float(np.sqrt((np.mean(dAB ** 2) + np.mean(dBA ** 2)) / 2))

    # coarse rotation search about the (area) centroids, which coincide for a true match;
    # all angles at once: B points rotated by +th vs A segments, A points rotated by -th vs
    # B segments (same as B segments rotated by +th).
    th = np.linspace(0, 2 * np.pi, n_angles, endpoint=False)
    c, s_ = np.cos(th), np.sin(th)
    Rs = np.stack([np.stack([c, -s_], 1), np.stack([s_, c], 1)], 1)  # (n,2,2)
    PBr = np.einsum("nij,kj->nki", Rs, PB[::2])   # every 2nd point is enough for the coarse pass
    PAr = np.einsum("nji,kj->nki", Rs, PA[::2])   # R^T applied
    dAB = _batch_min_dist(PBr, SA[0], SA[1])
    dBA = _batch_min_dist(PAr, SB[0], SB[1])
    rms_all = np.sqrt((np.mean(dAB ** 2, 1) + np.mean(dBA ** 2, 1)) / 2)
    # Refine several starting rotations, not just the coarse best: near-symmetric faces
    # (e.g. rectangular wall strips) have a second basin ~180 deg away whose residual after
    # refinement is only ~10-40 um, and the coarse grid can land in it (found at 1000 shards,
    # 4 of 3056 true pairs). Candidates = circular local minima of the coarse residual within
    # 3x (+0.2 mm) of the best, at most 4.
    left, right = np.roll(rms_all, 1), np.roll(rms_all, -1)
    minima = np.where((rms_all <= left) & (rms_all <= right))[0]
    minima = minima[np.argsort(rms_all[minima])]
    best_r = rms_all[minima[0]]
    cands = [int(k) for k in minima if rms_all[k] <= 3 * best_r + 2e-4][:4]

    def refine(R, t):
        r = sym_rms(R, t)  # full-resolution residual (the coarse pass used every 2nd point)
        # symmetric ICP: B points -> closest points on A's boundary, and A points -> closest
        # points on (transformed) B's boundary, one Procrustes on both correspondence sets
        for _ in range(icp_iters):
            PBt = PB @ R.T + t
            _, cpA = point_segment_dist(PBt, SA[0], SA[1])
            _, cpB = point_segment_dist(PA, SB[0] @ R.T + t, SB[1] @ R.T + t)
            dR, dt = procrustes2(np.vstack([PBt, cpB]), np.vstack([cpA, PA]))
            R2, t2 = dR @ R, dR @ t + dt
            r2 = sym_rms(R2, t2)
            if r2 > r - 1e-9:  # converged (sub-nanometre improvement)
                break
            R, t, r = R2, t2, r2
        return R, t, r

    refined = sorted((refine(Rs[k], np.zeros(2)) for k in cands), key=lambda x: x[2])
    if return_all:
        return refined
    R, t, r = refined[0]
    return R, t, r


def relative_pose_from_2d(FA: np.ndarray, FB: np.ndarray, R2: np.ndarray, t2: np.ndarray) -> np.ndarray:
    """Pose of shard B in shard A's frame given face frames FA (A-local), FB (B-local, flipped z)
    and the in-plane 2D transform (B face coords -> A face coords)."""
    M = np.eye(4)
    M[:2, :2] = R2
    M[:2, 3] = t2
    return FA @ M @ inv_pose(FB)
