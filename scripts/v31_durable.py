"""Run a registered single-slot batch with independent, durable model receipts.

The game journal remains authoritative. A separate process saves each model
envelope before returning it to the coordinator. On restart only a matching
saved envelope can close an unresolved dispatch. A failed generation, missing
record or inconsistent request never causes another completion call.
"""

import argparse
import json
import multiprocessing
import os
import sqlite3
import time
import zlib
from contextlib import closing, contextmanager
from pathlib import Path

from swarm.v3 import model, register, study
from swarm.v3.journal import Journal, UncertainDispatch
from swarm.v3.keys import digest
from swarm.v3.receipts import validate_receipt
from swarm.v3.register import require
from swarm.v3.run import decision_seed


def _storage(folder, game, lookup):
    # One small database per game. No recovery path may create missing evidence.
    path = folder / f"{game}.sqlite"
    require(not path.is_symlink(), "unexpected receipt link")
    if lookup and not path.is_file():
        raise UncertainDispatch("no worker record for the interrupted game")
    mode = "ro" if lookup else "rwc"
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True, timeout=0)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if not lookup:
            db.execute("PRAGMA synchronous=EXTRA")
            db.execute(
                "CREATE TABLE IF NOT EXISTS replies (address TEXT PRIMARY KEY, "
                "request TEXT NOT NULL, elapsed INTEGER, envelope BLOB, seal TEXT)"
            )
        return db
    except BaseException:
        db.close()
        raise


def _exchange(folder, native, game, address, fingerprint, prepared, lookup):
    """Claim once before generation. Only a second committed write permits replay."""
    with closing(_storage(folder, game, lookup)) as db:
        if not lookup:
            try:
                with db:
                    db.execute("INSERT INTO replies(address, request) VALUES (?,?)", (address, fingerprint))
            except sqlite3.IntegrityError as exc:
                raise UncertainDispatch("decision address has already been claimed") from exc
            start = time.monotonic_ns()
            envelope = native.infer(prepared)
            elapsed = time.monotonic_ns() - start
            body = model.compact(envelope)
            seal = digest([address, fingerprint, elapsed, body])
            with db:
                update = db.execute(
                    "UPDATE replies SET elapsed=?, envelope=?, seal=? WHERE address=? "
                    "AND request=? AND seal IS NULL",
                    (elapsed, zlib.compress(body.encode()), seal, address, fingerprint),
                )
                require(update.rowcount == 1, "lost worker claim")
        row = db.execute(
            "SELECT request, elapsed, envelope, seal FROM replies WHERE address=?", (address,)
        ).fetchone()
        if not row or row[3] is None:
            raise UncertainDispatch("worker has no durable reply")
        request, elapsed, packed, seal = row
        require(request == fingerprint, "worker request changed")
        body = zlib.decompress(packed).decode()
        require(seal == digest([address, fingerprint, elapsed, body]), "damaged worker reply")
        return elapsed, json.loads(body)


def _serve(pipe, folder, native):
    os.umask(0o077)
    with pipe:
        try:
            while True:
                message = pipe.recv_bytes()
                if not message:
                    return
                args = json.loads(message)
                try:
                    result = _exchange(folder, native, *args)
                except Exception as error:
                    pipe.send_bytes(model.compact({"error": str(error)}).encode())
                    return
                pipe.send_bytes(model.compact({"result": result}).encode())
        except (BrokenPipeError, EOFError, ConnectionResetError):
            # A dead coordinator cannot cancel an already received inference.
            return


@contextmanager
def worker(folder, native):
    """Spawn before opening a game. The child only receives prepared input."""
    require(native.identity["slots"] == 1, "only the single-slot deployment is supported")
    require(not folder.is_symlink(), "unexpected worker directory link")
    folder.mkdir(mode=0o700, exist_ok=True)
    require(folder.stat().st_mode & 0o077 == 0, "worker folder must be private")
    register._sync_directory(folder.parent)
    context = multiprocessing.get_context("spawn")
    pipe, child = context.Pipe()
    process = context.Process(target=_serve, args=(child, folder, native))
    process.start()
    child.close()
    try:
        yield pipe
    finally:
        pipe.close()
        process.join()
    require(process.exitcode == 0, "receipt worker failed")


