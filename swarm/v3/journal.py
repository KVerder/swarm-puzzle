"""One durable execution log per V3 game, owned by a single coordinator.

Reconstruct from the same external manifest, replaying collect/commit in order.
Each dispatch is made only after its intent transaction commits. A crash in the
gap before durable receipt permanently blocks redispatch of that game. A
completed return, including invalid player content, is always replayed verbatim.

Use a private local directory. Keep SQLite WAL files alongside interrupted
databases. Close the writer before copying a sealed game. Keep seal digests and
the assignment register independently (the log cannot prove its own provenance
or detect replacement by an earlier valid copy without an external commitment).
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic_ns, time_ns


class JournalError(RuntimeError):
    """Invalid evidence, unexpected change to a frozen game or lifecycle error."""


class UncertainDispatch(JournalError):
    """A possible inference has no durable receipt. Do not resend or score."""


def _require(test, message):
    if not test:
        raise JournalError(message)


def _check_types(item):
    # json.dumps would silently turn integer keys into strings and tuples into
    # lists. A controller must see exactly the types used in subsequent replay.
    if type(item) is dict:
        for key, value in item.items():
            _require(type(key) is str, "non-string journal field")
            _check_types(value)
    elif type(item) is list:
        for value in item:
            _check_types(value)
    else:
        _require(type(item) in (str, bool, int, float, type(None)), "non-JSON journal field")


def _dump(item, *, sort=False):
    """Pinned Python JSON codec. Preserve order for all player-facing material."""
    try:
        return json.dumps(
            item, sort_keys=sort, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (ValueError, RecursionError) as error:
        raise JournalError("invalid JSON content") from error


def _encode(item, *, sort=False):
    """Validate external data. Decoded ledger entries already have native JSON types."""
    try:
        _check_types(item)
    except RecursionError as error:
        raise JournalError("cyclic or overlong JSON content") from error
    return _dump(item, sort=sort)


def _decode(body):
    try:
        value = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise JournalError("corrupt journal event") from error
    # An exact round-trip detects duplicate keys as well as alternate encodings.
    _require(_dump(value) == body, "noncanonical or duplicate journal field")
    return value


def _positive(n):
    return type(n) is int and n >= 1


def _actor(a):
    return type(a) is int and a >= 0


@dataclass
class _Round:
    views: dict[int, dict]
    sent: set[int] = field(default_factory=set)
    results: dict[int, dict] = field(default_factory=dict)
    frame: dict | None = None

    def require_certain(self):
        unresolved = self.sent - self.results.keys()
        if unresolved:
            raise UncertainDispatch(f"missing durable response for actor(s) {sorted(unresolved)}")


class _Ledger:
    """In-memory index, rebuildable from the log alone."""

    def __init__(self, manifest):
        self.manifest = manifest
        self.seq = 0
        self.tip = bytes(32)
        self.rounds: list[_Round] = []
        self.summary = None

    def semantic_digest(self, summary):
        # Only complete games have a semantic seal. Receipt arrival order and
        # host timings have no incidence on the game.
        state = hashlib.sha256(b"swarm/v3/play/1\0" + self.manifest)
        for batch in self.rounds:
            _require(batch.frame is not None, "unfinished round")
            for a, view in batch.views.items():
                result = {k: v for k, v in batch.results[a].items() if k != "metrics"}
                state.update(_dump([a, view, result]))
            state.update(_dump(batch.frame, sort=True))
        state.update(_encode(summary, sort=True))
        return state.hexdigest()

    def apply(self, body):
        kind, stamp, r, value = _decode(body)
        _require(_positive(stamp) and type(r) is int, "invalid journal position")
        _require(self.summary is None, "extra event after game seal")
        if self.seq == 0:
            _require(
                kind == "game" and r == 0 and _dump(value, sort=True) == self.manifest,
                "journal manifest mismatch",
            )
            return
        if kind == "plan":
            _require(r == len(self.rounds) + 1 and type(value) is list, "round gap")
            _require(not self.rounds or self.rounds[-1].frame is not None, "previous round open")
            views = {}
            for a, view in value:
                _require(_actor(a) and a not in views and type(view) is dict, "bad actor view")
                views[a] = view
            _require(list(views) == sorted(views), "bad view order")
            self.rounds.append(_Round(views))
            return

        _require(0 < r == len(self.rounds), "record for wrong round")
        batch = self.rounds[-1]
        if kind == "seal":
            summary, digest = value
            _require(
                type(summary) is dict and digest == self.semantic_digest(summary), "bad semantic seal"
            )
            self.summary = summary
            return
        _require(batch.frame is None, "extra record after round commit")
        if kind == "send":
            for a in value:
                _require(_actor(a) and a in batch.views and a not in batch.sent, "bad dispatch")
                batch.sent.add(a)
        elif kind == "receipt":
            for a, elapsed, answer in value:
                _require(
                    _actor(a)
                    and a in batch.sent
                    and a not in batch.results
                    and type(elapsed) is int
                    and elapsed >= 0
                    and type(answer) is dict,
                    "bad receipt",
                )
                batch.results[a] = answer
        elif kind == "incident":
            a, reason = value
            _require(
                _actor(a) and a in batch.sent and a not in batch.results and type(reason) is str,
                "bad transport incident",
            )
        elif kind == "commit":
            _require(
                type(value) is dict and batch.views.keys() == batch.results.keys(),
                "incomplete decision set",
            )
            batch.frame = value
        else:
            raise JournalError("unknown journal event")


def _link(previous, seq, body):
    return hashlib.sha256(b"swarm/v3/log/1\0" + previous + seq.to_bytes(8, "big") + body).digest()


class Journal:
    """Local SQLite journal. The manifest must bind game, fixture, rules and controller.

    Open with read_only=True for offline verification. To replay, call collect
    with the original views and call=None. Top-level actor keys are nonnegative
    integers. All other dictionaries must use strings and JSON-native values.
    Never put credentials or unrelated machine state in the manifest or replies.
    """

    @classmethod
    def initialize(cls, path, manifest):
        """Publish a complete game header before the durable dispatch marker.

        A process killed during SQLite setup must leave either no public file
        or a usable database. Never replace an existing or damaged journal.
        """
        path = Path(path)
        if not path.exists():
            with TemporaryDirectory(dir=path.parent) as folder:
                staged = Path(folder) / "game.sqlite"
                with cls(staged, manifest) as journal:
                    # Only the main file will be linked into the run directory.
                    result = journal._db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
                    _require(result == (0, 0, 0), "cannot checkpoint initial journal")
                os.link(staged, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def __init__(self, path, manifest: dict, *, read_only=False):
        _require(type(manifest) is dict and manifest, "missing game manifest")
        self._manifest = _encode(manifest, sort=True)
        self._ops = Lock()
        self._write_lock = Lock()
        self._read_only = read_only
        self._closed = False
        path = Path(path)
        _require(not path.is_symlink(), "journal cannot be a symlink")
        fresh = False
        if not read_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(fd)
                fresh = True

        mode = "ro" if read_only else "rw"
        try:
            self._db = sqlite3.connect(
                f"{path.resolve().as_uri()}?mode={mode}",
                uri=True,
                check_same_thread=False,
                timeout=0,
                isolation_level=None,
            )
            db = self._db
            db.execute("PRAGMA trusted_schema=OFF")
            if not read_only:
                db.execute("PRAGMA locking_mode=EXCLUSIVE")
                if fresh:
                    _require(
                        db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",), "WAL unavailable"
                    )
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN EXCLUSIVE")
                if fresh:
                    db.execute("CREATE TABLE log (seq INTEGER PRIMARY KEY, body BLOB, digest BLOB)")
                    db.execute("CREATE TABLE tip (id INTEGER PRIMARY KEY, seq INTEGER, digest BLOB)")
                    db.execute("INSERT INTO tip VALUES (1,0,zeroblob(32))")
                    self._ledger = _Ledger(self._manifest)
                    self._append("game", 0, manifest)
                else:
                    db.commit()
            if not fresh:
                self._ledger = self._read()
        except BaseException as error:
            if hasattr(self, "_db"):
                self._db.close()
            if isinstance(error, sqlite3.Error):
                raise JournalError("unavailable, damaged or busy journal") from error
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        with self._ops:
            if self._closed:
                return
            try:
                if not self._read_only and self._ledger.summary is not None:
                    # A finished game can be copied or replayed on read-only
                    # media without creating or shipping WAL sidecar files.
                    self._db.execute("PRAGMA journal_mode=DELETE")
            finally:
                self._db.close()
                self._closed = True

    def _read(self):
        ledger = _Ledger(self._manifest)
        try:
            _require(self._db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "damaged database")
            for seq, body, digest in self._db.execute("SELECT seq, body, digest FROM log ORDER BY seq"):
                _require(
                    seq == ledger.seq + 1
                    and type(body) is bytes
                    and _link(ledger.tip, seq, body) == digest,
                    "journal chain mismatch",
                )
                ledger.apply(body)
                ledger.seq, ledger.tip = seq, digest
            _require(
                ledger.seq
                and self._db.execute("SELECT * FROM tip").fetchall() == [(1, ledger.seq, ledger.tip)],
                "truncated journal",
            )
            return ledger
        except (sqlite3.Error, ValueError, TypeError, IndexError, KeyError) as error:
            raise JournalError("damaged journal") from error

    def _append(self, kind, r, value):
        _require(not self._read_only, "read-only journal")
        with self._write_lock:
            state = self._ledger
            seq = state.seq + 1
            body = _encode([kind, time_ns(), r, value])
            digest = _link(state.tip, seq, body)
            try:
                if not self._db.in_transaction:
                    self._db.execute("BEGIN IMMEDIATE")
                self._db.execute("INSERT INTO log VALUES (?,?,?)", (seq, body, digest))
                self._db.execute("UPDATE tip SET seq=?, digest=? WHERE id=1", (seq, digest))
                self._db.commit()
                state.apply(body)
                state.seq, state.tip = seq, digest
            except BaseException:
                # A failed durable write has unknown commit status. Never
                # continue using an in-memory index after such a failure.
                self._db.close()
                self._closed = True
                raise

    def _batch(self, r):
        _require(_positive(r) and r <= len(self._ledger.rounds), "missing round")
        return self._ledger.rounds[r - 1]

    def views(self, round_no):
        with self._write_lock:
            return {a: json.loads(_dump(v)) for a, v in self._batch(round_no).views.items()}

    def responses(self, round_no):
        with self._write_lock:
            results = self._batch(round_no).results
            return {a: json.loads(_dump(results[a])) for a in sorted(results)}

    def frames(self):
        with self._write_lock:
            return json.loads(_dump([b.frame for b in self._ledger.rounds if b.frame is not None]))

    def summary(self):
        with self._write_lock:
            return json.loads(_dump(self._ledger.summary))

    def collect(
        self, round_no: int, views: dict[int, dict], call, workers=1, *, scripted=False, preflight=None
    ):
        """Return the complete barrier of decisions, in actor order.

        preflight, if supplied, gets one isolated dict of all missing views
        before any new dispatch intent. It may prepare inputs but must never
        invoke generation. Raising stops the barrier and is safe to retry.
        Fully replayed barriers and ambiguous dispatches skip this hook.

        A controller is called with (actor, isolated_view) and must return a
        JSON object, even on a valid transport with invalid player output. Any
        controller exception leaves an unresolved intent. scripted=True batches
        durable writes per barrier for pure scripts only. Never use for models.
        """
        _require(_positive(round_no) and _positive(workers), "invalid round or worker count")
        _require(
            type(views) is dict and all(_actor(a) and type(v) is dict for a, v in views.items()),
            "invalid actor set",
        )
        plan = [[a, views[a]] for a in sorted(views)]
        with self._ops:
            _require(not self._closed, "closed journal")
            if round_no > len(self._ledger.rounds):
                _require(
                    round_no == len(self._ledger.rounds) + 1
                    and (not self._ledger.rounds or self._ledger.rounds[-1].frame is not None)
                    and self._ledger.summary is None,
                    "cannot open this round",
                )
                self._append("plan", round_no, plan)
            else:
                previous = self._batch(round_no).views
                _require(
                    _encode(plan) == _dump([[a, v] for a, v in previous.items()]), "player view changed"
                )
            batch = self._batch(round_no)
            batch.require_certain()
            missing = [a for a in batch.views if a not in batch.results]
            if not missing:
                return self.responses(round_no)
            _require(callable(call) and not self._read_only, "no durable response for replay")
            if preflight is not None:
                preflight({a: json.loads(_dump(batch.views[a])) for a in missing})

            def run(a):
                view = json.loads(_dump(batch.views[a]))
                if not scripted:
                    self._append("send", round_no, [a])
                start = monotonic_ns()
                try:
                    result = call(a, view)
                    elapsed = monotonic_ns() - start
                    _require(type(result) is dict, "controller returned no response envelope")
                    result = json.loads(_encode(result))
                except BaseException as error:
                    self._append("incident", round_no, [a, type(error).__name__])
                    if not isinstance(error, Exception):
                        raise
                    raise UncertainDispatch(
                        f"round {round_no} actor {a} has no durable receipt"
                    ) from error
                row = [a, elapsed, result]
                if not scripted:
                    self._append("receipt", round_no, [row])
                return row

            if scripted:
                self._append("send", round_no, missing)
            if workers == 1 or len(missing) == 1:
                rows = [run(a) for a in missing]
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    rows = list(pool.map(run, missing))
            if scripted:
                self._append("receipt", round_no, rows)
            return self.responses(round_no)

    def commit(self, round_no: int, frame: dict):
        """Publish a whole boundary atomically or check an existing boundary."""
        with self._ops:
            batch = self._batch(round_no)
            batch.require_certain()
            _require(
                type(frame) is dict and batch.views.keys() == batch.results.keys(), "incomplete boundary"
            )
            if batch.frame is None:
                self._append("commit", round_no, frame)
            else:
                _require(
                    _encode(frame, sort=True) == _dump(batch.frame, sort=True),
                    "committed boundary changed",
                )

    def seal(self, summary: dict) -> str:
        with self._ops:
            _require(type(summary) is dict and self._ledger.rounds, "missing summary or rounds")
            if self._ledger.summary is None:
                semantic = self._ledger.semantic_digest(summary)
                self._append("seal", len(self._ledger.rounds), [summary, semantic])
            else:
                _require(
                    _dump(self._ledger.summary, sort=True) == _encode(summary, sort=True),
                    "sealed summary changed",
                )
            return self._ledger.tip.hex()

    def verify(self, expected_digest=None) -> str:
        """Check every event including the seal, optionally against an external root."""
        with self._ops:
            ledger = self._read()
            _require(ledger.summary is not None, "unsealed journal")
            digest = ledger.tip.hex()
            _require(expected_digest is None or expected_digest == digest, "wrong external seal")
            return digest

    def semantic_digest(self) -> str:
        with self._ops:
            _require(self._ledger.summary is not None, "unsealed journal")
            return self._ledger.semantic_digest(self._ledger.summary)
