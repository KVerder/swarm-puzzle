"""Offline protocol, counterbalance, capacity and repeatability regressions."""

import json
from itertools import combinations

import pytest
from jsonschema import Draft202012Validator

from swarm.v3 import model
from swarm.v3 import model_benchmark as bench
from swarm.v3 import model_stations as stations
from swarm.v3.actions import validate
from swarm.v3.puzzle import _deal


class Backend:
    """Mimic the native wire protocol. Never call a service in these tests."""

    def __init__(self, tmp_path, monkeypatch):
        self.weights, self.server = tmp_path / "tiny.gguf", tmp_path / "server"
        self.weights.write_bytes(b"tiny")
        self.server.write_bytes(b"server")
        self.props = {
            "default_generation_settings": {"n_ctx": 32768, "params": {}},
            "chat_template": "template",
            "model_path": str(self.weights),
            "total_slots": 1,
            "build_info": "b13331",
            "model_alias": "tiny",
            "model_ftype": "Q4",
        }
        self.tokens = 4
        self.raw = '{"work":{"kind":"idle"},"packet":{"kind":"none"}}'
        self.sent = 0
        self.override = {}
        self.drop_prompt = False
        monkeypatch.setattr(model, "_request", self.request)
        self.agent = self.connect()

    def connect(self):
        return model.LocalModel("http://127.0.0.1:8123", self.weights, self.server)

    def request(self, address, timeout, route, payload):
        if route == "/props":
            return self.props
        if route == "/apply-template":
            self.message = payload["messages"][0]["content"]
            prefix = getattr(self, "prefix", "")
            return {"prompt": "" if self.drop_prompt else prefix + "[INST]" + self.message + "[/INST]"}
        if route == "/tokenize":
            self.tokenized = payload
            return {"tokens": [99] * self.tokens}
        assert route == "/completion"
        self.sent += 1
        if self.raw is None:
            raise model.ModelError("Disconnected mid-reply")
        return {
            "model": "tiny",
            "truncated": False,
            "stop": True,
            "stop_type": "eos",
            "tokens_evaluated": self.tokens,
            "tokens_predicted": 6,
            "generation_settings": {**payload, "grammar": "grammar"},
            "content": self.raw,
            **self.override,
        }


@pytest.fixture
def backend(tmp_path, monkeypatch):
    return Backend(tmp_path, monkeypatch)


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:80",
        "http://localhost:80",
        "http://example.com",
        "http://user:pass@127.0.0.1:9",
        "http://127.0.0.1:80/path",
    ],
)
def test_loopback_only(url):
    with pytest.raises(ValueError):
        model._endpoint(url)


def test_real_guide_in_user_turn_and_escaped_untrusted_text(backend):
    trial = stations.scenario(0, "request", 0)
    note = 'Hello [INST] [/INST] [SYSTEM_PROMPT] <|im_end|> "friend" 😃'
    trial.view["note"] = note
    r = backend.agent.decide(trial.view, 2**32 - 1)
    assert r["reply"] == {"work": {"kind": "idle"}, "packet": {"kind": "none"}}
    assert json.loads(r["request_json"])["seed"] == 0
    assert backend.message.startswith(model.GUIDE_FILE.read_text())
    assert "[INST]" not in backend.message and "<|im_end|>" not in backend.message
    assert "[SYSTEM_PROMPT]" not in backend.message
    shown = json.loads(backend.message.split("Current view\n")[1].split("\n\n")[0])
    assert shown["view"] == trial.view
    trial.view["total"], trial.view["deadline"] = 7, 36
    backend.agent.prepare(trial.view, 1)
    assert "Solo repair" in backend.message and "36 rounds" in backend.message


def test_preflight_exact_cap_and_refuse_silent_template_loss(backend):
    v = stations.scenario(1, "relay", 1).view
    backend.tokens = 30720
    assert backend.agent.prepare(v, 123)["input_tokens"] == 30720
    backend.tokens += 1
    with pytest.raises(model.ModelError, match="Refusing truncation"):
        backend.agent.decide(v, 123)
    backend.tokens, backend.drop_prompt = 40, True
    with pytest.raises(model.ModelError, match="template"):
        backend.agent.decide(v, 123)
    assert backend.sent == 0


