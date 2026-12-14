import pytest
from swarm.experiment import Experiment
from scripts.logical_pilot import fit_reading
from scripts.workbench import Workbench
from swarm.assembly_protocol import rules_for


def test_preview_realizes_requested_parameters_and_endpoints():
    a = Experiment(agents=20, graph="watts_strogatz", density=.21, randomness=0)
    b = Experiment(agents=20, graph="watts_strogatz", density=.21, randomness=1)
    assert len(a.preview()["edges"]) == len(b.preview()["edges"]) == 40
    assert a.preview()["edges"] != b.preview()["edges"]
    assert b.preview() == b.preview()
    assert len(Experiment(agents=5, graph="random_edges", density=.6).preview()["edges"]) == 6
    assert Experiment(agents=1, graph="ring").preview()["edges"] == []
    for v in (float("nan"), -1, 1.1):
        with pytest.raises(ValueError): Experiment(fit_noise=v)


def test_noise_setting_changes_comparison_and_prompt_but_never_the_verifier():
    readings = [fit_reading({}, 1, 0, "1.0","0.1",clean=.5,noise_bound=b)[1] for b in (0,.25)]
    assert readings[0] == .5 and readings[1] != .5 and abs(readings[1]-.5)<=.25
    obs=dict(single_attempt=True, fit_noise=.25, group_size=2, inventory_reports={})
    rules=rules_for(obs)
    assert 'by up to 0.25' in rules and 'exact' in rules and '10 fresh vases' not in rules


def test_web_run_saves_the_config_consumed_by_runner(tmp_path,monkeypatch):
    import json
    from dataclasses import asdict
    invocations=[]
    class Job:
        def __init__(self, argv, **kwargs): invocations.append(argv)
        def poll(self): return None
    monkeypatch.setattr("scripts.workbench.subprocess.Popen",Job)
    app=Workbench(tmp_path/"fixtures",tmp_path/"private",tmp_path/"output")
    config=Experiment(agents=2, graph="complete")
    assert app.start(config)["status"]=="running"
    from pathlib import Path
    assert json.loads(Path(invocations[0][-1]).read_text())==asdict(config)
    assert invocations[0][-4:] == [str(app.fixtures),str(app.private),str(app.folder),invocations[0][-1]]
    with pytest.raises(ValueError):app.start(config)


def test_five_game_solo_manual_is_the_model_facing_contract():
    from pathlib import Path
    from swarm.assembly_protocol import solo_manual

    manual = (Path(__file__).resolve().parents[1] / "agents/solo/README.md").read_text()
    assert rules_for({"solo_diagnostic": True, "solo_manual_revision": 4}) == manual
    assert solo_manual() == manual
    assert "Game 5 determines your score" in manual
    assert "same pair returns the same reading" in manual
    assert "single attempt is scored" in rules_for({"solo_diagnostic": True})


def test_solo_instructions_distinguish_exact_rejection_from_command_cancellation():
    from swarm.assembly_protocol import solo_manual
    once = rules_for({"solo_diagnostic": True, "inspection_action": "inspect_edges",
                      "cost_quote_revision": 1, "solo_guidance_revision": 4})
    for text in (once, solo_manual(4)):
        assert "Both edges on the bench" in text and "join(source, target)" in text
        assert "permanently rules out that exact pair of faces" in text
        assert "rejection before testing gives no verdict" in text
    assert "Choose the exact test" not in solo_manual(3)


def test_puzzle_and_network_seed_are_independent():
    from dataclasses import replace

    base = Experiment(agents=12, graph="random_edges", density=0.4, seed=11, puzzle_seed=0)
    assert replace(base, puzzle_seed=4294967295).preview()["edges"] == base.preview()["edges"]
    assert replace(base, seed=12).preview()["edges"] != base.preview()["edges"]
    for invalid in (-1, 0.5, True, 2**32):
        with pytest.raises(ValueError, match="puzzle_seed"):
            replace(base, puzzle_seed=invalid)


