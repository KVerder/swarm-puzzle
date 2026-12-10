"""[A] Asset pipeline: load the vase, fracture it with a Voronoi partition, and produce
shards with true poses, fracture faces, ground-truth adjacency and anchor shards.

Output (a `Puzzle`) is fully deterministic given (glb, n_seeds, heterogeneity, seed).
Shard geometry is stored in a random local frame (random rotation, origin at the shard's
centroid) and shard ids are shuffled, so neither ids nor local coordinates leak the
solution.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh
from scipy.spatial import Delaunay, cKDTree

from . import geometry as G

CLAY_RGB = (196, 170, 140)  # colour shown for fracture (unglazed) surfaces
PLANE_EPS = 2e-6            # m, a vertex is "on" a cut plane within this distance
MIN_FACE_AREA = 1e-7        # m^2 (0.1 mm^2); smaller planar regions are numeric slivers
BOUNDARY_SAMPLES = 64
COLOUR_SAMPLES = 256        # denser seam samples for texture continuity


# ====================================================================== vase


@dataclass
class Vase:
    mesh: trimesh.Trimesh          # merged, watertight, normalised (y up, base at y=0, axis x=z=0)
    tex_mesh: trimesh.Trimesh      # unmerged (UV seams intact), same frame, for texture lookup
    uv: np.ndarray                 # per tex_mesh vertex
    texture: np.ndarray            # HxWx3 uint8

    def colour_at(self, pts: np.ndarray, max_dist: float = 1e-4) -> np.ndarray:
        """RGB (float 0..255) of the original surface at points; NaN where a point is not
        on the original surface (e.g. inside the wall)."""
        out = np.full((len(pts), 3), np.nan)
        if len(pts) == 0:
            return out
        cp, dist, tri = trimesh.proximity.closest_point(self.tex_mesh, pts)
        ok = dist < max_dist
        if ok.any():
            f = self.tex_mesh.faces[tri[ok]]
            bary = trimesh.triangles.points_to_barycentric(self.tex_mesh.vertices[f], cp[ok])
            uv = (self.uv[f] * bary[:, :, None]).sum(1)
            H, W = self.texture.shape[:2]
            x = np.clip((uv[:, 0] % 1.0) * (W - 1), 0, W - 1).round().astype(int)
            y = np.clip((1.0 - (uv[:, 1] % 1.0)) * (H - 1), 0, H - 1).round().astype(int)
            out[ok] = self.texture[y, x, :3]
        return out


def load_vase(path: str | Path) -> Vase:
    scene = trimesh.load(str(path))
    geoms = list(scene.geometry.values()) if isinstance(scene, trimesh.Scene) else [scene]
    if len(geoms) != 1:
        raise ValueError(f"expected one mesh in {path}, found {len(geoms)}")
    g = geoms[0]
    v = np.asarray(g.vertices, dtype=np.float64)
    lo, hi = v.min(0), v.max(0)
    shift = np.array([-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2])
    v = v + shift
    faces = np.asarray(g.faces)
    tex_mesh = trimesh.Trimesh(v, faces, process=False)
    mesh = trimesh.Trimesh(v.copy(), faces.copy(), process=False)
    mesh.merge_vertices(merge_tex=True, merge_norm=True)
    if not mesh.is_volume:
        raise ValueError("vase mesh is not a closed volume after merging vertices")
    tex = g.visual.material.baseColorTexture
    texture = np.asarray(tex.convert("RGB"))
    return Vase(mesh=mesh, tex_mesh=tex_mesh, uv=np.asarray(g.visual.uv, dtype=np.float64), texture=texture)


# ====================================================================== seeds


def mid_wall_candidates(mesh: trimesh.Trimesh, n: int, rng: np.random.Generator) -> np.ndarray:
    """Points on the mid-surface of the wall: sample the surface, cast a ray inward and
    move halfway to the opposite surface. Seeds placed here give through-wall cuts, i.e.
    sherd-like shards instead of a wall split into inner/outer layers."""
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=int(rng.integers(2**31)))
    nrm = mesh.face_normals[fidx]
    origins = pts - nrm * 1e-6
    loc, ridx, _ = mesh.ray.intersects_location(origins, -nrm, multiple_hits=False)
    t = np.full(len(pts), np.nan)
    t[ridx] = np.linalg.norm(loc - origins[ridx], axis=1)
    ok = np.isfinite(t) & (t > 1e-4) & (t < 0.05)
    return pts[ok] - nrm[ok] * (t[ok, None] / 2)


def sample_seeds(mesh: trimesh.Trimesh, n: int, heterogeneity: float, rng: np.random.Generator,
                 min_dist: float = 2e-3) -> np.ndarray:
    """n seeds. heterogeneity h in [0,1]: fraction of seeds drawn from Gaussian clusters
    (small shards there, large elsewhere). h=0 -> uniform over the wall.
    Cluster width scales with the uniform seed spacing s0 = sqrt(mid-wall area / n):
    sigma = 0.5 * s0, so h means the same thing at every shard count (a fixed 2 cm made
    crumbs at n=30 and barely clustered at n=1000; see WORKLOG)."""
    cand = mid_wall_candidates(mesh, max(30 * n, 6000), rng)
    n_cl = int(round(heterogeneity * n))
    chosen: list[int] = []
    tree = cKDTree(cand)
    taken = np.zeros(len(cand), bool)

    def try_add(i: int) -> bool:
        if taken[i]:
            return False
        near = tree.query_ball_point(cand[i], min_dist)
        if any(taken[j] for j in near):
            return False
        taken[i] = True
        chosen.append(i)
        return True

    if n_cl > 0:
        n_centres = max(1, n_cl // 12)
        centres = rng.choice(len(cand), n_centres, replace=False)
        s0 = np.sqrt(mesh.area / 2 / n)  # mesh.area counts outer + inner wall
        sigma = 0.5 * s0
        w_all = np.zeros(len(cand))
        for c in centres:
            w_all += np.exp(-((cand - cand[c]) ** 2).sum(1) / (2 * sigma**2))
        p = w_all / w_all.sum()
        order = rng.choice(len(cand), len(cand), replace=False, p=p)
        for i in order:
            if len(chosen) >= n_cl:
                break
            try_add(int(i))
    for i in rng.permutation(len(cand)):
        if len(chosen) >= n:
            break
        try_add(int(i))
    if len(chosen) < n:
        raise ValueError(f"could only place {len(chosen)} of {n} seeds")
    return cand[np.array(chosen)]


# ====================================================================== fracture


def to_manifold(mesh: trimesh.Trimesh) -> m3.Manifold:
    m = m3.Manifold(m3.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                            tri_verts=np.asarray(mesh.faces, np.uint32)))
    if m.status() != m3.Error.NoError:
        raise ValueError(f"manifold conversion failed: {m.status()}")
    return m


def manifold_to_trimesh(m: m3.Manifold) -> trimesh.Trimesh:
    mm = m.to_mesh64()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3].astype(np.float64),
                           np.asarray(mm.tri_verts), process=False)


@dataclass
class Piece:
    cells: set[int]
    manifold: m3.Manifold
    # (i, j, side) -> (outward normal, offset n.x); (i, j) = sorted cell pair of the bisector,
    # side = the cell whose outward normal this is. Both sides can occur after dust merging.
    planes: dict[tuple[int, int, int], tuple[np.ndarray, float]]


def voronoi_neighbours(seeds: np.ndarray, k: int = 24) -> list[set[int]]:
    """Superset of Voronoi neighbours: Delaunay neighbours union k-nearest. Extra bisector
    half-spaces are harmless (every bisector half-space contains the Voronoi cell)."""
    n = len(seeds)
    nb = [set() for _ in range(n)]
    if n >= 5:
        tri = Delaunay(seeds)
        for simp in tri.simplices:
            for a in simp:
                nb[int(a)].update(int(b) for b in simp if b != a)
    _, knn = cKDTree(seeds).query(seeds, k=min(k + 1, n))
    for i in range(n):
        nb[i].update(int(j) for j in np.atleast_1d(knn[i]) if j != i)
    return nb


def fracture(vase_m: m3.Manifold, seeds: np.ndarray) -> list[Piece]:
    nb = voronoi_neighbours(seeds)
    pieces: list[Piece] = []
    for i, si in enumerate(seeds):
        m = vase_m
        planes = {}
        for j in sorted(nb[i], key=lambda j: np.sum((seeds[j] - si) ** 2)):
            sj = seeds[j]
            d = si - sj
            L = np.linalg.norm(d)
            nrm = d / L
            off = float((si @ si - sj @ sj) / (2 * L))
            m2 = m.trim_by_plane(nrm.tolist(), off)
            if m2.num_tri() != m.num_tri() or abs(m2.volume() - m.volume()) > 0:
                planes[(min(i, j), max(i, j), i)] = (-nrm, -off)  # outward normal of cell i's face
            m = m2
            if m.is_empty():
                break
        if m.is_empty():
            continue
        for comp in m.decompose():
            if comp.volume() > 0:
                pieces.append(Piece({i}, comp, dict(planes)))
    return pieces


# ====================================================================== faces


@dataclass
class Face:
    plane_key: tuple[int, int]
    tris: np.ndarray       # triangle indices into the shard mesh
    normal: np.ndarray     # outward, local frame
    centroid: np.ndarray   # area centroid, local frame
    area: float
    seg0: np.ndarray       # boundary segments (s,3), local frame
    seg1: np.ndarray
    samples: np.ndarray    # (BOUNDARY_SAMPLES,3) equally spaced along the boundary, local
    csamples: np.ndarray   # (COLOUR_SAMPLES,3) denser boundary points for colour, local
    colours: np.ndarray    # (COLOUR_SAMPLES,3) RGB at csamples, NaN where not on original surface
    snormals: np.ndarray | None = None  # (COLOUR_SAMPLES,3) normal of the shard's own surface
    # (glaze/inner wall) next to each csample, NaN where the neighbour is another fracture face


def _connected_tri_groups(faces: np.ndarray, tri_ids: np.ndarray) -> list[np.ndarray]:
    """Split a set of triangles into edge-connected groups."""
    if len(tri_ids) == 0:
        return []
    sub = faces[tri_ids]
    edges = {}
    parent = list(range(len(tri_ids)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for k, (a, b, c) in enumerate(sub):
        for e in ((a, b), (b, c), (c, a)):
            key = (min(e), max(e))
            if key in edges:
                ra, rb = find(edges[key]), find(k)
                if ra != rb:
                    parent[ra] = rb
            else:
                edges[key] = k
    groups: dict[int, list[int]] = {}
    for k in range(len(tri_ids)):
        groups.setdefault(find(k), []).append(k)
    return [tri_ids[np.array(g)] for g in groups.values()]


def _boundary_segments(faces: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Boundary edges (directed vertex pairs) of a triangle group: edges used once."""
    cnt: dict[tuple[int, int], list] = {}
    for a, b, c in faces[tris]:
        for e in ((a, b), (b, c), (c, a)):
            key = (min(e), max(e))
            cnt.setdefault(key, []).append(e)
    return np.array([v[0] for v in cnt.values() if len(v) == 1], dtype=np.int64).reshape(-1, 2)


