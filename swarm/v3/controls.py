"""Full-engine scripted engineering checks. No model or inferential claims."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx

from .engine import settings
from .journal import Journal
from .keys import digest
from .register import load, prepare, read_puzzle, require, write_once
from .run import play

ARMS = ("first", "uniform", "uniform_snap", "silent", "relay", "direct", "blank", "exchange", "inspect")


def _case(args):
    path, block, register, p, graph, arm, seconds = args
    policy = "relay" if arm in ("direct", "blank") else arm
    rules = settings(
        block["game_seed"],
        "seconds" if seconds else "rounds",
        seconds or 24,
        channel="silent" if arm == "silent" else "full",
        delivery=arm if policy != arm else "full",
    )
    cell = graph["cell"]
    manifest = {
        "register": register,
        "block": block["block"],
        "cell": cell,
        "controller": policy,
        "workers": 1,
        "puzzle": block["puzzle"],
        "rules": rules,
    }
    filename = f"{block['block']}-{cell}-{arm}-{rules['clock']}.sqlite"
    db = path / filename
    g = nx.empty_graph(14)
    g.add_edges_from(graph["edges"])
    result = play(db, manifest, p, g)
    require(result["invalid"] == 0, "control emitted illegal action")
    with Journal(db, manifest, read_only=True) as j:
        j.verify(result["seal"])
        if arm == "silent":
            result["trajectory"] = digest(j.frames())
        packets = (
            [
                [[d["actor"], d["packet"]] for d in frame["decisions"] if d["packet"]["kind"] != "none"]
                for frame in j.frames()
            ]
            if arm in ("relay", "direct", "blank")
            else None
        )
    return dict(block=block["block"], cell=cell, arm=arm, clock=rules["clock"], **result), packets


def suite(path, *, count=8, seed=315031, processes=1, seconds=24):
    """Developer controls, including one physical block at a diagnostic cutoff."""
    prepare(path, blocks=count, seed=seed, processes=processes)
    manifest, register = load(path)
    rows = []
    with ProcessPoolExecutor(max_workers=processes) as pool:
        for block in manifest["blocks"]:
            p = read_puzzle(path, block, manifest)
            cases = [
                (path, block, register, p, graph, arm, 0) for graph in block["games"] for arm in ARMS
            ]
            if seconds and block["block"] == "000000":
                cases += [
                    (path, block, register, p, graph, arm, seconds)
                    for graph in block["games"]
                    for arm in ("relay", "inspect")
                ]
            schedules = {}
            silent = set()
            for result, packets in pool.map(_case, cases):
                if result["clock"] == "rounds":
                    if packets is not None:
                        previous = schedules.setdefault(result["cell"], [])
                        for trace in previous:
                            require(all(a == b for a, b in zip(trace, packets)), "routing changed")
                        previous.append(packets)
                    if result["arm"] == "silent":
                        silent.add(
                            digest(
                                {k: v for k, v in result.items() if k not in ("cell", "semantic", "seal")}
                            )
                        )
                rows.append(
                    {k: v for k, v in result.items() if k not in ("semantic", "seal", "trajectory")}
                )
            require(len(silent) == 1, "silent control depends on social edges")
    report = {
        "seed": seed,
        "blocks": count,
        "seconds": seconds,
        "rejected": sum(len(b["rejections"]) for b in manifest["blocks"]),
        "puzzles": [b["puzzle"] for b in manifest["blocks"]],
        "rows": rows,
    }
    write_once(path / "controls.json", report)
    return report


def summarize(rows):
    table = {}
    for key in sorted({r["clock"] + "/" + r["arm"] for r in rows}):
        group = [r for r in rows if r["clock"] + "/" + r["arm"] == key]
        table[key] = {
            "games": len(group),
            **{
                field: sum(r[field] for r in group)
                for field in (
                    "solved",
                    "placed",
                    "invalid",
                    "decisions",
                    "conflicts",
                    "gifts",
                    "timely",
                    "actionable",
                    "inspections",
                )
            },
        }
    return table


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--processes", type=int, default=1)
    cli.add_argument("--blocks", type=int, default=8)
    args = cli.parse_args()
    data = suite(args.path, count=args.blocks, processes=args.processes)
    print(json.dumps(summarize(data["rows"]), indent=2))