def test_managed_seed_cache_publishes_only_complete_bundles(tmp_path, monkeypatch):
    from scripts import workbench_fixtures as fixtures

    attempts = []
    def prepare(public, private, seed_base, count, **options):
        attempts.append((seed_base, count, options))
        private.mkdir(parents=True)
        if len(attempts) == 1:
            raise ValueError("incomplete fracture")
        public.mkdir()
        (public / "fractures.jsonl").write_text("complete")

    monkeypatch.setattr(fixtures, "prepare_fractures", prepare)
    cache = tmp_path / "cache"
    with pytest.raises(ValueError):
        fixtures.fixture_bundle(cache, 0)
    assert not (cache / "seed-0").exists()
    bundle = fixtures.fixture_bundle(cache, 0)
    assert fixtures.fixture_bundle(cache, 0) == bundle
    assert attempts == [(-1, 1, {"attempts": 1})] * 2


def test_series_fixture_identity_and_seed_range(tmp_path, monkeypatch):
    from scripts import workbench_fixtures as fixtures

    calls = []
    def prepare(public, private, seed_base, count, **options):
        calls.append((seed_base, count, options))
        public.mkdir(parents=True)
        private.mkdir()
    monkeypatch.setattr(fixtures, "prepare_fractures", prepare)
    cache = tmp_path / "cache"
    bundle = fixtures.fixture_bundle(cache, 0, 45, 5)
    assert bundle == fixtures.fixture_bundle(cache, 0, 45, 5)
    assert bundle != fixtures.fixture_bundle(cache, 0, 45, 1)
    assert bundle != fixtures.fixture_bundle(cache, 0, 30, 5)
    assert calls == [(-1, count, {"shard_count": shards, "attempts": 1})
                     for count, shards in [(5, 45), (1, 45), (5, 30)]]
    for invalid in ({"shard_count": 3}, {"iterations": 0}, {"strategy_memory": "off"},
                    {"puzzle_seed": 2**32 - 1, "iterations": 2}):
        with pytest.raises(ValueError):
            Experiment(**invalid)


@pytest.mark.parametrize("memory", [True, False])
def test_series_memory_delivery_scoring_and_replay(tmp_path, monkeypatch, memory):
    import hashlib
    import json
    import numpy as np
    from scripts import diagnostic_trial as runner
    from swarm import verified_memory

    public, private, output = (tmp_path / name for name in ("public", "private", "run"))
    public.mkdir()
    private.mkdir(mode=0o700)
    payload = b'{"shards": 45, "anchors": [0,1,2]}'
    digest = hashlib.sha256(payload).hexdigest()
    with (public / "fractures.jsonl").open("w") as stream:
        for n in (1, 2):
            label = f"{n:02}"
            (public / f"observations-{label}.json").write_bytes(payload)
            asset = private / f"fracture-{label}"
            asset.mkdir()
            np.savez(asset / "puzzle.npz")
            (asset / "siblings.json").write_text("[]")
            print(json.dumps({"seed": 99 + n, "iteration": n, "digest": digest}), file=stream)

    def reflect(host, agent, previous, goal, events, phase, *args):
        return {"strategy": f"{phase} note {agent} game {goal['iteration']}",
                "request": {"messages": [{}, {"content": json.dumps({
                    "your_prior_summary": previous, "mechanics": rules_for(goal), "action_history": {}
                })}]}, "response": {"prompt_eval_count": 2, "eval_count": 1}}

    def trial(data, geometry, verifier, host, seed, agents, budget, pool, stream, end, *, strategies, manifest, call_log, observe_event, discarded_attempts):
        assert manifest["condition"] == ("strategy" if memory else "no-memory")
        print(json.dumps({"type": "header", "manifest": manifest}), file=stream)
        return {"trial": seed + 1, "correct": 0, "total": 42}

    def read_verified(folder, agents, scores):
        assert memory and len(scores) == 1
        return [f"verified notebook {agent}" for agent in agents]

    rendered = []
    monkeypatch.setattr("swarm.fixtures.load_entry", lambda root, private, entry, n: entry)
    monkeypatch.setattr(runner.paired_trials, "record_model", lambda *args, **kwargs: {})
    monkeypatch.setattr(runner.paired_trials, "reflect", reflect)
    monkeypatch.setattr(runner.pilot, "trial", trial)
    monkeypatch.setattr(verified_memory, "read_verified_skills", read_verified)
    monkeypatch.setattr(runner, "render", lambda folder, asset, workers: rendered.append(asset.name))
    config = Experiment(agents=2, shard_count=45, iterations=2, strategy_memory=memory, puzzle_seed=100)
    runner.run(public, private, output, None, config, game=1)
    assert not rendered and not (output / "wall-seconds.txt").exists()
    runner.run(public, private, output, None, config, game=2)
    before = json.loads((output / "before-02.json").read_text())
    for agent, plan in enumerate(before):
        prompt = json.loads(plan["request"]["messages"][-1]["content"])
        assert prompt["your_prior_summary"] == (f"verified notebook {agent}" if memory else "")
        assert "Only game 2" in prompt["mechanics"]
    assert rendered == ["fracture-02"]
    scores = runner.rows(output / "scores.jsonl")
    assert [s["scored"] for s in scores] == [False, True]
    assert scores[-1]["cumulative_tokens"] == sum(s["total_tokens"] for s in scores)


