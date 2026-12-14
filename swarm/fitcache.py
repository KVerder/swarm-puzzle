"""Persistent, process-safe cache of face matches for one puzzle (SQLite, WAL mode).

Noise-free match results (relative pose, residual, seam colour difference, area ratio) are a
pure function of the puzzle geometry and the fit code, so they can be shared by every run on
the same puzzle; per-agent noise is added on top by the engine. Keys are *directional*
(a, fa, b, fb) exactly as the engine asks for them, so a cached run is bit-identical to an
uncached one (tests/test_fitcache.py).

The cache stamps itself with a fingerprint of the puzzle file and of the fit code
(fit.py + geometry.py); on mismatch it is wiped.
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import numpy as np

from .fit import Match

_CODE_FILES = ("fit.py", "geometry.py")


def code_fingerprint() -> str:
    h = hashlib.sha256()
    here = Path(__file__).resolve().parent
    for f in _CODE_FILES:
        h.update((here / f).read_bytes())
    return h.hexdigest()


def puzzle_fingerprint(puzzle_dir: str | Path) -> str:
    h = hashlib.sha256()
    d = Path(puzzle_dir)
    for f in ("puzzle.npz", "puzzle.json"):
        h.update((d / f).read_bytes())
    return h.hexdigest()


class BoundaryCache:
    """One bounded, in-memory cache per sequential study pass.

    Bind only after verification of both the public and private files. Neither
    viewer noise nor exact match verdicts are cached. Never persist to disk.
    """

    def __init__(self, capacity=32768):
        if capacity < 1:
            raise ValueError("cache capacity must be positive")
        self.capacity = capacity
        self.fingerprint = None
        self.scores = {}
        self.version = code_fingerprint()
        self.hits = self.misses = 0

    def bind(self, manifest):
        private = manifest["private_hashes"]
        key = (manifest["digest"], private["puzzle.json"], private["puzzle.npz"], self.version)
        if key != self.fingerprint:
            self.scores.clear()
            self.fingerprint = key

    def get(self, pair, compute, faces, geometry):
        if self.fingerprint is None:
            raise ValueError("bind a verified fixture first")
        if pair in self.scores:
            self.hits += 1
            return self.scores[pair]
        self.misses += 1
        value = compute(faces, geometry, *pair)
        if len(self.scores) == self.capacity:
            # Reset instead of carrying a full cache across long sweeps.
            self.scores.clear()
        self.scores[pair] = value
        return value


class FitCache:
    def __init__(self, path: str | Path, puzzle_fp: str, flush_every: int = 200):
        self.path = Path(path)
        self.flush_every = flush_every
        self.con = sqlite3.connect(self.path, timeout=60)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        self.con.execute("CREATE TABLE IF NOT EXISTS m (a INT, fa INT, b INT, fb INT, rms REAL, tex REAL,"
                         " ar REAL, pose BLOB, PRIMARY KEY (a, fa, b, fb))")
        fp = f"{puzzle_fp}|{code_fingerprint()}"
        row = self.con.execute("SELECT v FROM meta WHERE k='fp'").fetchone()
        if row is None or row[0] != fp:
            self.con.execute("DELETE FROM m")
            self.con.execute("INSERT OR REPLACE INTO meta VALUES ('fp', ?)", (fp,))
            self.wiped = row is not None
        else:
            self.wiped = False
        self.con.commit()
        self._pending: list[tuple] = []
        self.hits = self.misses = 0

    @classmethod
    def for_puzzle_dir(cls, puzzle_dir: str | Path) -> "FitCache":
        return cls(Path(puzzle_dir) / "fitcache.sqlite", puzzle_fingerprint(puzzle_dir))

    def get(self, key: tuple[int, int, int, int]) -> Match | None:
        row = self.con.execute("SELECT rms, tex, ar, pose FROM m WHERE a=? AND fa=? AND b=? AND fb=?",
                               key).fetchone()
        if row is None:
            self.misses += 1
            return None
        self.hits += 1
        rms, tex, ar, pose = row
        return Match(np.frombuffer(pose, dtype=np.float64).reshape(4, 4).copy(), rms,
                     None if tex is None else tex, ar)

    def put(self, key: tuple[int, int, int, int], m: Match) -> None:
        self._pending.append((*key, m.geo_rms, m.tex_diff, m.area_ratio,
                              np.ascontiguousarray(m.rel_pose, dtype=np.float64).tobytes()))
        if len(self._pending) >= self.flush_every:
            self.flush()

    def flush(self) -> None:
        if self._pending:
            self.con.executemany("INSERT OR IGNORE INTO m VALUES (?,?,?,?,?,?,?,?)", self._pending)
            self.con.commit()
            self._pending.clear()

    def size(self) -> int:
        return self.con.execute("SELECT COUNT(*) FROM m").fetchone()[0]

    def close(self) -> None:
        self.flush()
        self.con.close()
