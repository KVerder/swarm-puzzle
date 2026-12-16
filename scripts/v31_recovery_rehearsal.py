"""Rehearse V3.1 recovery with real model receipts in disposable storage.

A copy of one game simulates a power failure after receipt persistence and
before round commit. A second copy drops the receipt before it reaches the
coordinator. No model is called. This verifies replay and fail-closed
behaviour, not recovery of an unknowable backend reply.
"""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import networkx as nx

from swarm.v3 import register, study
from swarm.v3.journal import Journal, UncertainDispatch
from swarm.v3.run import play


def rehearse(path, expected):
    """Use the first solo candidate. Never read a live or incomplete study."""
    manifest, root = register.load(path, expected)
    register.require(manifest["phase"] == "solo", "a sealed solo cohort is required")
    original = study.collect(path, verify=True, expected=root)
    register.require(not original["missing"], "incomplete solo evidence")
    block = manifest["blocks"][0]
    row = next(r for r in original["rows"] if r["cell"] == "candidate" and r["block"] == block["block"])
    puzzle = register.read_puzzle(path, block, manifest)
    graph = nx.empty_graph(puzzle.players)
    header = {
        "register": root,
        "block": block["block"],
        "cell": row["cell"],
        "controller": "model",
        "puzzle": block["puzzle"],
        "rules": dict(seed=block["game_seed"], **manifest["rules"]),
        "model": manifest["model"],
        "workers": manifest["workers"],
    }
    db = path / (block["block"] + "-candidate.sqlite")
    with Journal(db, header, read_only=True) as src:
        src.verify(row["seal"])
        frames = src.frames()
        inputs = {f["step"]: src.views(f["step"]) for f in frames}
        outputs = {f["step"]: src.responses(f["step"]) for f in frames}
    with TemporaryDirectory(prefix="swarm-recovery-") as scratch:
        durable = Path(scratch) / "durable.sqlite"
        with Journal(durable, header) as j:
            for f in frames:
                i = f["step"]
                j.collect(i, inputs[i], lambda a, v: outputs[i][a])
                if i != frames[-1]["step"]:
                    j.commit(i, f)

        def forbidden(*args):
            raise AssertionError("Unpermitted model redispatch")

        offline = SimpleNamespace(identity=header["model"], decide=forbidden)
        resumed = play(durable, header, puzzle, graph, model=offline)
        register.require(resumed["semantic"] == row["semantic"], "changed result after recovery")
        register.require(
            resumed == play(durable, header, puzzle, graph, verify=True, expected=resumed["seal"]),
            "recovered trajectory failed replay",
        )
        # Stop between a simulated server completion and durable receipt.
        gap = Path(scratch) / "uncertain.sqlite"
        calls = []

        def lose_response(actor, view):
            calls.append(actor)
            raise TimeoutError("lost response")

        try:
            with Journal(gap, header) as j:
                j.collect(1, inputs[1], lose_response)
        except UncertainDispatch:
            pass
        else:
            raise AssertionError("timeout had no effect")
        try:
            play(gap, header, puzzle, graph, model=offline)
        except UncertainDispatch:
            pass
        else:
            raise AssertionError("unresolved response was scored")
        register.require(len(calls) == 1, "wrong number of simulated calls")
    return {
        "register": root,
        "original_seal": row["seal"],
        "semantic": row["semantic"],
        "durable_receipts": sum(map(len, outputs.values())),
        "recovered_without_redispatch": True,
        "uncertain_dispatch_blocked": True,
        "lost_response_recovered": False,
        "model_calls": 0,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--expected", required=True)
    args = cli.parse_args()
    print(json.dumps(rehearse(args.path, args.expected), indent=2))