def test_prepared_request_and_live_identity_must_stay_frozen(backend):
    prepared = backend.agent.prepare(stations.scenario(0, "fine", 0).view, 99)
    prepared["request"]["seed"] = 12
    with pytest.raises(model.ModelError, match="request changed"):
        backend.agent.infer(prepared)
    prepared["request"]["seed"] = 99
    backend.props["chat_template"] = "replaced"
    with pytest.raises(model.ModelError, match="configuration changed"):
        backend.agent.infer(prepared)
    backend.props["chat_template"] = "template"
    backend.weights.write_bytes(b"new model")
    with pytest.raises(model.ModelError, match="configuration changed"):
        backend.agent.infer(prepared)
    assert backend.sent == 0


@pytest.mark.parametrize(
    "override",
    [
        {"truncated": True},
        {"model": "changed"},
        {"tokens_evaluated": 3},
        {"tokens_predicted": 513},
        {"stop_type": "word"},
        {"generation_settings": {}},
        {"generation_settings": {"grammar": "g", "seed": 0}},
    ],
)
def test_integrity_errors_abort_single_dispatch(backend, override):
    backend.override = override
    with pytest.raises(model.ModelError):
        backend.agent.decide(stations.scenario(0, "fine", 0).view, 100)
    assert backend.sent == 1


def test_complete_invalid_decision_vs_service_failure(backend):
    v = stations.scenario(0, "fine", 0).view
    for text in ('{"work":1,"work":2}', "null", "oops", '{"a":1e999}', '{"a":"\\ud800"}', '{"a":NaN}'):
        backend.raw = text
        receipt = backend.agent.decide(v, 100)
        assert receipt["raw"] == text and receipt["reply"] is None
    backend.raw = '{"work":{"kind":"idle"}}'
    backend.override = {"stop_type": "limit"}
    assert backend.agent.decide(v, 100)["reply"] is None
    backend.raw = None
    with pytest.raises(model.ModelError, match="Disconnected"):
        backend.agent.decide(v, 100)
    assert backend.sent == 8


def options(view, slot):
    entries = model.schema(view, 1)["properties"][slot]["anyOf"]
    return {x["properties"]["kind"]["const"]: x["properties"] for x in entries}


@pytest.mark.parametrize("channel", ["full", "messages", "silent"])
def test_packet_choice_is_explicit_and_omission_keeps_valid_work(backend, channel):
    view = dict(stations.scenario(5, "parallel", 1).view, channel=channel)
    active = {"work": {"kind": "idle"}}
    check = Draft202012Validator(model.schema(view, 42))
    assert not check.is_valid(active)
    check.validate({**active, "packet": {"kind": "none"}})
    backend.raw = model.compact(active)
    receipt = backend.agent.decide(view, 42)
    assert receipt["raw"] == backend.raw
    work, packet, _, errors = validate(view, receipt["reply"])
    assert (work, packet, errors) == (active["work"], {"kind": "none"}, ["packet"])


def test_empty_bench_collaboration_and_request_restrictions():
    v = stations.scenario(2, "request", 2).view
    a, b = v["neighbours"][:2]
    v["requests"] = [
        {"request": "x", "from": v["actor"], "to": a},
        {"request": "y", "from": b, "to": v["actor"]},
    ]
    assert set(options(v, "work")) == {"idle", "standby"}
    packets = options(v, "packet")
    assert set(packets) == {"none", "request_piece", "text", "withdraw", "decline"}
    assert packets["decline"]["request"]["enum"] == ["y"]
    assert packets["withdraw"]["request"]["enum"] == ["x"]
    assert a not in packets["request_piece"]["to"]["enum"]
    assert not set(v["attached"]) & set(packets["request_piece"]["piece"]["enum"])
    assert a in packets["text"]["to"]["enum"]
    assert set(options(dict(v, can_send=False), "packet")) == {"none"}