def _resample(seg0: np.ndarray, seg1: np.ndarray, k: int, return_seg: bool = False):
    """k points equally spaced (by arc length) over a set of segments (and their segment ids)."""
    L = np.linalg.norm(seg1 - seg0, axis=1)
    cum = np.concatenate([[0], np.cumsum(L)])
    s = (np.arange(k) + 0.5) / k * cum[-1]
    j = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(L) - 1)
    t = (s - cum[j]) / np.maximum(L[j], 1e-30)
    pts = seg0[j] + t[:, None] * (seg1[j] - seg0[j])
    return (pts, j) if return_seg else pts


def extract_faces(mesh: trimesh.Trimesh, planes: dict, vase: Vase | None) -> tuple[list[Face], np.ndarray]:
    """Classify triangles lying on cut planes into planar fracture faces.
    Returns faces and a bool mask of fracture triangles. Mesh in world frame here."""
    V, F = mesh.vertices, mesh.faces
    faces: list[Face] = []
    tri_area = mesh.area_faces
    tri_cent = mesh.triangles_center
    keys = list(planes.keys())
    # assign each triangle to the plane it lies on best (max vertex distance), not first-come:
    # near-coplanar bisectors otherwise split slivers inconsistently between the two sides
    best_res = np.full(len(F), np.inf)
    best_plane = np.full(len(F), -1)
    for k, key3 in enumerate(keys):
        nrm, off = planes[key3]
        res = np.abs(V @ nrm - off)[F].max(1)
        ok = (res < PLANE_EPS) & ((mesh.face_normals @ nrm) > 0.99) & (res < best_res)
        best_res[ok] = res[ok]
        best_plane[ok] = k
    is_frac = best_plane >= 0
    edge_tris: dict[tuple[int, int], list[int]] = {}
    for ti, (a, b, c) in enumerate(F):
        for e in ((a, b), (b, c), (c, a)):
            edge_tris.setdefault((min(e), max(e)), []).append(ti)
    fnorm = mesh.face_normals
    for k, key3 in enumerate(keys):
        key = (key3[0], key3[1])
        nrm, off = planes[key3]
        tri_on = np.where(best_plane == k)[0]
        if len(tri_on) == 0:
            continue
        for grp in _connected_tri_groups(F, tri_on):
            area = float(tri_area[grp].sum())
            if area < MIN_FACE_AREA:
                continue
            cen = (tri_cent[grp] * tri_area[grp, None]).sum(0) / area
            be = _boundary_segments(F, grp)
            s0, s1 = V[be[:, 0]], V[be[:, 1]]
            samples = _resample(s0, s1, BOUNDARY_SAMPLES)
            cs, seg_of = _resample(s0, s1, COLOUR_SAMPLES, return_seg=True)
            cols = vase.colour_at(cs) if vase is not None else np.full((COLOUR_SAMPLES, 3), np.nan)
            # surface normal across each boundary edge (the glazed/inner wall it borders);
            # NaN if the neighbouring triangle is itself a fracture face
            in_grp = set(grp.tolist())
            seg_n = np.full((len(be), 3), np.nan)
            for q, (a, b) in enumerate(be):
                nb_t = [t for t in edge_tris[(min(a, b), max(a, b))] if t not in in_grp]
                if nb_t and not is_frac[nb_t[0]]:
                    seg_n[q] = fnorm[nb_t[0]]
            faces.append(Face(key, grp, nrm.copy(), cen, area, s0, s1, samples, cs, cols, seg_n[seg_of]))
    return faces, is_frac


