"""Freeze independent blocks, paired graph draws and controller provenance."""

import hashlib
import json
import os
import platform
import secrets
import tempfile
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path
from random import Random

import networkx as nx

from feasibility import networks, precision
from swarm import motion

from . import analysis
from .controllers import SCRIPTS
from .engine import settings
from .geom_witness import witness
from .keys import canonical, derive, digest
from .model import GUIDE_FILE
from .puzzle import ASSET_SHA256, PLAYERS, Puzzle, Rejected, generate

PHASES = ("demo", "solo", "engineering", "pilot", "confirm", "timing")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def environment():
    code = {p.name: file_hash(p) for p in Path(__file__).parent.glob("*.py")}
    for module in (networks, precision, motion):
        code[module.__name__] = file_hash(module.__file__)
    return {
        "python": platform.python_version(),
        "dependencies": {p: version(p) for p in ("networkx", "numpy", "scipy", "trimesh")},
        "sources": code,
        "history": file_hash(Path(__file__).with_name("historical.json")),
        "guide": file_hash(GUIDE_FILE),
        "vase": ASSET_SHA256,
    }


def write_once(path, data):
    """Persist a complete JSON artifact without replacing any earlier evidence."""
    payload = canonical(data) + b"\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(payload)
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            require(path.read_bytes() == payload, f"conflicting artifact {path.name}")
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(tmp.name).unlink()


def draw(root, phase, block, n):
    rejected = []
    for i in range(256):
        seed = derive(root, "fracture", phase, block, i)
        try:
            puzzle = generate(seed, n)
        except Rejected as error:
            rejected.append({"seed": seed, "reason": str(error), "proposals": error.proposals})
            continue
        return puzzle, rejected
    raise RuntimeError("256 rejected proposals, stop and investigate")


def assignments(root, phase, block, size):
    seed = derive(root, "graphs", phase, block)
    cells = list(analysis.CELLS) if size == 45 else ["tiny"]
    if phase == "solo":
        cells = ["candidate", "uniform"]
    Random(derive(root, "order", phase, block)).shuffle(cells)
    games = []
    for cell in cells:
        g = (
            networks.graph(14, int(cell[-1]), cell[:-1], seed)
            if size == 45
            else nx.complete_graph(PLAYERS[size])
        )
        games.append({"cell": cell, "edges": [list(e) for e in sorted(g.edges())]})
    return {"graph_seed": seed, "game_seed": derive(root, "game", phase, block), "games": games}


def _prepare_block(args):
    path, root, phase, block, n = args
    checkpoint = path / f"{block}.draw.json"
    if checkpoint.exists():
        data = json.loads(checkpoint.read_bytes())
        entry = data["entry"]
        require(
            data["digest"] == digest(entry)
            and entry["block"] == block
            and entry["accepted"] == derive(root, "fracture", phase, block, len(entry["rejections"])),
            "invalid draw checkpoint",
        )
        read_puzzle(path, entry, {"size": n})
        return entry
    puzzle, rejected = draw(root, phase, block, n)
    certificate = witness(puzzle)
    body = puzzle.to_dict()
    write_once(path / f"{block}.json", body)
    entry = dict(
        block=block,
        accepted=puzzle.seed,
        identity=puzzle.identity,
        grid=puzzle.grid_digest,
        geometry=puzzle.geometry_digest,
        puzzle=body["digest"],
        rejections=rejected,
        witness=certificate,
        **assignments(root, phase, block, n),
    )
    write_once(checkpoint, {"entry": entry, "digest": digest(entry)})
    return entry


def read_puzzle(path, block, manifest, redraw=False):
    key = block["block"]
    p = Puzzle.from_dict(json.loads((path / f"{key}.json").read_bytes()))
    require(
        p.n == manifest["size"]
        and p.identity == block["identity"]
        and p.grid_digest == block["grid"]
        and p.geometry_digest == block["geometry"]
        and p.to_dict()["digest"] == block["puzzle"]
        and p.seed == block["accepted"],
        "puzzle does not match register",
    )
    if redraw:
        fresh, rejects = draw(manifest["root"], manifest["draw_phase"], key, p.n)
        require(
            fresh == p and rejects == block["rejections"] and witness(p) == block["witness"],
            "independent regeneration mismatch",
        )
    return p


def load(path, expected=None):
    manifest = json.loads((path / "manifest.json").read_bytes())
    root = digest(manifest)
    require(
        manifest["phase"] == "demo" or expected, "use the independently recorded --expected commitment"
    )
    require(
        json.loads((path / "commitment.json").read_bytes()) == root
        and (expected is None or expected == root),
        "register commitment mismatch",
    )
    require(manifest["environment"] == environment(), "use the registered source and dependency versions")
    require(manifest["count"] == len(manifest["blocks"]) > 0, "incomplete block schedule")
    for i, b in enumerate(manifest["blocks"]):
        block = f"{i:06d}"
        require(
            b["block"] == block
            and all(
                b[k] == v
                for k, v in assignments(
                    manifest["root"], manifest["draw_phase"], block, manifest["size"]
                ).items()
            ),
            "incorrect graph or order",
        )
        require(
            b["accepted"]
            == derive(manifest["root"], "fracture", manifest["draw_phase"], block, len(b["rejections"])),
            "incorrect draw",
        )
    return manifest, root


