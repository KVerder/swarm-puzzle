"""Exercise the worker in a separate process with an instrumented completion API."""

import sqlite3
from functools import cache

import pytest

from scripts import v31_durable as durable
from swarm.v3 import model, register, study
from swarm.v3.journal import Journal, UncertainDispatch


class RecordedServer(model.LocalModel):
    """Use real rendering, grammar, accounting and validation around a test reply."""

    def _post(self, path, payload=None):
        if path == "/props":
            return {
                "default_generation_settings": {"n_ctx": 32768, "params": {}},
                "chat_template": "test-template", "model_path": str(self.weights),
                "total_slots": 1, "build_info": "test", "model_alias": "test",
                "model_ftype": "test",
            }
        if path == "/apply-template":
            return {"prompt": payload["messages"][0]["content"]}
        if path == "/tokenize":
            return {"tokens": [5, 6, 7]}
        assert path == "/completion"
        with self.server.with_name("calls").open("a") as stream:
            print(payload["seed"], file=stream)
        if self.server.with_name("timeout").exists():
            raise TimeoutError("generation failed")
        return {
            "generation_settings": {**payload, "grammar": "test"},
            "content": '{"work":{"kind":"idle"},"packet":{"kind":"none"}}',
            "stop_type": "eos", "stop": True, "model": "test", "truncated": False,
            "tokens_evaluated": 3, "tokens_predicted": 14,
        }


@pytest.fixture(scope="module")
def generate():
    return cache(register.generate)


@pytest.fixture
def case(tmp_path, monkeypatch, generate):
    monkeypatch.setattr(register, "generate", generate)
    weights, server = tmp_path / "weights", tmp_path / "server"
    weights.write_bytes(b"test weights")
    server.write_bytes(b"server")
    native = RecordedServer("http://127.0.0.1:1111", weights, server)
    path = tmp_path / "game"
    expected = register.prepare(path, model=native, controller="model", size=9, horizon=1, seed=64)
    return path, expected, native, [0, 1]


def _interrupt(case, monkeypatch):
    original = Journal._append

    def stop(self, kind, step, data):
        if kind == "receipt":
            raise InterruptedError("lost coordinator")
        original(self, kind, step, data)

    with monkeypatch.context() as patch:
        patch.setattr(Journal, "_append", stop)
        with pytest.raises(InterruptedError):
            durable.run_batch(*case)
    assert len((case[0].parent / "calls").read_text().splitlines()) == 1


def test_recover_matches_ordinary_game_and_preserves_simultaneous_barrier(case, monkeypatch):
    path, expected, native, batch = case
    _interrupt(case, monkeypatch)
    assert study.collect(path, verify=True, expected=expected)["missing"]
    result = durable.run_batch(*case)
    assert result["recovered"] == ["000000-tiny"]
    replay = study.collect(path, verify=True, expected=expected, redraw=True)
    assert not replay["missing"] and replay["rows"][0]["decisions"] == 2
    assert result["seals"][0]["seal"] == replay["rows"][0]["seal"]
    repeated = durable.run_batch(*case)
    assert not repeated["recovered"] and repeated["seals"] == result["seals"]
    calls = (path.parent / "calls").read_text().splitlines()
    assert len(set(calls)) == len(calls) == 2
    other = path.parent / "direct"
    assert register.prepare(other, model=native, controller="model", size=9, horizon=1, seed=64) == expected
    direct = study.collect(other, verify=False, model=native, expected=expected)
    assert replay["rows"][0]["semantic"] == direct["rows"][0]["semantic"]


@pytest.mark.parametrize("field", ["request", "seal", "elapsed", "missing"])
def test_wrong_or_missing_worker_evidence_cannot_resume(case, monkeypatch, field):
    path = case[0]
    _interrupt(case, monkeypatch)
    db = next((path / "worker").glob("*.sqlite"))
    if field == "missing":
        db.unlink()
    else:
        with sqlite3.connect(db) as sql:
            sql.execute(f"UPDATE replies SET {field}='corrupt'")
        sql.close()
    with pytest.raises(UncertainDispatch):
        durable.run_batch(*case)
    assert len((path.parent / "calls").read_text().splitlines()) == 1


def test_unknown_generation_is_never_retried(case):
    path = case[0]
    timeout = path.parent / "timeout"
    timeout.touch()
    with pytest.raises(UncertainDispatch):
        durable.run_batch(*case)
    timeout.unlink()
    with pytest.raises(UncertainDispatch, match="no durable reply"):
        durable.run_batch(*case)
    assert len((path.parent / "calls").read_text().splitlines()) == 1
    assert study.collect(path, verify=True, expected=case[1])["missing"]


def test_duplicate_claim_blocks_generation_after_journal_rollback(case, monkeypatch):
    path = case[0]
    _interrupt(case, monkeypatch)
    db = next(path.glob("*.sqlite"))
    # Simulate restoring a valid older journal from before the dispatch.
    with sqlite3.connect(db) as sql:
        sql.execute("DELETE FROM log WHERE seq > 1")
        sql.execute("UPDATE tip SET seq=1,digest=(SELECT digest FROM log WHERE seq=1)")
    sql.close()
    with pytest.raises(UncertainDispatch) as error:
        durable.run_batch(*case)
    assert "claimed" in str(error.value.__cause__)
    assert len((path.parent / "calls").read_text().splitlines()) == 1


def test_wrong_manifest_fails_before_generation(case):
    path, _, native, batch = case
    with pytest.raises(ValueError, match="commitment"):
        durable.run_batch(path, "wrong", native, batch)
    native.identity["alias"] = "changed"
    with pytest.raises(ValueError, match="registered model"):
        durable.run_batch(*case)
    assert not (path.parent / "calls").exists()


def test_demo_disconnect_leaves_worker_free_to_finish(case):
    from scripts.v31_disconnect import demonstrate

    path, _, native, _ = case
    result = demonstrate(path.parent / "disconnect", native)
    assert result["decisions"] == result["saved_after_restart"] == 2
    assert result["recovered"] == result["saved_before_restart"] == 1
    assert len((path.parent / "calls").read_text().splitlines()) == 2
    with pytest.raises(FileExistsError):
        demonstrate(path, native)