# ====================================================================== puzzle


@dataclass
class Shard:
    id: int
    mesh: trimesh.Trimesh          # local frame
    true_pose: np.ndarray          # world_from_local
    faces: list[Face]              # local frame
    face_colours: np.ndarray       # per-triangle RGB uint8 (texture or clay)
    volume: float
    cells: list[int]


@dataclass
class Puzzle:
    shards: list[Shard]
    adjacency: list[tuple[int, int, int, int]]  # (shard a, face i, shard b, face j), a < b
    anchors: list[int]
    params: dict = field(default_factory=dict)

    def shard(self, sid: int) -> Shard:
        return self.shards[sid]

    def true_partner(self) -> dict[tuple[int, int], tuple[int, int]]:
        d = {}
        for a, i, b, j in self.adjacency:
            d[(a, i)] = (b, j)
            d[(b, j)] = (a, i)
        return d


def _merge_dust(pieces: list[Piece], min_volume: float) -> list[Piece]:
    """Merge pieces smaller than min_volume into the touching piece with which they share the
    largest cut area. Repeats until no dust remains. All cut planes of both pieces are kept: a
    plane between two now-merged cells can still carry a real face against another piece of
    one of those cells (bug found by test, see WORKLOG)."""
    while True:
        vols = np.array([p.manifold.volume() for p in pieces])
        small = np.where(vols < min_volume)[0]
        if len(small) == 0 or len(pieces) < 3:
            return pieces
        k = int(small[np.argmin(vols[small])])
        p = pieces[k]
        pm = manifold_to_trimesh(p.manifold)
        best, best_area = None, 0.0
        for q_idx, q in enumerate(pieces):
            if q_idx == k:
                continue
            area = 0.0
            for (i, j, side), (nrm, off) in p.planes.items():
                other = j if side == i else i
                if other not in q.cells or (i, j, other) not in q.planes:
                    continue
                on = np.abs(pm.vertices @ nrm - off) < PLANE_EPS
                tri = on[pm.faces].all(1)
                area += float(pm.area_faces[tri].sum())
            if area > best_area:
                u = p.manifold + q.manifold
                if len(u.decompose()) == 1:  # must actually touch
                    best, best_area = q_idx, area
        if best is None:
            # isolated dust (touches nothing): drop it
            pieces.pop(k)
            continue
        q = pieces[best]
        newp = Piece(p.cells | q.cells, p.manifold + q.manifold, {**q.planes, **p.planes})
        pieces = [x for i, x in enumerate(pieces) if i not in (k, best)] + [newp]


