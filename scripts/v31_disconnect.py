"""Disconnect once during a fresh two-player demo and recover the saved reply.

The coordinator deliberately closes its private pipe after sending the first
request. This script refuses existing directories and accepts no study paths
for recovery. The original controller, server and scoring code are unchanged.
"""

import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import networkx as nx

from scripts import v31_durable as durable
from swarm.v3 import model, register, study
from swarm.v3.engine import Game
from swarm.v3.journal import Journal, UncertainDispatch
from swarm.v3.keys import digest
from swarm.v3.register import require
from swarm.v3.run import decision_seed


class Disconnect:
    def __init__(self, pipe):
        self.pipe = pipe

    def send_bytes(self, message):
        self.pipe.send_bytes(message)
        self.pipe.close()
        raise ConnectionAbortedError("demo coordinator disconnected before delivery")


def _rows(path):
    db, = (path / "worker").glob("*.sqlite")
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        return dict(conn.execute("SELECT address, seal FROM replies"))


def demonstrate(path, native):
    root = register.prepare(path, controller="model", model=native, size=9, seed=64, horizon=1)
    manifest, _ = register.load(path, root)
    b, = manifest["blocks"]
    puzzle = register.read_puzzle(path, b, manifest)
    header = {
        "register": root, "block": b["block"], "cell": "tiny", "controller": "model",
        "puzzle": b["puzzle"], "rules": dict(seed=b["game_seed"], **manifest["rules"]),
        "model": native.identity, "workers": 1,
    }
    game = Game(puzzle, nx.complete_graph(puzzle.players), header["rules"])
    views = game.views()
    db = path / "000000-tiny.sqlite"
    Journal.initialize(db, header)
    register.write_once(path / "000000-tiny.started", digest(header))
    with durable.worker(path / "worker", native) as pipe:
        client = durable.Client(native, Disconnect(pipe), header)
        staged = {a: client.prepare(v, decision_seed(b["game_seed"], a, v)) for a, v in views.items()}
        with Journal(db, header) as journal:
            try:
                journal.collect(1, views, lambda actor, view: client.infer(staged[actor]))
            except UncertainDispatch as error:
                if not isinstance(error.__cause__, ConnectionAbortedError):
                    raise
            else:
                raise AssertionError("disconnect did not interrupt the coordinator")
    before = _rows(path)
    require(len(before) == 1 and all(before.values()), "worker failed to save first reply")
    require(study.collect(path, verify=True, expected=root)["missing"], "game already scored")
    batch = durable.run_batch(path, root, native, [0, 1])
    require(batch["recovered"] == ["000000-tiny"], "missing recovery")
    after = _rows(path)
    require(before.items() <= after.items() and len(after) == len(views), "worker evidence changed")
    replay = study.collect(path, verify=True, expected=root, redraw=True)
    require(not replay["missing"], "missing result after recovery")
    row, = replay["rows"]
    require(row["decisions"] == len(views) and batch["seals"][0]["seal"] == row["seal"],
            "unexpected decisions or seal")
    with Journal(db, header, read_only=True) as journal:
        journal.verify(row["seal"])
        for a, v in views.items():
            address = digest([client.game, a, v["step"]])
            # Re-read with the exact request and compare the full envelope.
            prepared = staged[a][2]
            fingerprint = model.sha(model.compact([client.header, *staged[a]]))
            _, saved = durable._exchange(
                path / "worker", None, client.game, address, fingerprint, prepared, True
            )
            require(model.compact(saved) == model.compact(journal.responses(1)[a]), "reply changed")
    result = {
        "register": root, "grid": b["grid"], "seal": row["seal"], "semantic": row["semantic"],
        "deployment": digest(native.identity), "decisions": row["decisions"],
        "saved_before_restart": len(before), "saved_after_restart": len(after),
        "recovered": len(batch["recovered"]), "intact_envelopes": True, "redraw": True,
        "worker_sha256": register.file_hash(durable.__file__),
    }
    register.write_once(path / "disconnection.json", result)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--url", required=True)
    cli.add_argument("--server", required=True, type=Path)
    cli.add_argument("--weights", required=True, type=Path)
    cli.add_argument("--timeout", type=float, default=300)
    args = cli.parse_args()
    os.umask(0o077)
    actor = model.LocalModel(args.url, args.weights, args.server, args.timeout)
    print(json.dumps(demonstrate(args.path, actor), sort_keys=True, indent=2))
