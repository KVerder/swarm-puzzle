"""Durability, isolation, identity and concurrent worker tests for game evidence."""

import sqlite3
import subprocess
import sys
from pathlib import Path
from threading import Barrier, Event

import pytest

from swarm.v3.journal import Journal, JournalError, UncertainDispatch

PLAN = {"game": "pilot.b00001.m4", "assignment": "a", "controller": {"digest": "c"}}
VIEWS = {1: {"hand": ["p1", "p2"], "messages": []}, 2: {"hand": [], "messages": ["é"]}}
FRAME = {"attached": 2, "reasons": []}
SUMMARY = {"solved": False, "rounds": 1}


def reply(a, view):
    return {"reply": {"work": {"kind": "idle"}}, "raw": f"raw bytes {a}  \r\n", "metrics": {}}


def test_replay_boundaries_on_empty_and_active_rounds(tmp_path):
    path = tmp_path / "directory with ? and #" / "journal.sqlite"
    with Journal(path, PLAN) as db:
        assert path.stat().st_mode & 0o077 == 0
        original = db.collect(1, VIEWS, reply, workers=2)
        db.commit(1, FRAME)
        assert db.collect(2, {}, None) == {}
        db.commit(2, {"attached": 2, "asleep": [1, 2]})
        summary = {**SUMMARY, "rounds": 2}
        seal = db.seal(summary)
        assert db.verify() == db.seal(summary)
        semantic = db.semantic_digest()

    saved = path.read_bytes()
    with Journal(path, PLAN, read_only=True) as replay:
        assert replay.collect(1, VIEWS, None) == replay.responses(1) == original
        replay.commit(1, FRAME)
        assert replay.frames() == [FRAME, {"attached": 2, "asleep": [1, 2]}]
        assert replay.views(1) == VIEWS and replay.views(2) == {}
        assert replay.verify(seal) == replay.seal(summary) == seal
        assert replay.semantic_digest() == semantic
        with pytest.raises(JournalError):
            replay.verify("00" * 32)
        with pytest.raises(JournalError):
            replay.seal({"changed": True})
        with pytest.raises(JournalError):
            replay.commit(1, {"attached": 5})
        with pytest.raises(JournalError):
            replay.collect(3, {}, None)
    with Journal(path, PLAN) as reopened:
        assert reopened.seal(summary) == seal
    assert path.read_bytes() == saved
    assert list(path.parent.iterdir()) == [path]


def test_scripted_reused_mutable_response_is_isolated(tmp_path):
    shared = {}

    def controller(a, _):
        shared["reply"] = a
        return shared

    with Journal(tmp_path / "game", PLAN) as db:
        assert db.collect(1, VIEWS, controller, scripted=True) == {a: {"reply": a} for a in VIEWS}


def test_one_writer_and_identity_of_frozen_request(tmp_path):
    path = tmp_path / "journal"
    with Journal(path, PLAN) as db:
        with pytest.raises(JournalError):
            Journal(path, PLAN)
        db.collect(1, VIEWS, reply)
    for key, value in (("game", "pilot.b00001.m6"), ("controller", {}), ("assignment", "b")):
        with pytest.raises(JournalError, match="manifest"):
            Journal(path, {**PLAN, key: value})
    with Journal(path, PLAN) as db:
        for changed in (
            {1: VIEWS[1]},
            {**VIEWS, 1: {"messages": [], "hand": ["p1", "p2"]}},
            {**VIEWS, 1: {"hand": ["p2", "p1"], "messages": []}},
        ):
            with pytest.raises(JournalError, match="view"):
                db.collect(1, changed, None)
        with pytest.raises(JournalError):
            db.collect(2, VIEWS, None)
        with pytest.raises(JournalError):
            db.verify()
        with pytest.raises(JournalError):
            db.seal(SUMMARY)


