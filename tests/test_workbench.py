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