def test_normalized_threshold_grammar_and_receipt_backed_reflection():
    from swarm.verified_memory import notebook_response, memory_schema
    from swarm.action_contract import valid_command
    import json

    settings = dict(worksheet_order="inventory order", search_location="vase first", future_plan="Look for mates.")
    schema = memory_schema({}, 3)
    for invalid in ("5", "50", "-0.1", "1.01", 5):
        assert not valid_command(dict(settings, test_at_or_above=invalid), schema)
    for threshold in ("0", "0.00000001", "0.8327", "1.0"):
        goal = dict(notebook_revision=3, correct=0, total=7, elapsed_sim_seconds=0, solve_seconds=None)
        plan, _ = notebook_response(json.dumps(dict(settings, test_at_or_above=threshold)), {}, goal, "before", "")
        assert json.loads(plan.splitlines()[0].removeprefix("Next search settings "))["test_at_or_above"] == float(threshold)
        retained, flags = notebook_response("malformed", {}, goal, "after", plan)
        assert retained.startswith(plan) and flags["strategy_source"] == "retained_pretrial_plan"


def test_live_schematic_uses_only_confirmed_placements(tmp_path):
    import json
    from scripts.workbench_live import LiveGame
    cfg = Experiment(shard_count=53, agents=5, iterations=10)
    params = ({"anchors":[7,11,49], "shards":53}, cfg, cfg.preview()["edges"])
    observer = LiveGame(tmp_path, 1, *params)
    row = dict(agent=0, end=0.5, shard=5, followers={"19": []}, pair=["5.0","11.0"])
    for kind, result in (("fit", .99), ("join", True), ("snap", False)):
        observer.record("completed", dict(row, kind=kind, result=result))
    def snapshot():
        return json.loads((tmp_path / "live.json").read_text())
    assert snapshot()["placed"] == []
    observer.record("completed", dict(row, kind="snap", result=True))
    observer.record("completed", dict(agent=1, kind="message", end=.55, recipients=[2], text="Check this."))
    assert snapshot()["placed"] == [5,19]
    assert snapshot()["events"][-1]["to"] == [2]
    observer.record("final", dict(correct=2, stop="wall_deadline", elapsed_sim_seconds=.55))
    LiveGame(tmp_path, 2, *params)
    assert snapshot()["game"] == 2 and snapshot()["placed"] == [] and snapshot()["events"] == []


def test_barabasi_albert_preview_and_default_sweep():
    import networkx as nx
    from scripts.topology_sweep import TOPOLOGIES, make_graph

    family = "barabasi_albert"
    assert family in TOPOLOGIES
    for n in (1, 2):
        assert nx.utils.graphs_equal(make_graph(family, n, seed=17), nx.path_graph(n))
    for target, m in ((.1, 1), (.3, 2), (.45, 4)):
        config = Experiment(agents=14, graph=family, seed=17, density=target)
        expected = nx.barabasi_albert_graph(14, m, seed=17)
        assert nx.utils.graphs_equal(config.network(), expected)
        assert config.preview()["edges"] == sorted(sorted(edge) for edge in expected.edges)
