"""Exact half-space topology for the hidden V3 fracture puzzle.

Vertices are primitive homogeneous integer tuples (x,y,z,w), w positive,
in micrometres. Intersections, sidedness, closure and signed volume are
rational. Rounded metric values are used only after topology is fixed.
"""

import math
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import cache
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

import numpy as np
import trimesh

from .puzzle import ASSET_SHA256, Rejected

NORMALIZED_SHA256 = "27075373b15515be08cd9c6f4b4e74280a4c92e1d5a34885bcd52ff6d470c2d9"
ASSET = Path(__file__).resolve().with_name("polyhaven-antique-ceramic-vase-01.glb")
if not ASSET.is_file():  # source checkout
    ASSET = Path(__file__).resolve().parents[2] / ASSET.name


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _plane(a, b):
    return (2 * (b[0] - a[0]), 2 * (b[1] - a[1]), 2 * (b[2] - a[2]), _dot(a, a) - _dot(b, b))


def _sign(p, plane):
    return _dot(p, plane) + p[3] * plane[3]


def _intersection(u, v, a, b):
    # a,b are signed plane numerators at u,v. Normalize immediately to
    # identify the same point reached through either of two adjacent faces.
    x, y, z, w = (a * v[i] - b * u[i] for i in range(4))
    d = math.gcd(x, y, z, w)
    if w < 0:
        d = -d
    return x // d, y // d, z // d, w // d


def _edges(poly):
    return zip(poly, poly[1:] + poly[:1])


def _clip_polygon(poly, distances, cut):
    """Clip a convex outer surface polygon. Record the new cap's outward edge."""
    out = []
    enter = leave = None
    for u, v in _edges(poly):
        a, b = distances[u], distances[v]
        if a < 0:
            out.append(u)
        if (a < 0) != (b < 0):
            p = _intersection(u, v, a, b)
            out.append(p)
            if a > 0:
                enter = p
            else:
                leave = p
    if enter is not None:
        cut.append((enter, leave))
    return out


def _clip_region(region, distances, cut):
    """Clip a planar polygon set, preserving holes and disconnected patches.

    On the new cutting line the old solid alternates outside/inside at each
    transverse crossing. Sort the exact intersections along a varying axis
    and connect consecutive pairs, reversing each edge on the new cap.
    """
    out = []
    ends = []
    for u, v in region:
        a, b = distances[u], distances[v]
        if a < 0 and b < 0:
            out.append((u, v))
        elif (a < 0) != (b < 0):
            p = _intersection(u, v, a, b)
            ends.append((p, a < 0))
            out.append((u, p) if a < 0 else (p, v))
    if ends:
        if len(ends) % 2:
            raise ArithmeticError("odd number of transverse crossings")
        u, v = ends[0][0], ends[1][0]
        axis = next(i for i in range(3) if u[i] * v[3] != u[3] * v[i])
        ends.sort(key=lambda r: Fraction(r[0][axis], r[0][3]))
        for (a, leaving), (b, leaving_b) in zip(ends[::2], ends[1::2], strict=True):
            if leaving == leaving_b:
                raise ArithmeticError("inconsistent oriented crossings")
            if not leaving:
                a, b = b, a
            out.append((a, b))
            cut.append((b, a))
    return out


def _cycles(edges):
    """Require a union of directed rings with simple vertex links."""
    links = dict(edges)
    if len(links) != len(edges) or set(links) != set(links.values()):
        raise ArithmeticError("broken planar boundary")
    while links:
        start = next(iter(links))
        p = start
        cycle = []
        while True:
            cycle.append(p)
            p = links.pop(p)
            if p == start:
                break
        if len(cycle) < 3:
            raise ArithmeticError("degenerate loop")
        yield cycle