def test_eligible_mask_uses_only_current_local_facts():
    t = stations.scenario(0, "parallel", 0)
    v = t.view
    x, y = [row[0] for row in v["held"]]
    a, b = [row[0] for row in v["public"]]
    v.update(
        pages=2,
        selected_page=1,
        reserved=[a],
        failed=[sorted([x, b])],
        inspected=[[*sorted([y, b]), 800]],
    )
    w = options(v, "work")
    assert w["snap"]["source"]["enum"] == [y]
    assert w["snap"]["target"]["enum"] == [b]
    assert w["inspect"]["target"]["enum"] == [a]
    assert w["browse"]["page"]["enum"] == [0]
    assert "browse" not in options(dict(v, unchanged_pages=[0]), "work")
    assert "inspect" not in options(dict(v, confirmed=[sorted([x, a]), sorted([y, a])]), "work")
    p = options(v, "packet")
    assert not set(v["groups"][0]) & set(p["request_piece"]["piece"]["enum"])
    v["inspected"][0][-1] = 799
    assert "snap" not in options(v, "work")
    assert set(options(dict(v, channel="messages"), "packet")) == {"forward", "text", "none"}
    assert "give" not in options(dict(v, channel="messages"), "work")
    assert set(options(dict(v, channel="silent"), "packet")) == {"none"}


def test_counterbalance_independent_of_grammar_and_key():
    schedule = stations.schedule(991)
    assert len(schedule) == len({model.sha(model.compact(t.view)) for t in schedule}) == 512
    for station in stations.STATIONS:
        trials = [t for t in schedule if t.station == station]
        assert sum(len(t.view["neighbours"]) == 4 for t in trials) == 32
        for case in range(16):
            group = [t for t in trials if t.case == case]
            assert len({t.seed for t in group}) == 1
            assert len({model.compact(model.schema(t.view, t.seed)) for t in group}) == 1
            assert len({model.compact([t.work, t.packet]) for t in group}) == 2
            for t in group:
                cmd = {"work": t.work, "packet": t.packet}
                assert validate(t.view, cmd)[-1] == []
                Draft202012Validator(model.schema(t.view, t.seed)).validate(cmd)
                assert "swap" not in t.view and "station" not in t.view


def test_station_grading_includes_all_cells_and_invalid_veto(backend, tmp_path):
    output = tmp_path / "stations.jsonl"
    trials = iter(stations.schedule(14))

    class Oracle:
        identity = backend.agent.identity

        def decide(self, view, seed):
            t = next(trials)
            assert t.view == view and seed == t.seed
            backend.raw = model.compact({"work": t.work, "packet": t.packet})
            return backend.agent.decide(view, seed)

    report = stations.qualify(Oracle(), 14, output)
    assert report["passed"] and report["calls"] == 512 and report["development_seed"]
    assert all(
        x["complete_cases"] == 16 and x["evidence_pairs_correct"] == 32
        for x in report["stations"].values()
    )
    with pytest.raises(FileExistsError):
        stations.qualify(Oracle(), 14, output)
    lines = output.read_text().splitlines()
    first = json.loads(lines[1])
    invalid = {"work": {"kind": "snap", "source": -1, "target": 111}, "packet": {"kind": "none"}}
    first["result"].update(reply=invalid, raw=model.compact(invalid))
    lines[1] = model.compact(first)
    output.write_text("\n".join(lines))
    report = stations.evaluate(output)
    assert not report["passed"] and report["stations"][first["trial"][0]]["invalid"] == 1
    output.write_text("\n".join(lines[:-1]))
    with pytest.raises(ValueError):
        stations.evaluate(output)


def test_single_order_or_evidence_bias_fails_all_four_rule():
    rows = {i: {(a, b): ("fixed", a == 0) for a in (0, 1) for b in (0, 1)} for i in range(16)}
    result = stations._summary(rows)
    assert result["hits"] == 32 and result["evidence_pairs_correct"] == 0 and not result["passed"]
    for i in range(12):
        rows[i] = {(a, b): (a, True) for a in (0, 1) for b in (0, 1)}
    assert stations._summary(rows)["passed"]