@pytest.mark.parametrize("scripted", [False, True])
def test_order_independent_complete_barrier_and_copy_isolation(tmp_path, scripted):
    # All actors see one snapshot, even if a callback mutates its own view.
    views = {2: {"slot": []}, 1: {"slot": []}}
    seal = []
    semantic = []
    for priority in (1, 2):
        both, first = Barrier(2), Event()

        def controller(a, view, both=both, first=first, priority=priority):
            assert view == {"slot": []}
            view["slot"].append(a)
            both.wait(timeout=3)
            if a != priority:
                assert first.wait(timeout=3)
            first.set()
            return dict(reply(a, view), metrics={"latency": priority})

        with Journal(tmp_path / str(priority), PLAN) as db:
            results = db.collect(1, views, controller, 2, scripted=scripted)
            assert list(results) == [1, 2]
            assert db.views(1) == views == {1: {"slot": []}, 2: {"slot": []}}
            db.views(1)[1].clear()
            results[1]["reply"].clear()
            assert db.responses(1)[1]["reply"] == reply(1, {})["reply"]
            db.commit(1, FRAME)
            db.frames()[0].clear()
            seal.append(db.seal(SUMMARY))
            db.summary().clear()
            assert db.summary() == SUMMARY and db.frames() == [FRAME]
            semantic.append(db.semantic_digest())
            assert db.verify() == seal[-1]
    assert seal[0] != seal[1]
    assert semantic[0] == semantic[1]


def test_uncertain_dispatch_is_never_retried(tmp_path):
    path = tmp_path / "game"
    calls = []

    def unreliable(a, v):
        calls.append(a)
        if a == 2:
            raise TimeoutError("local host path should not be logged")
        return {"reply": None, "raw": "malformed model text"}

    with Journal(path, PLAN) as db:
        with pytest.raises(UncertainDispatch):
            db.collect(1, VIEWS, unreliable)
        assert calls == [1, 2]
        with pytest.raises(UncertainDispatch):
            db.commit(1, FRAME)
    with Journal(path, PLAN) as db:
        assert db.responses(1) == {1: {"reply": None, "raw": "malformed model text"}}
        assert db.frames() == [] and db.summary() is None
        with pytest.raises(UncertainDispatch):
            db.collect(1, VIEWS, unreliable)
        assert calls == [1, 2]
    assert b"local host path" not in path.read_bytes()


@pytest.mark.parametrize("stage", ["plan", "preflight", "sent", "first", "all", "commit", "seal"])
def test_recovery_after_abrupt_process_loss(tmp_path, stage):
    # A real os._exit bypasses __exit__, SQLite close and Python buffer cleanup.
    script = """
import os, sys
from swarm.v3.journal import Journal
path, stage = sys.argv[1:]
db = Journal(path, {"game": "g"})
original = db._append

def interrupt(kind, r, value):
    original(kind, r, value)
    if kind == stage or (stage == "first" and kind == "receipt"):
        os._exit(42)
db._append = interrupt

def decide(a, v):
    if stage == "sent":
        os._exit(42)
    return {"reply": a}

def check(missing):
    if stage == "preflight":
        os._exit(42)

db.collect(1, {0: {}, 1: {}}, decide, preflight=check)
if stage == "all":
    os._exit(42)
db.commit(1, {"step": 1})
db.seal({"done": True})
"""
    path = tmp_path / "recovery"
    child = subprocess.run(
        [sys.executable, "-c", script, str(path), stage],
        check=False,
        timeout=20,
        cwd=Path(__file__).resolve().parents[1],
    )
    assert child.returncode == 42
    calls, preflights = [], []

    def preflight(missing):
        preflights.append(list(missing))

    def resume(a, _):
        calls.append(a)
        return {"reply": a}

    with Journal(path, {"game": "g"}) as db:
        if stage == "sent":
            with pytest.raises(UncertainDispatch):
                db.collect(1, {0: {}, 1: {}}, resume, preflight=preflight)
            assert not calls and not preflights
            return
        assert db.frames() == ([{"step": 1}] if stage in {"commit", "seal"} else [])
        results = db.collect(1, {0: {}, 1: {}}, resume, preflight=preflight)
        assert results == {a: {"reply": a} for a in (0, 1)}
        assert calls == {"plan": [0, 1], "preflight": [0, 1], "first": [1]}.get(stage, [])
        assert preflights == ([calls] if calls else [])
        db.commit(1, {"step": 1})
        assert db.seal({"done": True}) == db.verify()


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM log WHERE seq=2",
        "DELETE FROM log WHERE seq=(SELECT max(seq) FROM log)",
        "UPDATE log SET body=x'30' WHERE seq=3",
        "UPDATE log SET digest=zeroblob(32) WHERE seq=4",
        "UPDATE tip SET seq=100",
    ],
)
def test_tamper_is_rejected_on_cold_open(tmp_path, sql):
    path = tmp_path / "game"
    with Journal(path, PLAN) as db:
        db.collect(1, VIEWS, reply)
        db.commit(1, FRAME)
        db.seal(SUMMARY)
    conn = sqlite3.connect(path)
    with conn:
        conn.execute(sql)
    conn.close()
    with pytest.raises(JournalError):
        Journal(path, PLAN, read_only=True)


