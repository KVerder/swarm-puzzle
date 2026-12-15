"""Same openings, no controller access to the other policies or the solution."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from scripts.v31_frozen_work import compare
from swarm.v3.model_stations import scenario


def test_matched_decisions_use_only_their_own_observations():
    t = scenario(73, "fine", 3)
    v = t.view
    a, b = t.work["target"], t.work["source"]
    other = next(row[0] for row in v["held"] if row[0] != b)
    frames = [dict(step=1, decisions=[dict(actor=v["actor"], work=t.work)])]
    journal = SimpleNamespace(frames=lambda: frames, views=lambda _: {v["actor"]: v})
    original = deepcopy(v)
    mate = {target: b if target == a else -1 for target, *_ in v["public"]}
    result = compare(journal, t.seed, mate)
    assert result["proposals"]["actual"] == result["proposals"]["opportunity"] == 1
    assert compare(journal, t.seed, mate) == result
    assert v == original and "mate" not in v
    # Changing the observer's key may change grading only, never the proposed action.
    without = compare(journal, t.seed, dict.fromkeys(mate, -1))
    assert without["proposals"]["opportunity"] == 0
    for k, count in result["proposals"].items():
        if k.startswith("same_as_"):
            assert without["proposals"][k] == count
    mate[a] = other
    with pytest.raises(ValueError, match="missing true option"):
        compare(journal, t.seed, mate)


def test_development_runner_refuses_private_seeds_and_existing_directories(tmp_path):
    from scripts.v31_development_game import development_game

    path = tmp_path / "run"
    with pytest.raises(ValueError, match="public development"):
        development_game(path, None, 1000)
    assert not path.exists()
    path.mkdir()
    with pytest.raises(FileExistsError):
        development_game(path, None, 513)
