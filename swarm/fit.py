"""Face-to-face fit: geometry-only matching of two planar fracture faces.

`match_faces` computes, from shard-local geometry only (never from ground truth):
- the rigid pose that puts face j of shard B against face i of shard A (normals opposed,
  boundaries overlaid), used by `snap`;
- a geometric residual (RMS point-to-boundary distance, m);
- a texture residual along the seam (mean RGB difference of surface points, 0..1) or None.

`fit_score` turns these into a [0,1] score. Noise is added per agent in the engine.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import geometry as G
from .asset import Face


@dataclass(frozen=True)
class Match:
    rel_pose: np.ndarray      # pose of shard B in shard A's local frame
    geo_rms: float            # m
    tex_diff: float | None    # mean |dRGB|/255 over seam points with colour on both sides
    area_ratio: float         # min/max area


def _face_2d(face: Face, frame: np.ndarray):
    inv = G.inv_pose(frame)
    p = G.apply(inv, face.samples)[:, :2]
    s0 = G.apply(inv, face.seg0)[:, :2]
    s1 = G.apply(inv, face.seg1)[:, :2]
    return p, (s0, s1)


def match_faces(fa: Face, fb: Face) -> Match:
    FA = G.face_frame(fa.normal, fa.centroid, flip=False)
    FB = G.face_frame(fb.normal, fb.centroid, flip=True)
    PA, SA = _face_2d(fa, FA)
    PB, SB = _face_2d(fb, FB)
    R2, t2, rms = G.align_faces_2d(PA, SA, PB, SB)
    rel = G.relative_pose_from_2d(FA, FB, R2, t2)
    # texture continuity: bring B's seam samples into A's frame, pair with nearest A sample
    tex = None
    pb = G.apply(rel, fb.csamples)
    d2 = ((pb[:, None, :] - fa.csamples[None]) ** 2).sum(2)
    nn = d2.argmin(1)
    ca, cb = fa.colours[nn], fb.colours
    ok = np.isfinite(ca).all(1) & np.isfinite(cb).all(1)
    if ok.sum() >= 4:
        tex = float(np.abs(ca[ok] - cb[ok]).mean() / 255.0)
    ar = min(fa.area, fb.area) / max(fa.area, fb.area)
    return Match(rel, rms, tex, ar)


# score scale parameters (tuned in tests/calibration, see WORKLOG)
SIGMA_GEO = 1.0e-3   # m
SIGMA_TEX = 0.08     # fraction of 255


def score_from_match(m: Match, use_texture: bool = True) -> float:
    s = np.exp(-m.geo_rms / SIGMA_GEO)
    if use_texture and m.tex_diff is not None:
        s *= np.exp(-m.tex_diff / SIGMA_TEX)
    return float(s)