@pytest.mark.parametrize("value", [float("inf"), float("nan"), {1: "ambiguous"}, (1,), "\udabc"])
def test_malformed_plan_blocks_dispatch(tmp_path, value):
    with Journal(tmp_path / "invalid", PLAN) as db:
        with pytest.raises(JournalError):
            db.collect(1, {1: {"bad": value}}, lambda *_: pytest.fail("must not dispatch"))
        with pytest.raises(JournalError):
            db.collect(1, {True: {}}, reply)
        with pytest.raises(JournalError):
            db.collect(False, {}, reply)
        with pytest.raises(JournalError):
            db.collect(2, {}, None)
        assert db.frames() == []


def test_duplicate_fields_cannot_be_reintroduced_with_a_valid_body_digest(tmp_path):
    # A permissive JSON decoder would silently accept the last value. Even
    # without an independent seal a valid chain may contain no ambiguous JSON.
    from swarm.v3.journal import _link

    path = tmp_path / "game"
    with Journal(path, PLAN):
        pass
    conn = sqlite3.connect(path)
    with conn:
        (body,) = conn.execute("SELECT body FROM log").fetchone()
        body = body.replace(b'"assignment":"a"', b'"assignment":"b","assignment":"a"')
        digest = _link(bytes(32), 1, body)
        conn.execute("UPDATE log SET body=?, digest=?", (body, digest))
        conn.execute("UPDATE tip SET digest=?", (digest,))
    conn.close()
    with pytest.raises(JournalError, match="duplicate"):
        Journal(path, PLAN, read_only=True)


@pytest.mark.parametrize("scripted", [True, False])
def test_preflight_isolated_retryable_and_skipped_on_replay(tmp_path, scripted):
    path = tmp_path / "game"
    events = []

    def check(missing):
        assert missing == VIEWS
        events.append("preflight")
        missing[1]["hand"].clear()
        if len(events) == 1:
            raise ValueError("second prompt too long")

    def call(a, view):
        assert view == VIEWS[a]
        events.append(a)
        return reply(a, view)

    with Journal(path, PLAN) as db:
        with pytest.raises(ValueError, match="second prompt"):
            db.collect(1, VIEWS, call, workers=2, scripted=scripted, preflight=check)
        assert db.responses(1) == {} and db.views(1) == VIEWS
    assert events == ["preflight"]
    with Journal(path, PLAN) as db:
        db.collect(1, VIEWS, call, workers=2, scripted=scripted, preflight=check)
        db.commit(1, FRAME)
        db.collect(2, {}, call, preflight=check)
        db.commit(2, {})
        db.seal({"rounds": 2})
    with Journal(path, PLAN, read_only=True) as db:
        db.collect(1, VIEWS, None, preflight=check)
    assert events[:2] == ["preflight"] * 2
    assert sorted(events[2:]) == [1, 2]