def _admit(model, stations, benchmarks):
    from .model_benchmark import compare
    from .model_stations import evaluate

    require(stations and benchmarks, "station and benchmark logs required")
    station = evaluate(stations)
    benchmark = compare(benchmarks)
    require(station["passed"] and benchmark["passed"], "controller failed qualification")
    require(station["identity"] == benchmark["identity"] == model.identity, "tested controller differs")
    require({p["width"] for p in benchmark["profiles"]} == {1, 2, 4}, "test widths 1, 2 and 4")
    return {
        "stations": station,
        "benchmark": benchmark,
        "sha256": [file_hash(p) for p in [stations, *benchmarks]],
    }


def prepare(
    path,
    *,
    controller="relay",
    model=None,
    phase="demo",
    seed=None,
    size=None,
    blocks=None,
    clock="rounds",
    horizon=None,
    channel="full",
    delivery="full",
    profile="descriptive",
    previous=None,
    stations=None,
    benchmarks=(),
    registration=None,
    processes=1,
    previous_sha=None,
):
    """Stage a new immutable register. Use a fresh directory for each phase."""
    path = Path(path)
    require(phase in PHASES and controller in (*SCRIPTS, "model"), "unknown phase or controller")
    require((controller == "model") == (model is not None), "model controller requires local backend")
    require(
        profile in analysis.PROFILES and (phase == "confirm") == (profile != "descriptive"),
        "select exactly one inferential profile for confirmation only",
    )
    require(type(processes) is int and processes > 0, "invalid generator width")
    root = secrets.token_hex(32) if seed is None else str(seed)
    draw_phase, prior, pilot, qualification = phase, None, None, None
    n = 45 if size is None else size
    count = 1 if blocks is None else blocks
    deadline = 24 if horizon is None else horizon
    identity = model.identity if model is not None else None
    excluded = []
    paired = None
    if phase != "demo":
        archive = Path(__file__).with_name("historical.json")
        excluded = json.loads(archive.read_bytes())
        require(
            model is not None
            and seed is None
            and size is None
            and blocks is None
            and channel == delivery == "full",
            "study phases fix model, draws, size and channels",
        )
        require(
            clock == ("seconds" if phase == "timing" else "rounds")
            and ((phase == "timing") == (horizon is not None)),
            "freeze the separate seconds deadline",
        )
        if phase == "solo":
            qualification = _admit(model, stations, benchmarks)
            n, count, deadline = 10, 10, 36
        else:
            require(previous, "previous register required")
            parent, prior = load(Path(previous), previous_sha)
            require(parent["model"] == identity, "different qualified controller")
            if phase == "timing":
                require(
                    parent["phase"] in ("engineering", "pilot", "confirm"), "pair with network register"
                )
                count, root, draw_phase = parent["count"], parent["root"], parent["draw_phase"]
                paired = digest(parent["blocks"])
                excluded = parent["excluded"]
            else:
                excluded = parent["excluded"] + [b["grid"] for b in parent["blocks"]]
                from .study import collect

                required = {"engineering": "solo", "pilot": "engineering", "confirm": "pilot"}[phase]
                require(parent["phase"] == required, f"requires {required}")
                evidence = collect(Path(previous), verify=True, expected=prior)
                require(evidence["gate"]["passed"], f"failed {required} gate")
                qualification = {
                    "previous": prior,
                    "gate": evidence["gate"],
                    "records": digest(evidence["rows"]),
                }
                count = 8 if phase == "engineering" else 32
                if phase == "confirm":
                    decision = evidence["plan"]["profiles"][profile]
                    require(decision["eligible"], "pilot sizing gate failed")
                    require(
                        registration and registration.strip(), "supply external registration reference"
                    )
                    count, pilot = decision["blocks"], evidence["rows"]
    require(type(n) is int and n in PLAYERS and type(count) is int and count > 0, "invalid size or count")
    rules = settings(0, clock, deadline, channel, delivery)
    del rules["seed"]
    manifest = {
        "version": "3.1",
        "root": root,
        "phase": phase,
        "draw_phase": draw_phase,
        "size": n,
        "count": count,
        "rules": rules,
        "controller": controller,
        "model": identity,
        "workers": identity["slots"] if identity else 1,
        "environment": environment(),
        "profile": profile,
        "parent": prior,
        "pilot": pilot,
        "qualification": qualification,
        "registration": registration,
        "excluded": excluded,
        "paired": paired,
    }
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_once(path / "design.json", manifest)
    write_once(path / "design.sha256", digest(manifest))
    return resume(path, processes)


def resume(path, processes=1):
    """Continue precollection generation without replacing a single draw."""
    path = Path(path)
    manifest = json.loads((path / "design.json").read_bytes())
    require(
        json.loads((path / "design.sha256").read_bytes()) == digest(manifest),
        "changed design during preparation",
    )
    require(manifest["environment"] == environment(), "sources changed during preparation")
    count = manifest["count"]
    args = [
        (path, manifest["root"], manifest["draw_phase"], f"{i:06d}", manifest["size"])
        for i in range(count)
    ]
    if processes == 1:
        schedule = list(map(_prepare_block, args))
    else:
        with ProcessPoolExecutor(max_workers=processes) as pool:
            schedule = list(pool.map(_prepare_block, args))
    require(len({b["identity"] for b in schedule}) == count, "duplicate fracture")
    if manifest["paired"]:
        require(digest(schedule) == manifest["paired"], "unmatched physical assignments")
    require({b["grid"] for b in schedule}.isdisjoint(manifest["excluded"]), "fracture reuse")
    require(manifest["environment"] == environment(), "sources changed during preparation")
    manifest["blocks"] = schedule
    write_once(path / "manifest.json", manifest)
    commitment = digest(manifest)
    write_once(path / "commitment.json", commitment)
    return commitment
