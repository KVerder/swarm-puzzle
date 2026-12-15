"""Offline capacity, scheduling and width-selection checks."""

from types import SimpleNamespace

import networkx as nx
import pytest

from swarm.v3 import model
from swarm.v3 import model_benchmark as bench
from swarm.v3.engine import Game, settings
from swarm.v3.puzzle import _deal


def test_late_sample_keeps_a_single_empty_bench(monkeypatch):
    views = {i: {"actor": i, "public": [], "held": [] if i == 13 else [[0]]} for i in range(14)}
    game = SimpleNamespace(total=42, placed=41, views=lambda: views)
    monkeypatch.setattr(bench, "_step", lambda game, orders: None)
    sample = bench._late(game)
    assert len({v["actor"] for v in sample}) == 12
    assert sum(not v["held"] for v in sample) == 1


def test_six_neighbours_fill_timed_mailbox_during_inspection():
    sites = [(10000 * i, 0, 0) for i in range(45)]
    centers = [(10 * i, 0, 0) for i in range(45)]
    contacts = {(i, i + 1): (40, 50, 1, (10 * i + 5, 0, 0), (1, 0, 0)) for i in range(44)}
    puzzle = _deal(2, sites, 45, centers, [1] * 45, contacts)
    graph = nx.random_regular_graph(6, 14, seed=3)
    game = Game(puzzle, graph, settings(4, clock="seconds", horizon=120))
    view = game.views()[0]
    packet = {"kind": "text", "to": 0, "text": "X" * 200}
    traffic = {i: {"work": {"kind": "idle"}, "packet": packet} for i in view["neighbours"]}
    # Select a full page before running an inspection across two packet ticks.
    bench._step(game, traffic)
    bench._step(game, traffic)
    bench._step(game, {**traffic, 0: {"work": {"kind": "browse", "page": 0}}})
    inspection = {"kind": "inspect", "source": view["held"][0][0], "target": view["public"][0][0]}
    replies = {a: traffic.get(a, {"work": {"kind": "idle"}}) for a in game.views()}
    game.advance({**replies, 0: {"work": inspection, "note": "\n"}})
    bench._step(game, traffic)
    bench._step(game, traffic)
    result = game.views()[0]
    assert len(result["history"]) == len(result["inbox"]) == 8
    assert len({m["from"] for m in result["inbox"] if m["kind"] == "text"}) == 6
    assert result["inbox"][-1]["kind"] == "inspect"
    archive = result["inbox_archive"]
    assert archive["count"] == 6
    assert archive["invalid"]["reasons"].keys() == {"note"}
    assert (archive["first_page"], archive["first_offset"], archive["last_page"]) == (2, 4, 3)


def test_synthetic_timed_probe_records_overflow_without_hiding_transport_failure():
    class Probe:
        check_capacity = model.LocalModel.check_capacity

        def __init__(self):
            self.identity = self.profile = {"context": 32768}
            self.error = model.InputTooLong(42000, 30720)

        def prepare(self, view, seed):
            if view["clock"] == "rounds":
                return {"input_tokens": 30720}
            assert view["deadline"] == 120 and len(view["confirmed"]) == 42
            assert len(view["failed"]) == 171 and len(view["inspected"]) == 999
            for field in ("inbox", "history"):
                assert len(view[field]) == 8
                assert all(len(m["text"]) == 200 for m in view[field])
            invalid = view["inbox_archive"]["invalid"]
            assert set(invalid["reasons"]) == set(invalid["slots"]) == {"work", "packet", "note"}
            raise self.error

    probe = Probe()
    assert bench.capacity(probe)["timed_paging"] == 42000
    probe.error = model.ModelError("transport failed")
    with pytest.raises(model.ModelError, match="transport"):
        bench.capacity(probe)
    probe.identity = {"context": 32768.0}
    with pytest.raises(model.ModelError, match="32,768"):
        bench.capacity(probe)


@pytest.mark.parametrize("value", [True, 0, -1, 1.0, 30721])
def test_primary_probes_must_all_fit(value):
    report = dict.fromkeys(bench.ROUND_PROBES, 30720)
    report.update(timed_paging=36000, unicode=value)
    with pytest.raises(ValueError, match="capacity"):
        bench._check_capacity_report(report)


@pytest.mark.parametrize(
    "queue,duration,completion",
    [(False, 1, 1), (-1, 1, 1), (0, True, 1), (0, 1, 2), (0, 0, 0), (0, 1, 1e-300), (0, 1, "1")],
)
def test_bad_call_timing(queue, duration, completion):
    row = {
        "result": {"metrics": {"elapsed_s": completion}},
        "client_queue_s": queue,
        "inference_s": duration,
    }
    with pytest.raises(ValueError, match="timing"):
        bench._call_timing(row)


def test_pass_accounting_validates_queue_preflight_width_and_optional_rss():
    end = {"turn": 1, "elapsed_s": 6, "preflight_s": 1, "peak_rss_kib": None}
    calls = [(0, 3), (1, 4)]
    bench._check_pass(end, 1, 2, calls)
    with pytest.raises(ValueError, match="shorter"):
        bench._check_pass(end, 1, 1, calls)
    with pytest.raises(ValueError, match="shorter"):
        bench._check_pass(dict(end, preflight_s=2), 1, 2, calls)
    for field, value in (
        ("turn", True),
        ("elapsed_s", 1e-300),
        ("preflight_s", 0),
        ("peak_rss_kib", False),
    ):
        with pytest.raises(ValueError, match="record"):
            bench._check_pass({**end, field: value}, 1, 2, calls)


def test_unstable_reference_blocks_every_width_and_different_inputs_fail(monkeypatch):
    reports = {
        w: {
            "width": w,
            "identity": {"slots": w, "host": ["test"]},
            "seed": 123,
            "puzzle": "fixture",
            "capacity": {},
            "prompts_sha256": "0" * 64,
            "repeat_matches": 91 if w == 1 else 96,
            "per_second": w,
        }
        for w in (1, 2, 4)
    }
    monkeypatch.setattr(bench, "_load", lambda w: (reports[w], [1] * 48))
    group = bench.compare([2, 4, 1])
    assert not group["passed"] and not group["stable_reference"]
    assert group["width"] is group["identity"] is None
    assert all(not report["passed"] for report in group["profiles"])
    reports[1]["repeat_matches"] = 92
    assert bench.compare([1, 2, 4])["width"] == 4
    reports[4]["identity"]["host"] = ["another"]
    with pytest.raises(ValueError, match="differ"):
        bench.compare([1, 4])
    reports[2]["prompts_sha256"] = "1" * 64
    with pytest.raises(ValueError, match="differ"):
        bench.compare([1, 2])