def _contains_xy(loop, point, axis):
    """Parity test for nested planar rings in projection."""
    i, j = (axis + 1) % 3, (axis + 2) % 3
    x, y = point[i], point[j]
    inside = False
    for u, v in _edges(loop):
        a = u[j] * point[3] - y * u[3]
        b = v[j] * point[3] - y * v[3]
        if (a > 0) != (b > 0):
            c = u[i] * point[3] - x * u[3]
            d = v[i] * point[3] - x * v[3]
            if (c * b - d * a > 0) == (b > 0):
                inside = not inside
    return inside


def _rings(edges, plane):
    """Group each hole with the smallest containing outer boundary."""
    loops = list(_cycles(edges))
    if len(loops) == 1:
        return [loops]
    k = max(range(3), key=lambda i: abs(plane[i]))
    i, j = (k + 1) % 3, (k + 2) % 3

    def area(loop):
        return plane[k] * sum(Fraction(a[i] * b[j] - a[j] * b[i], a[3] * b[3]) for a, b in _edges(loop))

    order = sorted(((area(loop), loop) for loop in loops), key=lambda t: t[0])
    parts = [[loop] for value, loop in order if value > 0]
    for value, loop in order:
        if value > 0:
            continue
        outer = next((part for part in parts if _contains_xy(part[0], loop[0], k)), None)
        if value == 0 or outer is None:
            raise ArithmeticError("invalid hole in cap")
        outer.append(loop)
    return parts


def _cell(grid, faces, vertices, planes):
    """Clip one closed solid. Uncut input faces stay in an int64 array.

    On the 300 mm source grid all input plane dot products fit in 64 bits.
    Constructed vertices can have large denominators and use Python integers.
    """
    untouched = faces
    fragments = []
    caps = {}
    for j, plane in planes:
        raw = grid @ np.array(plane[:3], dtype=np.int64) + plane[3]
        vals = raw[untouched]
        if (vals == 0).any():
            raise Rejected("bisector through a mesh vertex")
        low = vals.min(axis=1)
        high = vals.max(axis=1)
        partial = untouched[(low < 0) & (high > 0)]
        untouched = untouched[high < 0]
        pts = {p for poly in fragments for p in poly}
        pts.update(p for region in caps.values() for p, _ in region)
        dist = {p: _sign(p, plane) for p in pts}
        if 0 in dist.values():
            raise Rejected("bisector through a clipping vertex")
        if not len(partial) and all(d < 0 for d in dist.values()):
            continue
        cut = []
        for i in np.unique(partial):
            dist[vertices[i]] = int(raw[i])
        fragments.extend([vertices[a], vertices[b], vertices[c]] for a, b, c in partial.tolist())
        fragments = [part for poly in fragments if (part := _clip_polygon(poly, dist, cut))]
        caps = {i: part for i, region in caps.items() if (part := _clip_region(region, dist, cut))}
        if cut:
            caps[j] = cut
    fragments.extend([vertices[a], vertices[b], vertices[c]] for a, b, c in untouched.tolist())
    return fragments, caps


