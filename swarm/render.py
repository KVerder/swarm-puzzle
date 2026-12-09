"""Minimal software rasteriser (numpy z-buffer, orthographic, flat face colours + Lambert).

Used for the visual score (silhouette IoU, SSIM over fixed views) and for debug images.
No GPU / OpenGL dependency, so it runs headless and deterministically.
"""
from __future__ import annotations

import numpy as np

# fixed views: (azimuth deg, elevation deg)
DEFAULT_VIEWS = [(0, 10), (90, 10), (180, 10), (270, 10), (45, 60)]


def view_matrix(az_deg: float, el_deg: float) -> np.ndarray:
    """Rotation mapping world (y up) to camera (x right, y up, z towards viewer)."""
    az, el = np.radians(az_deg), np.radians(el_deg)
    Ry = np.array([[np.cos(az), 0, -np.sin(az)], [0, 1, 0], [np.sin(az), 0, np.cos(az)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(el), -np.sin(el)], [0, np.sin(el), np.cos(el)]])
    return Rx @ Ry


def rasterise(tris: np.ndarray, colours: np.ndarray, view: tuple[float, float], size: int = 192,
              centre=(0.0, 0.22, 0.0), half_extent: float = 0.26, light=(0.3, 0.5, 1.0),
              bg: float = 255.0) -> tuple[np.ndarray, np.ndarray]:
    """tris (n,3,3) world coords, colours (n,3) 0..255. Returns (rgb HxWx3 float, mask HxW bool)."""
    R = view_matrix(*view)
    P = (tris - np.asarray(centre)) @ R.T  # camera coords
    # face normals in camera space for shading; cull back faces
    nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    ln = np.linalg.norm(nrm, axis=1)
    ok = ln > 1e-18
    P, colours, nrm, ln = P[ok], colours[ok], nrm[ok], ln[ok]
    nrm = nrm / ln[:, None]
    front = nrm[:, 2] > 0
    P, colours, nrm = P[front], colours[front], nrm[front]
    L = np.asarray(light, float)
    L /= np.linalg.norm(L)
    shade = 0.35 + 0.65 * np.clip(nrm @ L, 0, 1)
    col = colours.astype(float) * shade[:, None]

    s = size / (2 * half_extent)
    X = (P[..., 0] + half_extent) * s
    Y = (half_extent - P[..., 1]) * s
    Z = P[..., 2]
    zbuf = np.full((size, size), -np.inf)
    img = np.full((size, size, 3), bg, float)
    x0 = np.clip(np.floor(X.min(1)).astype(int), 0, size - 1)
    x1 = np.clip(np.ceil(X.max(1)).astype(int), 0, size - 1)
    y0 = np.clip(np.floor(Y.min(1)).astype(int), 0, size - 1)
    y1 = np.clip(np.ceil(Y.max(1)).astype(int), 0, size - 1)
    for k in range(len(P)):
        if x1[k] < x0[k] or y1[k] < y0[k]:
            continue
        xs = np.arange(x0[k], x1[k] + 1) + 0.5
        ys = np.arange(y0[k], y1[k] + 1) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        (ax, bx, cx), (ay, by, cy) = X[k], Y[k]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        if not inside.any():
            continue
        z = w0 * Z[k, 0] + w1 * Z[k, 1] + w2 * Z[k, 2]
        sub = zbuf[y0[k]:y1[k] + 1, x0[k]:x1[k] + 1]
        upd = inside & (z > sub)
        sub[upd] = z[upd]
        img[y0[k]:y1[k] + 1, x0[k]:x1[k] + 1][upd] = col[k]
    return img, np.isfinite(zbuf)


def scene_triangles(puzzle, poses: dict[int, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """World triangles and colours for shards with the given poses."""
    from .geometry import apply
    T, C = [], []
    for sid, pose in poses.items():
        s = puzzle.shards[sid]
        V = apply(pose, s.mesh.vertices)
        T.append(V[s.mesh.faces])
        C.append(s.face_colours)
    if not T:
        return np.zeros((0, 3, 3)), np.zeros((0, 3))
    return np.concatenate(T), np.concatenate(C)


def render_views(puzzle, poses, views=DEFAULT_VIEWS, size=192):
    tris, cols = scene_triangles(puzzle, poses)
    return [rasterise(tris, cols, v, size) for v in views]


def save_png(path, img: np.ndarray) -> None:
    from PIL import Image
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path)


def contact_sheet(imgs: list[np.ndarray]) -> np.ndarray:
    return np.concatenate(imgs, axis=1)
