"""Private V3 puzzle and graph-independent, deterministic deal.

A Puzzle is privileged evaluator input. Only project explicitly permitted facts
into player observations. Reproducibility uses separate streams for proposal,
deal, anchor, label and measurement draws, independent of the social graph.
"""

import hmac
import math
import struct
from collections import Counter
from dataclasses import asdict, dataclass, fields
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product

import networkx as nx

from .keys import digest as _digest

ASSET_SHA256 = "e3eca65d003e4113948b330cad8f8281cb87a427ac538763a6effe60daaa8c59"
PLAYERS = {45: 14, 10: 1, 9: 2}
REVISION = "v31-grid-1"


class Rejected(ValueError):
    """Geometric rejection only. Do not retry exceptions of other types."""

    def __init__(self, reason, proposals=0):
        super().__init__(reason)
        self.proposals = proposals


def _key(seed, n):
    return hmac.digest(str(seed).encode(), f"{ASSET_SHA256}/{REVISION}/{n}".encode(), "sha256")


class _Stream:
    """Independent HMAC stream with exact rejection sampling for bounded draws."""

    def __init__(self, key, domain):
        self.key = hmac.digest(key, domain.encode("ascii"), "sha256")
        self.counter = 0

    def below(self, n):
        if not 1 <= n <= 2**64:
            raise ValueError("invalid draw bound")
        while True:
            data = hmac.digest(self.key, self.counter.to_bytes(8, "big"), "sha256")
            self.counter += 1
            x = int.from_bytes(data[:8], "big")
            if x < 2**64 - (2**64 % n):
                return x % n

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.below(i + 1)
            out[i], out[j] = out[j], out[i]
        return out


@lru_cache(maxsize=65536)
def _central(left, right):
    # Treat each persisted decimal observation parameter as a rational for
    # exact rounding of the instrument. No comparison against the mate map.
    a, p, q = (Fraction(str(x)) for x in left)
    b, r, u = (Fraction(str(x)) for x in right)
    dist = (20 * (a - b) / (3 * (a + b))) ** 2
    dist += (10 * (p - r) / (p + r)) ** 2 + (4 * (q - u)) ** 2
    return round(100 + 800 / (1 + dist))