def _measure(edges, normal):
    """Integrate all signed projected rings. Holes subtract moments but add perimeter."""
    k = max(range(3), key=lambda i: abs(normal[i]))
    i, j = (k + 1) % 3, (k + 2) % 3
    with localcontext() as ctx:
        ctx.prec = 64

        def point(v):
            return tuple(Decimal(val) / v[3] / 1000 for val in v[:3])

        points = {a: point(a) for a, _ in edges}
        origin = points[edges[0][0]]
        area2 = u = v = uu = uv = vv = length = Decimal(0)
        for a, b in edges:
            p, r = points[a], points[b]
            length += sum((x - y) ** 2 for x, y in zip(p, r)).sqrt()
            x, y = p[i] - origin[i], p[j] - origin[j]
            s, t = r[i] - origin[i], r[j] - origin[j]
            d = x * t - y * s
            area2 += d
            u += (x + s) * d
            v += (y + t) * d
            uu += (x * x + x * s + s * s) * d
            vv += (y * y + y * t + t * t) * d
            uv += (2 * x * y + x * t + s * y + 2 * s * t) * d
        if area2 * normal[k] <= 0:
            raise ArithmeticError("nonpositive interface")
        u /= 3 * area2
        v /= 3 * area2
        xx, yy, xy = uu / (6 * area2) - u * u, vv / (6 * area2) - v * v, uv / (12 * area2) - u * v
        a, b = Decimal(normal[i]) / normal[k], Decimal(normal[j]) / normal[k]
        factor = 1 + a * a + b * b
        trace = xx * (1 + a * a) + yy * (1 + b * b) + 2 * a * b * xy
        det = (xx * yy - xy * xy) * factor
        q = 4 * det / (trace * trace)
        if trace <= 0 or det <= 0 or q > 1 + Decimal("1e-55"):
            raise ArithmeticError("invalid planar covariance")
        center = list(origin)
        center[i] += u
        center[j] += v
        center[k] -= a * u + b * v
        norm = math.hypot(*normal[:3])
        return (
            float(abs(area2) * factor.sqrt() / 2),
            float(length),
            float(min(q, 1)),
            tuple(map(float, center)),
            tuple(x / norm for x in normal[:3]),
        )


def _volume(faces):
    """Signed tetrahedra from oriented surface loops. Volume is exact."""
    total = Fraction()
    terms = []
    for poly in faces:
        a = poly[0]
        for b, c in pairwise(poly[1:]):
            vol6 = Fraction(_dot(a, _cross(b, c)), a[3] * b[3] * c[3])
            total += vol6
            terms.append((float(vol6), a, b, c))
    if total <= 0:
        raise ArithmeticError("nonpositive solid volume")
    center = tuple(
        math.fsum(vol * (a[i] / a[3] + b[i] / b[3] + c[i] / c[3]) for vol, a, b, c in terms)
        / (4000 * float(total))
        for i in range(3)
    )
    return total, center


def _validate_cell(fragments, caps, planes):
    """Check outward edge pairing, manifold vertex links and component count."""
    surfaces = [[poly] for poly in fragments]
    for j, edges in caps.items():
        surfaces.extend(_rings(edges, planes[j]))
    links = defaultdict(dict)
    graph = defaultdict(set)
    for rings in surfaces:
        for poly in rings:
            for i, mid in enumerate(poly):
                prev, after = poly[i - 1], poly[(i + 1) % len(poly)]
                if prev in links[mid]:
                    raise ArithmeticError("duplicate oriented edge")
                links[mid][prev] = after
                graph[mid].add(prev)
            # Connect hole boundaries to their containing sheet for connectivity.
            graph[rings[0][0]].add(poly[0])
            graph[poly[0]].add(rings[0][0])
    if not links:
        raise ArithmeticError("empty cell")
    for link in links.values():
        p = start = next(iter(link))
        while p in link:
            p = link.pop(p)
        if link or p != start:
            raise ArithmeticError("invalid vertex link")
    seen = set()
    stack = [next(iter(graph))]
    while stack:
        p = stack.pop()
        if p not in seen:
            seen.add(p)
            stack.extend(graph[p] - seen)
    if len(seen) != len(graph):
        raise Rejected("disconnected material")
    return _volume(poly for rings in surfaces for poly in rings)