class Client:
    def __init__(self, native, pipe, header):
        self.native, self.pipe = native, pipe
        self.identity = native.identity
        require(self.identity == header["model"], "registered model required")
        self.game = digest([header["register"], header["block"], header["cell"]])
        self.header = digest(header)

    def prepare(self, view, seed):
        # Native preflight still measures every input at the opening barrier.
        return view, seed, self.native.prepare(view, seed)

    def envelope(self, staged, *, lookup):
        view, seed, prepared = staged
        address = digest([self.game, view["actor"], view["step"]])
        fingerprint = model.sha(model.compact([self.header, view, seed, prepared]))
        message = [self.game, address, fingerprint, prepared, lookup]
        self.pipe.send_bytes(model.compact(message).encode())
        response = json.loads(self.pipe.recv_bytes())
        if "error" in response:
            raise UncertainDispatch(response["error"])
        elapsed, answer = response["result"]
        require(
            answer["request_json"] == model.compact(prepared["request"])
            and answer["rendered"] == prepared["rendered"],
            "receipt does not match prepared input",
        )
        validate_receipt(view, seed, self.identity, answer)
        return elapsed, answer

    def infer(self, staged):
        return self.envelope(staged, lookup=False)[1]


def recover(db, header, client):
    """Fill only the outstanding send in the last uncommitted barrier."""
    require(db.is_file(), "missing game journal")
    with Journal(db, header) as journal:
        rounds = journal._ledger.rounds
        if not rounds or rounds[-1].frame is not None:
            return 0
        batch = rounds[-1]
        missing = batch.sent - batch.results.keys()
        require(len(missing) <= 1, "unexpected simultaneous dispatches")
        for actor in missing:
            view = batch.views[actor]
            require(view["actor"] == actor, "interrupted decision actor mismatch")
            staged = client.prepare(view, decision_seed(header["rules"]["seed"], actor, view))
            elapsed, envelope = client.envelope(staged, lookup=True)
            # Journal.collect refuses unresolved sends. Its normal append path
            # validates this transition and binds it to the original hash chain.
            journal._append("receipt", len(rounds), [[actor, elapsed, envelope]])
        return len(missing)


def run_batch(path, expected, native, batch):
    """Keep the original schedule, replay, admission checks and outcome markers."""
    manifest, root = register.load(path, expected, batch=batch)
    require(manifest["controller"] == "model" and manifest["model"] == native.identity,
            "registered model required")
    require(manifest["rules"]["clock"] == "rounds", "only the rounds clock is supported")
    retained = study._retained_outcomes(path / "results.json", root, manifest["phase"])
    seals, recovered = [], []
    with worker(path / "worker", native) as pipe:
        for b in manifest["blocks"][slice(*batch)]:
            puzzle = register.read_puzzle(path, b, manifest)
            for assignment in b["games"]:
                cell, block = assignment["cell"], b["block"]
                client = None
                if cell != "uniform":
                    header = {
                        "register": root, "block": block, "cell": cell, "controller": "model",
                        "puzzle": b["puzzle"], "rules": dict(seed=b["game_seed"], **manifest["rules"]),
                        "model": manifest["model"], "workers": manifest["workers"],
                    }
                    client = Client(native, pipe, header)
                    name = f"{block}-{cell}"
                    marker = path / f"{name}.started"
                    if marker.exists() and retained is None and not (path / f"{name}.result.json").exists():
                        require(json.loads(marker.read_bytes()) == digest(header), "changed game marker")
                        if recover(path / f"{name}.sqlite", header, client):
                            recovered.append(name)
                row = study._game(path, manifest, root, b, puzzle, assignment, client, False, retained)
                seals.append({"block": block, "cell": cell, "seal": row["seal"]})
    return {"register": root, "phase": manifest["phase"], "batch": list(batch),
            "seals": seals, "recovered": recovered}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--batch", required=True, nargs=2, type=int, metavar=("START", "STOP"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--server", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=300)
    args = parser.parse_args()
    os.umask(0o077)
    native = model.LocalModel(args.url, args.weights, args.server, args.timeout)
    print(json.dumps(run_batch(args.path, args.expected, native, args.batch), indent=2))


if __name__ == "__main__":
    main()
