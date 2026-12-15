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


def _sync_directory(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_once(path, data):
    """Persist a complete JSON artifact without replacing any earlier evidence."""
    payload = canonical(data) + b"\n"
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(payload)
        tmp.flush()
        os.fsync(tmp.fileno())
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            require(path.read_bytes() == payload, f"conflicting artifact {path.name}")
        _sync_directory(path.parent)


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


def _require_held_out(station):
    from .model_stations import DEVELOPMENT_SEEDS

    seed = station.get("seed")
    require(
        type(seed) is int and 0 <= seed < 2**63 and seed not in DEVELOPMENT_SEEDS,
        "use a held-out station seed outside the public development set",
    )


def _validate_contract(m):
    try:
        _check_design(m)
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise ValueError("incomplete or malformed study register") from error


def _check_design(m):
    """A pinned digest commits the bytes. Check their scientific meaning too."""
    phase, controller, profile = m["phase"], m["controller"], m["profile"]
    rules, identity = m["rules"], m["model"]
    require(m["version"] == "3.1" and phase in PHASES, "unknown protocol or phase")
    require(type(m["size"]) is int and m["size"] in PLAYERS, "invalid puzzle size")
    require(type(m["count"]) is int and m["count"] == len(m["blocks"]) > 0, "incomplete block schedule")
    require(
        controller in (*SCRIPTS, "model") and (controller == "model") == (identity is not None),
        "controller does not match model identity",
    )
    require(
        type(m["workers"]) is int
        and m["workers"] > 0
        and m["workers"] == (identity["slots"] if identity is not None else 1),
        "invalid worker count",
    )
    require(
        profile in analysis.PROFILES and (phase == "confirm") == (profile != "descriptive"),
        "inference outside registered confirmation",
    )
    require(set(rules) == {"clock", "horizon", "channel", "delivery"}, "unknown rule fields")
    settings(0, **rules)
    require(phase == "timing" or m["draw_phase"] == phase, "wrong seed namespace")
    require((phase == "confirm") == (m["pilot"] is not None), "unexpected pilot data")
    grids = {b["grid"] for b in m["blocks"]}
    require(len(grids) == m["count"] and grids.isdisjoint(m["excluded"]), "fracture reuse")
    if phase == "demo":
        return
    require(
        (phase == "timing") == (m["qualification"] is None)
        and (phase == "solo") == (m["parent"] is None)
        and (phase == "timing") == (m["paired"] is not None),
        "invalid study lineage",
    )

    require(
        controller == "model"
        and identity["kind"] == "llama.cpp"
        and m["workers"] in (1, 2, 4)
        and identity["context"] == 32768,
        "unqualified model configuration",
    )
    require(rules["delivery"] == rules["channel"] == "full", "unregistered channel intervention")
    require(m["size"] == (10 if phase == "solo" else 45), "wrong study size")
    require(
        set(json.loads(Path(__file__).with_name("historical.json").read_bytes())) <= set(m["excluded"]),
        "missing development exclusions",
    )
    counts = {"solo": 10, "engineering": 8, "pilot": 32}
    if phase == "timing":
        draw_phase = m["draw_phase"]
        require(
            rules["clock"] == "seconds"
            and m["parent"]
            and draw_phase in ("engineering", "pilot", "confirm")
            and m["paired"] == digest(m["blocks"]),
            "unmatched timing register",
        )
        if draw_phase in counts:
            require(m["count"] == counts[draw_phase], "incorrect paired sample")
        return
    require(
        rules["clock"] == "rounds" and rules["horizon"] == (36 if phase == "solo" else 24),
        "wrong primary deadline",
    )
    if phase in counts:
        require(m["count"] == counts[phase], "incorrect study sample")
    q = m["qualification"]
    if phase == "solo":
        from .model_stations import CASES, MIN_CORRECT, STATIONS

        station, benchmark = q["stations"], q["benchmark"]
        _require_held_out(station)
        profiles = benchmark["profiles"]
        require(
            set(station["stations"]) == set(STATIONS)
            and all(
                result["passed"] is True
                and result["invalid"] == 0
                and MIN_CORRECT <= result["complete_cases"] <= CASES
                for result in station["stations"].values()
            ),
            "incomplete station results",
        )
        require(
            station["passed"] is True
            and benchmark["passed"] is True
            and digest(station["identity"]) == digest(benchmark["identity"]) == digest(identity)
            and benchmark["stable_reference"] is True
            and sorted(p["width"] for p in profiles) == [1, 2, 4]
            and any(p["width"] == m["workers"] and p["passed"] is True for p in profiles)
            and {p["grid"] for p in profiles} <= set(m["excluded"])
            and benchmark["width"] == m["workers"]
            and station["calls"] == 4 * CASES * len(STATIONS),
            "invalid admission results",
        )
    else:
        require(
            m["parent"]
            and q["previous"] == m["parent"]
            and q["gate"]["passed"] is True
            and q["gate"]["complete"] is True,
            "previous qualification gate not satisfied",
        )
    if phase == "confirm":
        from .study import gate

        pilot = m["pilot"]
        require(
            m["registration"] and m["registration"].strip() and q["records"] == digest(pilot),
            "unregistered confirmation or altered pilot",
        )
        sizing = analysis.plan(pilot, [f"{i:06d}" for i in range(32)])["profiles"][profile]
        require(
            sizing["eligible"]
            and sizing["blocks"] == m["count"]
            and digest(gate("pilot", pilot, True)) == digest(q["gate"]),
            "pilot gate or sizing mismatch",
        )


def load(path, expected=None, *, batch=None):
    manifest = json.loads((path / "manifest.json").read_bytes())
    root = digest(manifest)
    require(
        isinstance(manifest, dict) and (manifest.get("phase") == "demo" or expected),
        "use the independently recorded --expected commitment",
    )
    require(
        json.loads((path / "commitment.json").read_bytes()) == root
        and (expected is None or expected == root),
        "register commitment mismatch",
    )
    require(
        manifest.get("environment") == environment(), "use the registered source and dependency versions"
    )
    _validate_contract(manifest)
    lo, hi = 0, manifest["count"]
    if batch is not None:
        require(
            len(batch) == 2 and all(type(i) is int for i in batch) and 0 <= batch[0] < batch[1] <= hi,
            "invalid execution range",
        )
        lo, hi = batch
    # Every job checks the entire pinned digest. Only re-draw the graph
    # assignments used in this job. Offline verification always checks all.
    for i in range(lo, hi):
        b = manifest["blocks"][i]
        block = f"{i:06d}"
        phase = manifest["draw_phase"]
        require(
            b["block"] == block
            and all(
                canonical(b[k]) == canonical(v)
                for k, v in assignments(manifest["root"], phase, block, manifest["size"]).items()
            ),
            "incorrect graph or order",
        )
        attempts = [r["seed"] for r in b["rejections"]] + [b["accepted"]]
        require(
            len(attempts) <= 256
            and all(
                type(seed) is int and seed == derive(manifest["root"], "fracture", phase, block, j)
                for j, seed in enumerate(attempts)
            ),
            "incorrect draw",
        )
    return manifest, root


def _admit(model, stations, benchmarks):
    from .model_benchmark import compare
    from .model_stations import evaluate

    require(stations and benchmarks, "station and benchmark logs required")
    station = evaluate(stations)
    _require_held_out(station)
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
            excluded = sorted(set(excluded) | {p["grid"] for p in qualification["benchmark"]["profiles"]})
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
    _sync_directory(path.parent)
    # Publishing the design is the recovery boundary. Its checksum must
    # already be durable when design.json first becomes visible.
    write_once(path / "design.sha256", digest(manifest))
    write_once(path / "design.json", manifest)
    return resume(path, processes)


def resume(path, processes=1):
    """Continue precollection generation without replacing a single draw."""
    require(type(processes) is int and processes > 0, "invalid generator width")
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
    _validate_contract(manifest)
    write_once(path / "manifest.json", manifest)
    commitment = digest(manifest)
    write_once(path / "commitment.json", commitment)
    return commitment