def _partition(grid, faces, sites):
    vertices = [(*p, 1) for p in grid.tolist()]
    total, _ = _volume([vertices[a], vertices[b], vertices[c]] for a, b, c in faces.tolist())
    contacts, reverse = {}, {}
    centers, volumes = [], []
    volume6 = Fraction()
    for i, site in enumerate(sites):
        planes = {j: _plane(site, q) for j, q in enumerate(sites) if i != j}
        ordered = sorted(planes.items(), key=lambda pair: _dot(pair[1], pair[1]))
        fragments, caps = _cell(grid, faces, vertices, ordered)
        vol, center = _validate_cell(fragments, caps, planes)
        volume6 += vol
        volumes.append(float(vol) / 6e9)
        centers.append(center)
        for j, edges in caps.items():
            if i < j:
                reverse[i, j] = {(b, a) for a, b in edges}
                contacts[i, j] = _measure(edges, planes[j])
            elif reverse.pop((j, i), None) != set(edges):
                raise ArithmeticError("opposite interface boundaries differ")
    if reverse or total != volume6:
        raise ArithmeticError("nonconserving intersection")
    if len(contacts) > 4 * len(sites):
        raise Rejected("interface count cap")
    return centers, volumes, contacts


def _near(point, tri, normal, d):
    """Distance to closed triangle strictly below two grid units."""
    if d * d >= 4 * _dot(normal, normal):
        return False
    within = True
    for a, b in _edges(tri):
        u, v = _sub(b, a), _sub(point, a)
        vv, uu, t = _dot(v, v), _dot(u, u), _dot(u, v)
        if vv < 4 or (0 < t < uu and (vv - 4) * uu < t * t):
            return True
        if _dot(_cross(u, v), normal) < 0:
            within = False
    return within


