"""Geometric falsification cases and generation on the actual upright vase."""

import json
import math
from collections import Counter
from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest
import trimesh

from swarm.v3 import geometry as g
from swarm.v3.puzzle import Puzzle, Rejected, _central, generate


def test_asset_manifold_and_self_intersection_certificate():
    grid, faces, _ = g._asset()
    assert (len(grid), len(faces)) == (4706, 9408)
    assert (min(grid[:, 2]), max(grid[:, 2])) == (0, 300000)
    assert g.certify_asset() == g.NORMALIZED_SHA256


def test_intersections_including_adjacent_faces():
    a, b, c = triangle = ((0, 0, 0), (10, 0, 0), (0, 10, 0))
    assert g._overlap(triangle, (a, c, b))
    assert g._overlap(triangle, (a, b, (15, 1, 0)))
    assert not g._overlap(triangle, (a, b, (15, -1, 0)))
    assert not g._overlap(triangle, (a, b, (12, 1, 1)))
    assert g._overlap(triangle, (a, (4, 4, 1), (4, 4, -1)))
    assert not g._overlap(triangle, (a, (-4, 4, 1), (-4, 4, -1)))
    assert g._overlap(triangle, ((-2, 2, 0), (12, 2, 0), (15, 5, 0)))
    assert not g._overlap(triangle, ((7, 7, 0), (12, 2, 0), (15, 5, 0)))
    assert g._overlap(triangle, ((1, 1, 1), (1, 1, -1), (4, 2, 1)))
    assert g._overlap(triangle, ((1, 1, 0), (1, 1, -1), (4, 2, -1)))


def cube():
    box = trimesh.creation.box((10000,) * 3)
    return box.vertices.astype(np.int64) + 5000, np.asarray(box.faces)


def test_integer_winding_and_boundary_buffer():
    grid, faces = cube()
    buckets = g._bucket([tuple(map(tuple, grid[f].tolist())) for f in faces])
    assert g._inside((5000, 5000, 5000), buckets)  # ray crosses triangle diagonal
    assert g._inside((2, 2, 2), buckets)
    for p in [(0, 2, 2), (1, 5000, 5000), (5000, 5000, 9999), (5000, 5000, 10001), (-100, 5000, 5000)]:
        assert not g._inside(p, buckets)


def test_cube_two_equal_halves_and_oblique_interface():
    grid, faces = cube()
    p, q = (2500, 5000, 5000), (7500, 5000, 5000)
    centers, volumes, contacts = g._partition(grid, faces, [p, q])
    assert np.allclose(centers, [[2.5, 5, 5], [7.5, 5, 5]])
    assert volumes == [500, 500]
    assert contacts == {(0, 1): (100, 40, 1, (5, 5, 5), (1, 0, 0))}
    # An oblique cut wholly inside the x extent. In its own plane the
    # intersection is a rectangle, not the square seen in yz projection.
    _, volumes, contacts = g._partition(grid, faces, [(3000, 4000, 5000), (7000, 6000, 5000)])
    assert volumes == [500, 500]
    a, p, q, c, n = contacts[0, 1]
    assert (a, p, q) == pytest.approx((50 * math.sqrt(5), 20 + 10 * math.sqrt(5), 4 * 125 * 100 / 225**2))
    assert c == pytest.approx((5, 5, 5))
    assert n == pytest.approx((2 / math.sqrt(5), 1 / math.sqrt(5), 0))
    with pytest.raises(Rejected, match="bisector through a mesh vertex"):
        g._partition(grid, faces, [(3000, 3000, 5000), (7000, 7000, 5000)])


