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
    # each B sample is compared with its 3 nearest A samples and the best colour agreement is
    # kept: samples sit ~0.5 mm apart, so at a sharp pattern edge the single nearest sample can
    # fall on the other colour even for a perfect match
    pb = G.apply(rel, fb.csamples)
    d2 = ((pb[:, None, :] - fa.csamples[None]) ** 2).sum(2)
    nn = np.argsort(d2, axis=1)[:, :3]                       # (k,3)
    ca = fa.colours[nn]                                      # (k,3,rgb)
    cb = fb.colours
    diff = np.abs(ca - cb[:, None, :]).mean(2)               # (k,3), NaN where no colour
    diff = np.where(np.isfinite(diff), diff, np.inf).min(1)
    ok = np.isfinite(diff) & np.isfinite(cb).all(1)
    if ok.sum() >= 4:
        tex = float(diff[ok].mean() / 255.0)
    return Match(rel, rms, tex, area_ratio(fa, fb))


# score scale parameters (see WORKLOG for the measurements behind them)
SIGMA_GEO = 1.0e-3   # m
SIGMA_TEX = 0.08     # fraction of 255
AREA_GATE = 0.5      # faces whose areas differ by more than 2x are rejected at a glance


def area_ratio(fa: Face, fb: Face) -> float:
    return min(fa.area, fb.area) / max(fa.area, fb.area)


def quick_reject(fa: Face, fb: Face) -> bool:
    """Edges of clearly different size: score is 0 without aligning them."""
    return area_ratio(fa, fb) < AREA_GATE


def score_from_match(m: Match, use_texture: bool = True) -> float:
    """exp(-rms/sigma_geo) * area_ratio [* exp(-tex/sigma_tex)], 0 if area ratio < gate.
    The area factor stops tiny faces from scoring high against any other small face (the
    residual is absolute, so two 1 mm^2 slivers always "fit" within 1 mm)."""
    if m.area_ratio < AREA_GATE:
        return 0.0
    s = np.exp(-m.geo_rms / SIGMA_GEO) * m.area_ratio
    if use_texture and m.tex_diff is not None:
        s *= np.exp(-m.tex_diff / SIGMA_TEX)
    return float(s)


def fit_score(fa: Face, fb: Face, use_texture: bool = True) -> float:
    return 0.0 if quick_reject(fa, fb) else score_from_match(match_faces(fa, fb), use_texture)