@dataclass(frozen=True)
class Puzzle:
    seed: int
    n: int
    players: int
    anchors: tuple[int, ...]
    owner: tuple[int, ...]
    files: tuple[int, ...]
    shard: tuple[int, ...]
    mate: tuple[int, ...]
    fine: tuple[tuple[int, int], ...]
    centers: tuple[tuple[float, ...], ...]  # metres
    face_centers: tuple[tuple[float, ...], ...]  # metres
    normals: tuple[tuple[float, ...], ...]
    dimensions: tuple[tuple[float, ...], ...]  # mm², mm, Q
    volumes: tuple[float, ...]  # mm³
    sites: tuple[tuple[int, ...], ...]  # proposal order, integer micrometres
    proposals: int
    identity: str
    geometry_digest: str

    @property
    def grid_digest(self):
        """Legacy site identity for excluding the feasibility-study partitions."""
        return sha256(b"".join(struct.pack("<qqq", *p) for p in sorted(self.sites))).hexdigest()

    def inspect(self, actor: int, x: int, y: int) -> int:
        if any(type(i) is not int for i in (actor, x, y)):
            raise ValueError("expected integer handles")
        if (
            not (0 <= actor < self.players and 0 <= x < len(self.shard) and 0 <= y < len(self.shard))
            or x == y
        ):
            raise ValueError("invalid actor or face pair")
        a, b = sorted((x, y))
        noise = _Stream(_key(self.seed, self.n), f"inspect/{actor}/{a}/{b}").below(201) - 100
        return _central(self.dimensions[a], self.dimensions[b]) + noise

    def to_dict(self):
        body = asdict(self)
        body["revision"] = REVISION
        body["asset"] = ASSET_SHA256
        return {**body, "digest": _digest(body)}

    @classmethod
    def from_dict(cls, data):
        body = dict(data)
        digest = body.pop("digest", None)
        if (
            digest != _digest(body)
            or body.pop("revision", None) != REVISION
            or body.pop("asset", None) != ASSET_SHA256
        ):
            raise ValueError("puzzle bytes, asset or revision changed")
        if set(body) != {f.name for f in fields(cls)}:
            raise ValueError("unexpected puzzle fields")
        for key in ("anchors", "owner", "files", "shard", "mate", "volumes"):
            body[key] = tuple(body[key])
        for key in ("fine", "centers", "face_centers", "normals", "dimensions", "sites"):
            body[key] = tuple(map(tuple, body[key]))
        p = cls(**body)
        p.validate()
        return p

    def validate(self):
        n, m, count = self.n, self.players, len(self.shard)
        if type(n) is not int or type(m) is not int or PLAYERS.get(n) != m:
            raise ValueError("unexpected puzzle size")
        if (
            type(self.seed) is not int
            or self.seed < 0
            or type(self.proposals) is not int
            or not n <= self.proposals <= 262144
        ):
            raise ValueError("invalid draw")
        if any(len(a) != n for a in (self.owner, self.files, self.sites, self.centers, self.volumes)):
            raise ValueError("incomplete piece table")
        if (
            len(set(self.sites)) != n
            or any(len(p) != 3 or any(type(x) is not int for x in p) for p in self.sites)
            or self.identity != _digest([ASSET_SHA256, sorted(self.sites)])
        ):
            raise ValueError("invalid fracture identity")
        if count > 8 * n or any(
            len(a) != count
            for a in (self.mate, self.dimensions, self.fine, self.face_centers, self.normals)
        ):
            raise ValueError("invalid side table")
        if any(
            type(i) is not int
            for row in (self.owner, self.files, self.anchors, self.shard, self.mate)
            for i in row
        ):
            raise ValueError("invalid handle")
        expected = Counter({a: (n - 3) // m for a in range(m)})
        expected[-1] = 3
        if (
            len(self.anchors) != 3
            or Counter(self.owner) != expected
            or Counter(self.files) != expected
            or any(
                (p in self.anchors) != (a == -1)
                or (a == -1) != (b == -1)
                or (a >= 0 and m != 1 and a == b)
                for p, (a, b) in enumerate(zip(self.owner, self.files))
            )
        ):
            raise ValueError("invalid anchors or deal")
        if any(not math.isfinite(v) or v <= 0 for v in self.volumes) or any(
            len(row) != 3 or not all(map(math.isfinite, row))
            for row in self.centers + self.face_centers + self.normals + self.dimensions
        ):
            raise ValueError("nonfinite or invalid measurements")
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        for i, j in enumerate(self.mate):
            a, p, q = self.dimensions[i]
            if not (
                0 <= j < count
                and self.mate[j] == i
                and self.shard[i] != self.shard[j]
                and 0 <= self.shard[i] < n
                and self.dimensions[j] == (a, p, q)
                and a > 0
                and p > 0
                and 0 < q <= 1
                and self.face_centers[i] == self.face_centers[j]
                and self.normals[i] == tuple(-v for v in self.normals[j])
                and math.isclose(math.hypot(*self.normals[i]), 1, abs_tol=1e-12)
            ):
                raise ValueError("invalid interface")
            if i < j:
                graph.add_edge(self.shard[i], self.shard[j])
        if not nx.is_connected(graph) or 2 * graph.number_of_edges() != count:
            raise ValueError("missing or duplicate contacts")
        key = _key(self.seed, n)
        if any(type(x) is not int for row in self.fine for x in row) or self.fine != _measure(
            key, self.dimensions
        ):
            raise ValueError("changed measurements")
        self._validate_provenance(key)
        if self.geometry_digest != _geometry_digest(
            self.centers, self.volumes, self.shard, self.mate, self.dimensions, self.face_centers
        ):
            raise ValueError("changed geometry digest")

    def _validate_provenance(self, key):
        """Check the labels, deal and positions against persisted private sites.

        Byte identity with a fresh draw additionally requires regenerating
        the candidate. These checks are cheap enough on every fixture load.
        """
        pieces = _Stream(key, "pieces").shuffle(range(self.n))
        inverse = sorted(range(self.n), key=pieces.__getitem__)
        sites = [self.sites[i] for i in inverse]
        centers = tuple(self.centers[i] for i in pieces)
        if self.anchors != tuple(sorted(pieces[i] for i in _anchors(key, centers))):
            raise ValueError("changed reference pieces")
        if (self.owner, self.files) != _custody(key, self.n, self.anchors):
            raise ValueError("changed hand or record custody")
        if any(
            self.n * sum((x - y) ** 2 for x, y in zip(p, q)) < 45000**2 for p, q in combinations(sites, 2)
        ):
            raise ValueError("sites too close")
        # Each centroid belongs to its convex cell, even when outside the
        # ceramic. The comparisons check units and pairing on persisted data.
        for site, center in zip(sites, self.centers, strict=True):
            point = tuple(v * 1e6 for v in center)
            if min(math.dist(point, q) for q in sites) != math.dist(point, site):
                raise ValueError("centroid outside its cell")
        sides = [(inverse[self.shard[x]], inverse[self.shard[y]]) for x, y in enumerate(self.mate)]
        if sides != _Stream(key, "sides").shuffle(sorted(sides)):
            raise ValueError("changed face labels")
        for x, (i, j) in enumerate(sides):
            a, b = self.sites[i], self.sites[j]
            d = math.dist(a, b)
            expected = tuple((v - u) / d for u, v in zip(a, b))
            point = tuple(v * 1e6 for v in self.face_centers[x])
            if math.dist(self.normals[x], expected) > 1e-12 or not math.isclose(
                math.dist(point, a), math.dist(point, b), rel_tol=1e-12, abs_tol=1e-8
            ):
                raise ValueError("face disagrees with bisector")


def _geometry_digest(centers, volumes, shard, mate, dimensions, face_centers):
    # Remove both physical label permutations when identifying repeated geometry.
    pieces = sorted(zip(centers, volumes))
    contacts = sorted(
        (sorted((centers[shard[i]], centers[shard[j]])), dimensions[i], face_centers[i])
        for i, j in enumerate(mate)
        if i < j
    )
    return _digest([pieces, contacts])


def _measure(key, dimensions):
    rng = _Stream(key, "side-readings")
    return tuple(
        tuple(max(1, round(Fraction(str(value)) * (920 + rng.below(161)) / 1000)) for value in row[:2])
        for row in dimensions
    )


@lru_cache(maxsize=128)
def _anchors(key, centers):
    n = len(centers)
    order = sorted(_Stream(key, "height-ties").shuffle(range(n)), key=lambda p: centers[p][2])
    triples = list(product(order[: n // 3], order[n // 3 : 2 * n // 3], order[2 * n // 3 :]))

    def spread(parts):
        distances = [
            sum((x - y) ** 2 for x, y in zip(centers[a], centers[b])) for a, b in combinations(parts, 2)
        ]
        return min(distances), sum(distances)

    return max(_Stream(key, "triple-ties").shuffle(triples), key=spread)


def _custody(key, n, anchors):
    m = PLAYERS[n]
    hands = _Stream(key, "loose").shuffle([p for p in range(n) if p not in anchors])
    order = _Stream(key, "players").shuffle(range(m))
    owner, files = [-1] * n, [-1] * n
    for i in range(0, len(hands), m):
        holders = list(order)
        if m > 1:
            rng = _Stream(key, f"record/{i}")
            while any(a == b for a, b in zip(order, holders)):
                holders = rng.shuffle(order)
        for p, a, b in zip(hands[i : i + m], order, holders, strict=True):
            owner[p], files[p] = a, b

    return tuple(owner), tuple(files)


def _deal(seed, sites, proposals, centers, volumes, contacts):
    n = len(sites)
    m = PLAYERS[n]
    key = _key(seed, n)
    pieces = _Stream(key, "pieces").shuffle(range(n))
    metric_centers = tuple(tuple(float(x) / 1000 for x in c) for c in centers)
    anchors = tuple(sorted(pieces[p] for p in _anchors(key, metric_centers)))
    owner, files = _custody(key, n, anchors)

    sides = _Stream(key, "sides").shuffle(
        sorted((a, b) for i, j in contacts for a, b in ((i, j), (j, i)))
    )
    ids = {pair: k for k, pair in enumerate(sides)}
    shard = tuple(pieces[i] for i, j in sides)
    mate = tuple(ids[j, i] for i, j in sides)
    dims, face_centers, normals = [], [], []
    for i, j in sides:
        a, p, q, c, normal = contacts[min(i, j), max(i, j)]
        dims.append(tuple(map(float, (a, p, q))))
        face_centers.append(tuple(float(v) / 1000 for v in c))
        normals.append(tuple((1 if i < j else -1) * float(v) for v in normal))

    perm = sorted(range(n), key=pieces.__getitem__)
    positions = tuple(metric_centers[i] for i in perm)
    volumes = tuple(float(volumes[i]) for i in perm)
    sites = tuple(tuple(map(int, site)) for site in sites)
    p = Puzzle(
        seed,
        n,
        m,
        anchors,
        tuple(owner),
        tuple(files),
        shard,
        mate,
        _measure(key, dims),
        positions,
        tuple(face_centers),
        tuple(normals),
        tuple(dims),
        volumes,
        sites,
        proposals,
        _digest([ASSET_SHA256, sorted(sites)]),
        _geometry_digest(positions, volumes, shard, mate, dims, face_centers),
    )
    p.validate()
    return p


def generate(seed: int, n: int = 45) -> Puzzle:
    """Generate exactly one candidate. Caller logs rejections and controls retries."""
    if type(seed) is not int or seed < 0 or type(n) is not int or n not in PLAYERS:
        raise ValueError("expected nonnegative seed and size 9, 10 or 45")
    from .geometry import fracture

    return _deal(seed, *fracture(_Stream(_key(seed, n), "sites"), n))