def pick_anchors(shards: list[Shard], vase_height: float) -> list[int]:
    """Three anchors spread over height and azimuth: base, belly, rim at ~0/120/240 deg."""
    targets = [(0.02, 0.0), (0.45, 2 * np.pi / 3), (0.97, 4 * np.pi / 3)]
    cents = np.array([s.true_pose[:3, 3] for s in shards])
    vols = np.array([s.volume for s in shards])
    chosen: list[int] = []
    for hfrac, az in targets:
        h = hfrac * vase_height
        az_c = np.arctan2(cents[:, 2], cents[:, 0])
        daz = np.abs((az_c - az + np.pi) % (2 * np.pi) - np.pi)
        cost = np.abs(cents[:, 1] - h) / vase_height + 0.15 * daz
        cost[vols < np.median(vols) * 0.5] += 10  # prefer substantial pieces
        cost[chosen] = np.inf
        chosen.append(int(np.argmin(cost)))
    return chosen


def build_puzzle(vase: Vase, n_seeds: int, heterogeneity: float = 0.0, seed: int = 0,
                 dust_frac: float = 0.02) -> Puzzle:
    """dust_frac: pieces smaller than dust_frac * (vase volume / n_seeds), i.e. a fixed share of
    the mean shard volume, are merged into a neighbour. (Was 5 % of the *median*, which shrinks
    as heterogeneity rises and merged up to 27 % of pieces at h=0.5; see WORKLOG.)"""
    rng = np.random.default_rng(seed)
    seeds = sample_seeds(vase.mesh, n_seeds, heterogeneity, rng)
    vm = to_manifold(vase.mesh)
    total_vol = vm.volume()
    pieces = fracture(vm, seeds)
    n_raw = len(pieces)
    pieces = _merge_dust(pieces, dust_frac * total_vol / n_seeds)

    # world-frame meshes + faces
    world = []
    for p in pieces:
        tm = manifold_to_trimesh(p.manifold)
        faces, is_frac = extract_faces(tm, p.planes, vase)
        world.append((p, tm, faces, is_frac))

    # ground-truth adjacency by matching faces across shards (same plane, same region)
    perm = rng.permutation(len(world))  # shuffled public ids
    adjacency = []
    by_key: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for k, (p, tm, faces, _) in enumerate(world):
        for fi, f in enumerate(faces):
            by_key.setdefault(f.plane_key, []).append((k, fi))
    unmatched = 0
    for key, lst in by_key.items():
        used = set()
        for x in range(len(lst)):
            if lst[x] in used:
                continue
            ka, fa = lst[x]
            FA = world[ka][2][fa]
            best, bd = None, np.inf
            for y in range(len(lst)):
                kb, fb = lst[y]
                if kb == ka or lst[y] in used:
                    continue
                FB = world[kb][2][fb]
                dc = np.linalg.norm(FA.centroid - FB.centroid)
                da = abs(FA.area - FB.area) / max(FA.area, FB.area)
                d = dc / 2e-4 + da / 0.02  # both terms ~1 at tolerance
                if np.dot(FA.normal, FB.normal) < -0.999 and dc < 2e-4 and da < 0.02 and d < bd:
                    best, bd = lst[y], d
            if best is not None:
                used.update([lst[x], best])
                a, b = int(perm[ka]), int(perm[best[0]])
                fa_, fb_ = fa, best[1]
                if a > b:
                    a, b, fa_, fb_ = b, a, fb_, fa_
                adjacency.append((a, fa_, b, fb_))
            else:
                unmatched += 1

    # local frames: random rotation about the volume centroid. Face, triangle and vertex order
    # are shuffled too: fracture order made partner faces share an index twice as often as
    # chance (measured: P(i==j) 0.30 vs 0.15 expected), a leak an agent could exploit.
    shards: list[Shard | None] = [None] * len(world)
    face_map: dict[int, np.ndarray] = {}
    for k, (p, tm, faces, is_frac) in enumerate(world):
        c = tm.center_mass if tm.is_volume else tm.centroid
        R = G.random_rotation(rng)
        pose = G.make_pose(R, c)  # world_from_local
        Tinv = G.inv_pose(pose)
        # per-triangle colour for rendering (before reordering)
        fc = np.tile(np.array(CLAY_RGB, np.uint8), (len(tm.faces), 1))
        surf = np.where(~is_frac)[0]
        if len(surf):
            col = vase.colour_at(tm.triangles_center[surf])
            ok = np.isfinite(col).all(1)
            fc[surf[ok]] = col[ok].astype(np.uint8)
        pv = rng.permutation(len(tm.vertices))          # new vertex i = old vertex pv[i]
        inv_pv = np.empty_like(pv)
        inv_pv[pv] = np.arange(len(pv))
        pt = rng.permutation(len(tm.faces))             # new triangle i = old triangle pt[i]
        inv_pt = np.empty_like(pt)
        inv_pt[pt] = np.arange(len(pt))
        local = trimesh.Trimesh(G.apply(Tinv, tm.vertices)[pv], inv_pv[tm.faces][pt], process=False)
        fc = fc[pt]
        lf = []
        for f in faces:
            lf.append(Face(f.plane_key, np.sort(inv_pt[f.tris]), G.apply_dir(Tinv, f.normal),
                           G.apply(Tinv, f.centroid), f.area, G.apply(Tinv, f.seg0), G.apply(Tinv, f.seg1),
                           G.apply(Tinv, f.samples), G.apply(Tinv, f.csamples), f.colours,
                           G.apply_dir(Tinv, f.snormals)))
        pf = rng.permutation(len(lf))                   # new face i = old face pf[i]
        inv_pf = np.empty_like(pf)
        inv_pf[pf] = np.arange(len(pf))
        lf = [lf[q] for q in pf]
        sid = int(perm[k])
        face_map[sid] = inv_pf
        shards[sid] = Shard(sid, local, pose, lf, fc, float(p.manifold.volume()), sorted(p.cells))
    adjacency = [(a, int(face_map[a][i]), b, int(face_map[b][j])) for a, i, b, j in adjacency]

    shards_l: list[Shard] = shards  # type: ignore[assignment]
    anchors = pick_anchors(shards_l, float(vase.mesh.bounds[1, 1]))
    adjacency.sort()
    params = dict(n_seeds=n_seeds, heterogeneity=heterogeneity, seed=seed, dust_frac=dust_frac,
                  n_raw_pieces=n_raw, n_shards=len(shards_l), unmatched_faces=unmatched,
                  vase_volume=total_vol, shard_volume_sum=float(sum(s.volume for s in shards_l)))
    return Puzzle(shards_l, adjacency, anchors, params)