def _bucket(triangles):
    index = defaultdict(list)
    for tri in triangles:
        normal = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
        bounds = [(min(x) - 2, max(x) + 2) for x in zip(*tri)]
        if not any(normal):
            raise ArithmeticError("degenerate asset triangle")
        for a in range(bounds[0][0] // 8192, bounds[0][1] // 8192 + 1):
            for b in range(bounds[1][0] // 8192, bounds[1][1] // 8192 + 1):
                index[a, b].append((tri, normal, bounds))
    return dict(index)


def _inside(point, buckets):
    # Vertical ray winding with the symbolic perturbation (x+eps,y+eps²)
    # for exact edge hits. Reject boundary and near-boundary sites first.
    x, y, z = point
    winding = 0
    for tri, normal, ((x0, x1), (y0, y1), (z0, z1)) in buckets.get((x // 8192, y // 8192), ()):
        if z1 < z or not x0 <= x <= x1 or not y0 <= y <= y1:
            continue
        d = _dot(normal, _sub(point, tri[0]))
        if z0 <= z and _near(point, tri, normal, d):
            return False
        if normal[2] * d >= 0:
            continue
        for a, b in _edges(tri):
            dx, dy = b[0] - a[0], b[1] - a[1]
            orient = (dx * (y - a[1]) - dy * (x - a[0])) or -dy or dx
            if orient * normal[2] <= 0:
                break
        else:
            winding += 1 if normal[2] > 0 else -1
    if winding not in (0, 1):
        raise ArithmeticError("source solid has inconsistent winding")
    return bool(winding)


def _sites(rng, n, grid, index):
    bounds = tuple(zip(grid.min(axis=0).tolist(), grid.max(axis=0).tolist()))
    out = []
    for number in range(1, 262145):
        p = tuple(low + rng.below(high - low + 1) for low, high in bounds)
        if _inside(p, index) and all(n * _dot(_sub(p, q), _sub(p, q)) >= 45000**2 for q in out):
            out.append(p)
            if len(out) == n:
                return tuple(out), number
    raise Rejected("site budget exhausted", 262144)


def _pierces(a, b, tri):
    """Closed segment against a closed triangle, including coplanar contact."""
    n = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
    d, e = _dot(n, _sub(a, tri[0])), _dot(n, _sub(b, tri[0]))
    if d * e > 0:
        return False
    low, high = 0, 1
    for u, v in _edges(tri):
        edge = _sub(v, u)
        s = _dot(n, _cross(edge, _sub(a, u)))
        t = _dot(n, _cross(edge, _sub(b, u)))
        if d or e:
            if s * abs(e) + t * abs(d) < 0:
                return False
        elif s < 0 and t < 0:
            return False
        elif s < 0:
            low = max(low, Fraction(s, s - t))
        elif t < 0:
            high = min(high, Fraction(s, s - t))
    return low <= high


def _overlap(a, b):
    """Exclude only the shared vertex or edge, never an adjacent face pair."""
    common = set(a).intersection(b)
    if len(common) == 3:
        return True
    if len(common) == 2:
        u, v = common
        (x,) = set(a) - common
        (y,) = set(b) - common
        # The two triangles meet away from this edge iff they are
        # coplanar and their two opposite vertices lie on the same side.
        nx = _cross(_sub(v, u), _sub(x, u))
        ny = _cross(_sub(v, u), _sub(y, u))
        return not any(_cross(nx, ny)) and _dot(nx, ny) > 0
    # With a single common vertex any intersection beyond it extends
    # at least as far as an edge opposite that vertex on one triangle.
    return any(
        _pierces(u, v, other)
        for first, other in ((a, b), (b, a))
        for u, v in _edges(first)
        if u not in common and v not in common
    )


def certify_asset():
    """Recheck the frozen input for self-intersection using exact predicates.

    The release gate exercises this sweep. Runtime loads require the identical
    normalized byte digest, so no per-fracture quadratic scan is necessary.
    """
    grid, faces, _ = _asset()
    vertices = [tuple(p) for p in grid.tolist()]
    boxes = []
    for indices in faces.tolist():
        tri = tuple(vertices[k] for k in indices)
        box = tuple(b for axis in zip(*tri) for b in (min(axis), max(axis)))
        boxes.append((*box, tri))
    active = []
    for box in sorted(boxes):
        x, _, y, Y, z, Z, tri = box
        active = [other for other in active if other[1] >= x]
        for _, _, u, U, v, V, candidate in active:
            if y <= U and u <= Y and z <= V and v <= Z and _overlap(tri, candidate):
                raise ValueError("self-intersecting vase")
        active.append(box)
    return NORMALIZED_SHA256


@cache
def _asset():
    if sha256(ASSET.read_bytes()).hexdigest() != ASSET_SHA256:
        raise ValueError("unexpected vase bytes")
    raw = trimesh.load(ASSET, process=False).to_geometry()
    vertices = raw.vertices[:, [0, 2, 1]] * [1, -1, 1]
    xy, z = vertices[:, :2], vertices[:, 2]
    xy -= (xy.max(0) + xy.min(0)) / 2
    z -= z.min()
    if not np.isfinite(vertices).all() or z.max() <= 0:
        raise ValueError("invalid vase coordinates")
    grid, ids = np.unique(
        np.rint(vertices * 300000 / z.max()).astype(np.int64), axis=0, return_inverse=True
    )
    oriented = []
    for f in ids[raw.faces].tolist():
        k = f.index(min(f))
        oriented.append(tuple(f[k:] + f[:k]))
    faces = np.asarray(sorted(oriented), dtype=np.int64)
    if len(set(oriented)) != len(faces) or np.max(np.abs(grid)) > 300000:
        raise ValueError("invalid mesh or grid overflow")
    canonical = grid.astype("<i8").tobytes() + faces.astype("<i8").tobytes()
    if sha256(canonical).hexdigest() != NORMALIZED_SHA256:
        raise ValueError("unexpected normalized vase")
    vertices = [tuple(p) for p in grid.tolist()]
    triangles = [tuple(vertices[i] for i in tri) for tri in faces.tolist()]
    _validate_cell([[(*v, 1) for v in tri] for tri in triangles], {}, {})
    grid.setflags(write=False)
    faces.setflags(write=False)
    return grid, faces, _bucket(triangles)


def fracture(rng, n):
    grid, faces, buckets = _asset()
    sites, proposals = _sites(rng, n, grid, buckets)
    try:
        metrics = _partition(grid, faces, sites)
    except Rejected as exc:
        exc.proposals = proposals
        raise
    return sites, proposals, *metrics