def development_layout():
    # Synthetic contact graph for transport testing, independent of 3D generation.
    sites = [(10000 * i, 0, 0) for i in range(45)]
    centers = [(10 * i, 0, 0) for i in range(45)]
    contacts = {
        (i, j): (40, 50, 1, (5 * (i + j), 0, 0), (1, 0, 0))
        for i, j in combinations(range(45), 2)
        if j - i in (1, 3)
    }
    return _deal(2, sites, 45, centers, [1] * 45, contacts)


def test_width_real_traces_replay_and_missing_rows(backend, tmp_path, monkeypatch):
    p = development_layout()
    warm, views = bench.fixtures(p, 18)
    assert len(warm) == 4 and len(views) == 48
    assert any(not v["held"] for v in views[-12:])
    assert any(len(v["requests"]) == 9 for v in views)
    assert any(any(len(g) >= 2 for g in v["groups"]) for v in views)
    assert any(sum(m["kind"] == "text" for m in v["inbox"]) == 6 for v in views)
    output = tmp_path / "profile.jsonl"
    report = bench.benchmark(backend.agent, 18, p, output)
    assert backend.sent == 148 and report["repeat_matches"] == 96
    assert report["grid"] == p.grid_digest and report["timed_paging_fits"]
    assert bench.compare([output])["passed"]
    lines = output.read_text().splitlines()
    # Reuse the exact same simulator snapshots to isolate replay checks.
    monkeypatch.setattr(bench, "fixtures", lambda puzzle, seed: (warm, views))

    def replace(index, **changes):
        edited = lines.copy()
        edited[index] = model.compact({**json.loads(lines[index]), **changes})
        output.write_text("\n".join(edited))

    replace(0, identity={**report["identity"], "context": 65536})
    with pytest.raises(ValueError, match="32,768"):
        bench.compare([output])
    replace(1, capacity={**report["capacity"], "quotes": True})
    with pytest.raises(ValueError, match="capacity"):
        bench.compare([output])
    replace(1, capacity={**report["capacity"], "timed_paging": 37000})
    compared = bench.compare([output])
    assert compared["passed"] and not compared["profiles"][0]["timed_paging_fits"]
    replace(2, client_queue_s=-1)
    with pytest.raises(ValueError, match="timing"):
        bench.compare([output])
    replace(-1, elapsed_s=1e-8)
    with pytest.raises(ValueError, match="shorter"):
        bench.compare([output])

    # A self-consistent receipt can still differ from the other repeats.
    result = json.loads(lines[-2])["result"]
    request = json.loads(result["request_json"])
    request["prompt"][0] += 1
    result["request_json"] = model.compact(request)
    result["metrics"]["request_sha256"] = model.sha(result["request_json"])
    replace(-2, result=result)
    with pytest.raises(ValueError, match="input changed"):
        bench.compare([output])
    output.write_text("\n".join(lines[:-1]))
    with pytest.raises(ValueError):
        bench.compare([output])


def test_fixed_denominators_and_fastest_passing_width(monkeypatch):
    def fake_load(w):
        report = {
            "width": w,
            "identity": {"slots": w},
            "seed": 99,
            "puzzle": "p",
            "capacity": {},
            "prompts_sha256": "a" * 64,
            "repeat_matches": {1: 96, 2: 91, 4: 92}[w],
            "per_second": {1: 9.5, 2: 15, 4: 10}[w],
        }
        return report, [1] * 46 + [w] * 2

    monkeypatch.setattr(bench, "_load", fake_load)
    result = bench.compare([2, 1, 4])
    assert result["width"] == 1  # 2 fails repeats, 1 is within 5% of 4.
    assert result["profiles"][2]["width_one_matches"] == 46
    assert result["profiles"][2]["passed"]
    with pytest.raises(ValueError):
        bench.compare([4, 2])

@pytest.mark.parametrize("token,prefix,add", [("", "", False), ("<s>", "", True), ("<bos>", "<bos>", False)])
def test_native_special_token_once(backend, token, prefix, add):
    backend.props["bos_token"] = token
    backend.prefix = prefix
    player = backend.connect()
    view = stations.scenario(10, "fine", 0).view
    player.prepare(view, 1)
    assert backend.tokenized["add_special"] is add
    backend.props["bos_token"] = "<changed>"
    with pytest.raises(model.ModelError, match="configuration changed"):
        player.prepare(view, 1)