def test_two_wall_patches_one_interface_then_reject_disconnected_shard():
    # Closed U prism. A single plane y=4 cuts two 2x10 mm rectangles.
    outline = [(0, 0), (8, 0), (8, 8), (6, 8), (6, 2), (2, 2), (2, 8), (0, 8)]
    grid = 1000 * np.array([(x, y, z) for z in (0, 10) for x, y in outline], dtype=np.int64)
    top = [(0, 1, 4), (0, 4, 5), (1, 2, 3), (1, 3, 4), (5, 6, 7), (5, 7, 0)]
    faces = [list(reversed(tri)) for tri in top] + [[i + 8 for i in tri] for tri in top]
    for i in range(8):
        j = (i + 1) % 8
        faces.extend([[i, j, j + 8], [i, j + 8, i + 8]])
    faces = np.array(faces, dtype=np.int64)
    p, q = (1000, 3000, 5000), (1000, 5000, 5000)
    plane = g._plane(p, q)
    fragments, caps = g._cell(grid, faces, [(*v, 1) for v in grid.tolist()], [(1, plane)])
    assert list(caps) == [1] and len(g._rings(caps[1], plane)) == 2
    area, perimeter, _, center, _ = g._measure(caps[1], plane)
    assert (area, perimeter, center) == (40, 48, (4, 4, 5))
    g._validate_cell(fragments, caps, {1: plane})
    with pytest.raises(Rejected, match="disconnected material"):
        g._partition(grid, faces, [p, q])


def test_hole_removes_area_adds_perimeter_and_preserves_symmetry():
    def square(r):
        return [(x * r, y * r, 0, 1) for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]

    edges = [*g._edges(square(5000)), *g._edges(square(1000)[::-1])]
    normal = (0, 0, 1)
    assert [len(p) for p in g._rings(edges, normal)] == [2]
    assert g._measure(edges, normal) == (96, 48, 1, (0, 0, 0), normal)


@pytest.fixture(scope="module", params=[(9, 0, 2, 42), (10, 0, 1, 48), (45, 7, 14, 264)])
def puzzle(request):
    n, seed, actors, sides = request.param
    p = generate(seed, n)
    assert (p.n, p.players, len(p.shard)) == (n, actors, sides)
    return p