# ====================================================================== save / load


def save_puzzle(pz: Puzzle, out_dir: str | Path) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    arrays = {}
    meta = {"params": pz.params, "anchors": pz.anchors, "adjacency": pz.adjacency, "shards": []}
    for s in pz.shards:
        p = f"s{s.id}_"
        arrays[p + "V"] = s.mesh.vertices
        arrays[p + "F"] = s.mesh.faces
        arrays[p + "pose"] = s.true_pose
        arrays[p + "fc"] = s.face_colours
        fmeta = []
        for fi, f in enumerate(s.faces):
            q = f"{p}f{fi}_"
            arrays[q + "tris"] = f.tris
            arrays[q + "seg0"] = f.seg0
            arrays[q + "seg1"] = f.seg1
            arrays[q + "samples"] = f.samples
            arrays[q + "csamples"] = f.csamples
            arrays[q + "colours"] = f.colours
            arrays[q + "snormals"] = f.snormals
            fmeta.append(dict(plane_key=list(f.plane_key), normal=f.normal.tolist(),
                              centroid=f.centroid.tolist(), area=f.area))
        meta["shards"].append(dict(id=s.id, volume=s.volume, cells=s.cells, faces=fmeta))
    np.savez_compressed(out / "puzzle.npz", **arrays)
    (out / "puzzle.json").write_text(json.dumps(meta, indent=1))


def load_puzzle(out_dir: str | Path) -> Puzzle:
    out = Path(out_dir)
    meta = json.loads((out / "puzzle.json").read_text())
    A = np.load(out / "puzzle.npz")
    shards = []
    for sm in meta["shards"]:
        p = f"s{sm['id']}_"
        faces = []
        for fi, fm in enumerate(sm["faces"]):
            q = f"{p}f{fi}_"
            faces.append(Face(tuple(fm["plane_key"]), A[q + "tris"], np.array(fm["normal"]),
                              np.array(fm["centroid"]), fm["area"], A[q + "seg0"], A[q + "seg1"],
                              A[q + "samples"], A[q + "csamples"], A[q + "colours"], A[q + "snormals"]))
        mesh = trimesh.Trimesh(A[p + "V"], A[p + "F"], process=False)
        shards.append(Shard(sm["id"], mesh, A[p + "pose"], faces, A[p + "fc"], sm["volume"], sm["cells"]))
    adjacency = [tuple(x) for x in meta["adjacency"]]
    return Puzzle(shards, adjacency, meta["anchors"], meta["params"])
