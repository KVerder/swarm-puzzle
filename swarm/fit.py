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


TIE_RMS = 1e-6  # m: orientations whose residuals differ by less than this are ties


def surface_continuity(fa: Face, fb: Face, rel: np.ndarray) -> float:
    """Mean agreement (dot product) of the surface normals on both sides of the seam when B is
    at `rel` in A's frame; 1 = surfaces continue smoothly. -inf if not measurable."""
    pb = G.apply(rel, fb.csamples)
    nb = G.apply_dir(rel, fb.snormals)
    okA = np.isfinite(fa.snormals).all(1)
    okB = np.isfinite(nb).all(1)
    if okA.sum() < 3 or okB.sum() < 3:
        return -np.inf
    A_pts, A_n = fa.csamples[okA], fa.snormals[okA]
    d2 = ((pb[okB][:, None, :] - A_pts[None]) ** 2).sum(2)
    nn = d2.argmin(1)
    return float((nb[okB] * A_n[nn]).sum(1).mean())


def seam_colour_diff(fa: Face, fb: Face, rel: np.ndarray) -> float | None:
    """Mean |dRGB|/255 along the seam with B at `rel` in A's frame, or None if too few
    samples have colour on both sides. Each B sample is compared with its 3 nearest A samples
    and the best agreement is kept: samples sit ~0.5 mm apart, so at a sharp pattern edge the
    single nearest one can fall on the other colour even for a perfect match."""
    pb = G.apply(rel, fb.csamples)
    d2 = ((pb[:, None, :] - fa.csamples[None]) ** 2).sum(2)
    nn = np.argsort(d2, axis=1)[:, :3]
    diff = np.abs(fa.colours[nn] - fb.colours[:, None, :]).mean(2)
    diff = np.where(np.isfinite(diff), diff, np.inf).min(1)
    ok = np.isfinite(diff) & np.isfinite(fb.colours).all(1)
    if ok.sum() < 4:
        return None
    return float(diff[ok].mean() / 255.0)


@dataclass(frozen=True)
class Match:
    rel_pose: np.ndarray      # pose of shard B in shard A's local frame
    geo_rms: float            # m
    tex_diff: float | None    # mean |dRGB|/255 over seam points with colour on both sides
    area_ratio: float         # min/max area


def boundary_2d(samples, seg0, seg1, frame):
    inv = G.inv_pose(frame)
    p = G.apply(inv, samples)[:, :2]
    s0 = G.apply(inv, seg0)[:, :2]
    s1 = G.apply(inv, seg1)[:, :2]
    return p, (s0, s1)


def boundary_score(faces, geometry, a, b):
    """Compare only the selected local outlines with their outward normals opposed."""
    areas = (faces[a]["area_cm2"], faces[b]["area_cm2"])
    ratio = min(areas) / max(areas) if max(areas) > 0 else 0.0
    if ratio < AREA_GATE:
        return 0.0
    projected = []
    for face, flip in ((a, False), (b, True)):
        shard, index = face.split(".")
        prefix = f"s{shard}_f{index}_"
        local = faces[face]
        centre = np.asarray(local["centroid_m"])
        frame = G.face_frame(np.asarray(local["normal"]), centre, flip=flip)
        projected.extend(boundary_2d(np.asarray(local["trace_cm"]) / 100 + centre,
                                     geometry[prefix + "seg0"], geometry[prefix + "seg1"], frame))
    _, _, rms = G.align_faces_2d(*projected)
    return geometry_score(rms, ratio)


def outline_handedness(face):
    """Signed asymmetry of a planar outline. Near-zero values are uninformative."""
    samples = np.asarray(face["trace_cm"])
    samples = samples - samples.mean(axis=0)
    _, _, axes = np.linalg.svd(samples, full_matrices=False)
    x = samples @ axes[0]
    y = samples @ np.cross(face["normal"], axes[0])
    # Reversing the arbitrary principal axis reverses both skewnesses.
    def skew(v):
        return np.mean(v**3) / max(np.mean(v**2)**1.5, 1e-12)
    asymmetry = skew(x) * skew(y)
    return int(np.sign(asymmetry)) if abs(asymmetry) >= 0.01 else 0


def match_faces(fa: Face, fb: Face) -> Match:
    FA = G.face_frame(fa.normal, fa.centroid, flip=False)
    FB = G.face_frame(fb.normal, fb.centroid, flip=True)
    PA, SA = boundary_2d(fa.samples, fa.seg0, fa.seg1, FA)
    PB, SB = boundary_2d(fb.samples, fb.seg0, fb.seg1, FB)
    cands = G.align_faces_2d(PA, SA, PB, SB, return_all=True)
    R2, t2, rms = cands[0]
    rel = G.relative_pose_from_2d(FA, FB, R2, t2)
    # Tie-break between geometrically equivalent orientations (centrally symmetric faces,
    # e.g. an exact parallelogram strip, fit 180 deg apart with the same residual): prefer the
    # one where the shard surfaces continue smoothly across the crack (glaze against glaze),
    # a cue you would feel by hand. Texture-independent. Found at 1000 shards (WORKLOG).
    # If the surface normals tie as well (a strip cut straight through a wall with parallel
    # inner/outer facets: the flip is the shard turned inside-out, locally identical), use the
    # seam colour: glaze vs inner wall is what you would see. Only the snap pose depends on
    # this; the score's texture knob is applied separately in score_from_match.
    ties = [c for c in cands[1:] if c[2] <= rms + TIE_RMS]
    if ties:
        def key(r):
            cont = surface_continuity(fa, fb, r) if fa.snormals is not None and fb.snormals is not None else -np.inf
            col = seam_colour_diff(fa, fb, r)
            return (round(cont, 2) if np.isfinite(cont) else -9.0, -(col if col is not None else 9.0))
        best = (key(rel), rel, rms)
        for R2c, t2c, rc in ties:
            relc = G.relative_pose_from_2d(FA, FB, R2c, t2c)
            k = key(relc)
            if k > best[0]:
                best = (k, relc, rc)
        _, rel, rms = best
    tex = seam_colour_diff(fa, fb, rel)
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


def geometry_score(rms, ratio):
    return float(np.exp(-rms / SIGMA_GEO) * ratio) if ratio >= AREA_GATE else 0.0


def score_from_match(m: Match, use_texture: bool = True) -> float:
    """exp(-rms/sigma_geo) * area_ratio [* exp(-tex/sigma_tex)], 0 if area ratio < gate.
    The area factor stops tiny faces from scoring high against any other small face (the
    residual is absolute, so two 1 mm^2 slivers always "fit" within 1 mm)."""
    s = geometry_score(m.geo_rms, m.area_ratio)
    if use_texture and m.tex_diff is not None:
        s *= np.exp(-m.tex_diff / SIGMA_TEX)
    return float(s)


def fit_score(fa: Face, fb: Face, use_texture: bool = True) -> float:
    return 0.0 if quick_reject(fa, fb) else score_from_match(match_faces(fa, fb), use_texture)
