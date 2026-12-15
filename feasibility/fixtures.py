"""Generate the private fracture tables for the V3.1 feasibility study.

Rebuild with the locked dependencies and OPENBLAS_NUM_THREADS=1, for example
    python -m feasibility.fixtures /tmp/v31-rebuilt --workers 3

The portable replay inputs are the stored tables. This floating-point diagnostic
uses approximate clipping and checks reciprocal dimensions, without certifying
equality of opposite regions. No renderer, policy or social network is involved.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from itertools import combinations, product
import json
import math
from pathlib import Path

import manifold3d as manifold
import networkx as nx
import numpy as np
from scipy.spatial import HalfspaceIntersection
import trimesh
from trimesh.ray.ray_util import contains_points

ASSET = Path(__file__).resolve().parents[1] / "polyhaven-antique-ceramic-vase-01.glb"
ASSET_SHA256 = "e3eca65d003e4113948b330cad8f8281cb87a427ac538763a6effe60daaa8c59"
N = 45
# Exclusive upper bounds freeze the historical development stream and cap
# validation. Exhaustion is a hard error. Always stop at accepted case 48.
STREAMS = {"dev": (31000, 31080), "validation": (41000, 41256)}
COUNT = 48


@cache
def _vase():
    if sha256(ASSET.read_bytes()).hexdigest() != ASSET_SHA256:
        raise ValueError("Vase asset differs from the preregistered GLB")
    raw = trimesh.load(ASSET, process=False).to_geometry()
    vertices = raw.vertices[:, [0, 2, 1]] * [1, -1, 1]
    xy, z = vertices[:, :2], vertices[:, 2]
    xy -= (xy.max(0) + xy.min(0)) / 2
    z -= z.min()
    grid, ids = np.unique(
        np.rint(vertices * 300000 / z.max()).astype(np.int64),
        axis=0,
        return_inverse=True,
    )
    mesh = trimesh.Trimesh(vertices=grid * 0.001, faces=ids[raw.faces], process=False)
    solid = manifold.Manifold(manifold.Mesh64(mesh.vertices, mesh.faces.astype("uint64")))
    if not (
        mesh.is_watertight and mesh.is_volume and mesh.unique_faces().all()
        and mesh.area_faces.min() > 0 and solid.status() == manifold.Error.NoError
    ):
        raise ValueError("Invalid vase mesh")
    return mesh, solid, grid.min(0), grid.max(0)


def _sites(seed, mesh, lo, hi):
    rng = np.random.default_rng(seed)
    sites = []
    for _ in range(100):
        points = rng.integers(lo, hi + 1, (600, 3)) * 0.001
        # Explicit trimesh 5.2.3 default direction suppresses random retries
        # for ambiguous rays. Disagreement excludes the proposed site.
        inside = contains_points(
            mesh.ray, points, check_direction=[0.4395064455, 0.617598629942, 0.652231566745]
        )
        for point in points[inside]:
            if all(np.linalg.norm(point - p) >= 45 / math.sqrt(N) for p in sites):
                sites.append(point)
                if len(sites) == N:
                    return np.array(sites)
    raise RuntimeError(f"Site budget exhausted at seed {seed}")


def _interfaces(shard, k, normals, offsets):
    """Aggregate coplanar patches. Only boundary edges count toward perimeter."""
    distances = np.abs(shard.vertices @ normals.T + offsets)
    for j in np.flatnonzero((distances < 1e-6).sum(axis=0) >= 3):
        if j == k:
            continue
        on_plane = (distances[:, j][shard.faces] < 1e-6).all(axis=1)
        if not on_plane.any():
            continue
        edges = shard.edges_sorted.reshape(-1, 3, 2)[on_plane].reshape(-1, 2)
        edges, counts = np.unique(edges, axis=0, return_counts=True)
        boundary = shard.vertices[edges[counts == 1]]
        perimeter = np.linalg.norm(np.diff(boundary, axis=1), axis=2).sum()
        area = shard.area_faces[on_plane].sum()
        if area > 1e-8:
            yield (k, int(j)), [float(area), float(perimeter)]


def _anchors(centroids):
    bands = np.split(centroids[:, 2].argsort(), [N // 3, 2 * N // 3])

    def spread(triple):
        distances = [sum((centroids[a] - centroids[b]) ** 2) for a, b in combinations(triple, 2)]
        return min(distances), sum(distances)

    return list(map(int, max(product(*bands), key=spread)))


def generate(seed):
    """Return a table and site-set digest, or the geometric reason for rejection."""
    mesh, solid, lo, hi = _vase()
    sites = _sites(seed, mesh, lo, hi)
    if (mesh.nearest.on_surface(sites)[1] < 0.002).any():
        return "near surface"

    # Clip the infinite Voronoi cells to a cube enclosing the vase.
    box = np.column_stack([np.vstack([np.eye(3), -np.eye(3)]), np.full(6, -350)])
    contacts, centroids, volume = {}, [], 0
    for k, point in enumerate(sites):
        normals = sites - point
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
        offsets = -((sites + point) * normals / 2).sum(axis=1)
        equations = np.r_[np.delete(np.c_[normals, offsets], k, axis=0), box]
        corners = HalfspaceIntersection(equations, point).intersections
        chip = solid ^ manifold.Manifold.hull_points(corners)
        if chip.status() != manifold.Error.NoError or not chip.volume() > 0:
            raise ValueError(f"Invalid clip at seed {seed}, piece {k}")
        if len(chip.decompose()) != 1:
            return "disconnected"
        volume += chip.volume()
        buf = chip.to_mesh64()
        shard = trimesh.Trimesh(
            vertices=buf.vert_properties[:, :3], faces=buf.tri_verts, process=False
        )
        centroids.append(shard.center_mass)
        contacts.update(_interfaces(shard, k, normals, offsets))

    if abs(volume / mesh.volume - 1) > 1e-6:
        return "volume"
    if len(contacts) > 8 * N:
        return "cap"
    for edge, dims in contacts.items():
        if not all(math.isfinite(x) and x > 0 for x in dims):
            raise ValueError(f"Invalid measurements at seed {seed}")
        if edge[::-1] not in contacts or not np.allclose(
            dims, contacts[edge[::-1]], rtol=1e-5, atol=1e-5
        ):
            return "side mismatch"
    graph = nx.Graph()
    graph.add_nodes_from(range(N))
    graph.add_edges_from(contacts)
    if not nx.is_connected(graph):
        raise ValueError(f"Contact graph disconnected at seed {seed}")

    table = {
        "seed": seed,
        "n": N,
        "anchors": _anchors(np.array(centroids)),
        "faces": [[a, b, *dims] for (a, b), dims in contacts.items()],
    }
    grid = np.unique(np.rint(sites * 1000).astype("<i8"), axis=0)
    return table, sha256(grid.tobytes()).hexdigest()


def _partition(start, stop, pool, workers, seen):
    rows, accepted, rejected = [], {}, {}
    for base in range(start, stop, workers):
        # Read in seed order even if the workers finish out of order.
        seeds = range(base, min(stop, base + workers))
        for seed, result in zip(seeds, pool.map(generate, seeds), strict=True):
            if isinstance(result, str):
                rejected[str(seed)] = result
                continue
            row, digest = result
            if digest in seen:
                raise ValueError(f"Duplicate fracture at seed {seed}")
            seen.add(digest)
            accepted[str(seed)] = digest
            rows.append(json.dumps(row, allow_nan=False) + "\n")
            if len(rows) == COUNT:
                data = "".join(rows).encode()
                return data, {
                    "sha256": sha256(data).hexdigest(),
                    "accepted_sites_sha256": accepted,
                    "rejected": rejected,
                }
    raise RuntimeError(f"Insufficient accepted fractures from [{start}, {stop})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Fresh output directory")
    parser.add_argument("--workers", type=int, default=1, choices=(1, 2, 3))
    parser.add_argument("--challenge", action="store_true", help="Generate the separate follow-up stream")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {"asset_sha256": ASSET_SHA256}
    seen = set()
    streams = STREAMS
    register = "manifest"
    if args.challenge:
        original = Path(__file__).resolve().parents[1] / "results/v3.1/fixtures/manifest.json"
        prior = json.loads(original.read_text())
        seen = {k for phase in STREAMS for k in prior[phase]["accepted_sites_sha256"].values()}
        streams = {"challenge": (51000, 51256)}
        register = "challenge"
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for partition, (start, stop) in streams.items():
            data, manifest[partition] = _partition(start, stop, pool, args.workers, seen)
            (args.output / f"{partition}.jsonl").write_bytes(data)
            print(partition, manifest[partition]["sha256"], flush=True)
    (args.output / f"{register}.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
