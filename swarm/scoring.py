"""[F] Scoring. Uses ground truth; never called by agents or the engine's agent-facing API.

Metrics
- adjacency_accuracy: share of true adjacent shard pairs (excluding anchor-anchor pairs) whose
  pieces are both placed AND whose relative pose equals the true relative pose (within tol).
- placed_correct: share of non-anchor shards placed at their true world pose (anchors fix the
  frame, so no alignment step is needed).
- placed_wrong: count of non-anchor shards placed at a wrong pose.
- silhouette IoU and SSIM over fixed views of the placed assembly vs the complete vase.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from . import geometry as G
from .render import DEFAULT_VIEWS, rasterise, scene_triangles

TOL_TRANS = 1e-3            # m
TOL_ROT = np.radians(2.0)   # rad


def pose_ok(A: np.ndarray, B: np.ndarray) -> bool:
    dt, dr = G.pose_distance(A, B, 0)
    return dt <= TOL_TRANS and dr <= TOL_ROT


def adjacency_accuracy(puzzle, poses: dict[int, np.ndarray]) -> float:
    anchors = set(puzzle.anchors)
    pairs = {(a, b) for a, _, b, _ in puzzle.adjacency if not (a in anchors and b in anchors)}
    if not pairs:
        return 1.0
    ok = 0
    for a, b in pairs:
        if a in poses and b in poses:
            rel = G.inv_pose(poses[a]) @ poses[b]
            rel_true = G.inv_pose(puzzle.shards[a].true_pose) @ puzzle.shards[b].true_pose
            ok += pose_ok(rel, rel_true)
    return ok / len(pairs)


def placement_counts(puzzle, poses) -> tuple[int, int, int]:
    """(correct, wrong, total non-anchor)."""
    anchors = set(puzzle.anchors)
    c = w = 0
    for sid, P in poses.items():
        if sid in anchors:
            continue
        if pose_ok(P, puzzle.shards[sid].true_pose):
            c += 1
        else:
            w += 1
    return c, w, len(puzzle.shards) - len(anchors)


def ssim(x: np.ndarray, y: np.ndarray, sigma: float = 1.5, L: float = 255.0) -> float:
    """Mean SSIM of two greyscale images (Wang et al. 2004, Gaussian window)."""
    C1, C2 = (0.01 * L) ** 2, (0.03 * L) ** 2
    mx, my = gaussian_filter(x, sigma), gaussian_filter(y, sigma)
    sxx = gaussian_filter(x * x, sigma) - mx * mx
    syy = gaussian_filter(y * y, sigma) - my * my
    sxy = gaussian_filter(x * y, sigma) - mx * my
    m = ((2 * mx * my + C1) * (2 * sxy + C2)) / ((mx * mx + my * my + C1) * (sxx + syy + C2))
    return float(m.mean())


class VisualScorer:
    """Caches reference renders of the complete vase."""

    def __init__(self, puzzle, views=DEFAULT_VIEWS, size: int = 128):
        self.pz, self.views, self.size = puzzle, views, size
        ref = {s.id: s.true_pose for s in puzzle.shards}
        tris, cols = scene_triangles(puzzle, ref)
        self.ref = [rasterise(tris, cols, v, size) for v in views]

    def score(self, poses: dict[int, np.ndarray]) -> dict:
        tris, cols = scene_triangles(self.pz, poses)
        ious, ssims = [], []
        for (rimg, rmask), v in zip(self.ref, self.views):
            img, mask = rasterise(tris, cols, v, self.size)
            union = (mask | rmask).sum()
            ious.append(float((mask & rmask).sum() / union) if union else 1.0)
            ssims.append(ssim(img.mean(2), rimg.mean(2)))
        return {"silhouette_iou": float(np.mean(ious)), "ssim": float(np.mean(ssims))}


def score_state(puzzle, poses, visual: VisualScorer | None = None) -> dict:
    c, w, n = placement_counts(puzzle, poses)
    out = {"adjacency_accuracy": adjacency_accuracy(puzzle, poses),
           "placed_correct": c / n if n else 1.0, "n_correct": c, "n_wrong": w, "n_free": n}
    if visual is not None:
        out.update(visual.score(poses))
    return out