def test_frozen_vase_deal(puzzle):
    p = puzzle
    assert sum(p.volumes) == pytest.approx(1296479.8744345945, rel=1e-14)
    assert all(0 < z < 0.3 for x, y, z in p.centers)
    assert min(math.dist(a, b) for a, b in combinations(p.sites, 2)) >= 45000 / math.sqrt(p.n)
    assert len(p.shard) <= 8 * p.n
    assert len(set(p.anchors)) == 3
    assert (
        Counter(p.owner)
        == Counter(p.files)
        == Counter({-1: 3, **{a: (p.n - 3) // p.players for a in range(p.players)}})
    )
    for i, (a, b) in enumerate(zip(p.owner, p.files)):
        if i in p.anchors:
            assert a == b == -1
        elif p.players != 1:
            assert a != b
    order = sorted(range(p.n), key=lambda i: p.centers[i][2])
    assert [sum(i in p.anchors for i in order[a * p.n // 3 : (a + 1) * p.n // 3]) for a in range(3)] == [
        1
    ] * 3


def test_measurements_are_persistent_private_and_noisy(puzzle):
    p = puzzle
    for i, j in enumerate(p.mate):
        assert p.mate[j] == i and p.shard[i] != p.shard[j]
        assert p.face_centers[i] == p.face_centers[j]
        for value, raw in zip(p.fine[i], p.dimensions[i]):
            assert max(1, 0.92 * raw - 0.5) <= value <= max(1, 1.08 * raw + 0.5)
        score = p.inspect(0, i, j)
        assert 800 <= score <= 1000 and p.inspect(0, j, i) == score
    assert any(p.fine[i] != p.fine[j] for i, j in enumerate(p.mate))
    assert any(p.inspect(0, 0, y) < 800 for y in range(1, len(p.mate)))
    if p.players > 1:
        assert any(p.inspect(0, i, j) != p.inspect(1, i, j) for i, j in enumerate(p.mate))
    assert replace(p, mate=()).inspect(0, 0, 1) == p.inspect(0, 0, 1)
    assert _central((10, 7, 1), (10, 7, 1)) == 900
    assert _central((10, 7, 1), (10, 14, 1)) < 700
    assert _central((10, 7, 1), (10, 7, 0.75)) == 500
    for args in [(0, 1, 1), (-1, 1, 2), (p.players, 0, 1), (0, 0, len(p.mate)), (False, 1, 2)]:
        with pytest.raises(ValueError):
            p.inspect(*args)


def test_replay_fixture_rejects_changed_data(puzzle):
    p = puzzle
    raw = json.loads(json.dumps(p.to_dict(), allow_nan=False))
    assert Puzzle.from_dict(raw) == p
    raw["fine"][0][0] += 1
    with pytest.raises(ValueError):
        Puzzle.from_dict(raw)
    with pytest.raises(ValueError, match="changed measurements"):
        Puzzle.from_dict(replace(p, fine=((1, 1),) * len(p.mate)).to_dict())
    with pytest.raises(ValueError, match="invalid interface"):
        Puzzle.from_dict(replace(p, mate=tuple(range(len(p.mate)))).to_dict())


def test_rejected_is_a_single_candidate_and_does_not_shift_later_draws():
    with pytest.raises(Rejected, match="disconnected material") as failure:
        generate(0, 45)
    assert 45 <= failure.value.proposals <= 262144
    p = generate(0, 9)
    assert p.identity == "9b41aca206475de483a1f3533f00aca2511819642a598e348894a8b1c53a4664"
    assert p == generate(0, 9)
    with pytest.raises(ValueError) as error:
        generate(0, 44)
    assert not isinstance(error.value, Rejected)


def test_witness_certifies_reachability_without_links(puzzle):
    from swarm.v3.geom_witness import witness

    p = puzzle
    certificate = witness(p)
    assert sum(certificate["histogram"]) == p.n
    assert certificate["histogram"][0] == 3
    assert certificate["rounds"] == len(certificate["schedule"])
    assert len(certificate["inspection_digest"]) == 64
    placed = set(p.anchors)
    for moves in certificate["schedule"]:
        assert len({m["actor"] for m in moves}) == len(moves)
        arriving = set()
        for move in moves:
            x, y = move["source"], move["target"]
            piece = p.shard[x]
            assert p.mate[x] == y and p.owner[piece] == move["actor"]
            assert p.shard[y] in placed and piece not in placed
            arriving.add(piece)
        assert len(arriving) == len(moves)
        placed.update(arriving)
    assert placed == set(range(p.n))


def test_replay_checks_site_orientation_and_custody_with_resealed_bytes(puzzle):
    p = puzzle
    normals = tuple(tuple(-x for x in row) for row in p.normals)
    with pytest.raises(ValueError, match="face disagrees with bisector"):
        Puzzle.from_dict(replace(p, normals=normals).to_dict())
    if p.players > 1:
        # This swap preserves the balance and derangement checks.
        with pytest.raises(ValueError, match="changed hand or record custody"):
            Puzzle.from_dict(replace(p, owner=p.files, files=p.owner).to_dict())


def test_independent_historical_geometry_crosscheck():
    """Compare independent implementations on the same old development sites."""
    from pathlib import Path

    from feasibility import fixtures
    from swarm.v3.puzzle import _deal

    root = Path(__file__).resolve().parents[1] / "results/v3.1/fixtures"
    row = json.loads((root / "dev.jsonl").read_text().splitlines()[0])
    legacy = json.loads((root / "manifest.json").read_text())["dev"]
    mesh, _, low, high = fixtures._vase()
    sample = fixtures._sites(row["seed"], mesh, low, high)
    sites = tuple(tuple(p) for p in np.rint(sample * 1000).astype(np.int64).tolist())
    grid, faces, _ = g._asset()
    centers, volumes, contacts = g._partition(grid, faces, sites)
    rebuilt = _deal(123, sites, len(sites), centers, volumes, contacts)
    assert rebuilt.grid_digest == legacy["accepted_sites_sha256"][str(row["seed"])]
    assert 2 * len(contacts) == len(row["faces"])
    for x, y, area, perimeter in row["faces"]:
        assert contacts[min(x, y), max(x, y)][:2] == pytest.approx((area, perimeter), rel=1e-9)
