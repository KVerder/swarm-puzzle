"""Check V3.1 model presentations and archival scoring without inference."""

import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from feasibility import model_probe as probe

DIRECTORY = Path(__file__).resolve().parents[1] / "results/v3.1/model"


def test_schedule_and_blinding():
    trials = probe.schedule()
    assert len(set(trials)) == len(trials) == 80
    assert Counter(t.repeat for t in trials) == {False: 64, True: 16}
    for trial in trials:
        request, lookup, choices, ids, target = trial.render()
        if trial.repeat:
            assert not trial.rows and not trial.menu
            assert trial.render() == replace(trial, repeat=False).render()
        assert None not in choices
        assert len(choices) == len(lookup) == (4 if trial.station == "fit" else 6)
        other = "flat" if trial.interface == "factored" else "factored"
        assert choices == replace(trial, interface=other).render()[2]
        for field in ("menu", "rows", "swap"):
            new = replace(trial, **{field: not getattr(trial, field)})
            new_request, new_lookup, new_choices, new_ids, new_target = new.render()
            assert new_lookup == lookup
            assert new_request["grammar"] == request["grammar"]
            assert new_request["messages"] != request["messages"]
            assert new_choices == (choices[::-1] if field == "menu" else choices)
            assert new_ids == (ids[::-1] if field == "rows" else ids)
            assert (new_target != target) == (field == "swap")


def test_targets_from_presented_evidence():
    def compatible(left, right):
        # Intersect the two admissible true-value intervals after rounding.
        lo, hi = sorted([int(left), int(right)])
        return (hi - 0.5) / 1.08 <= (lo + 0.5) / 0.92

    for trial in probe.schedule():
        request, _, choices, _, target = trial.render()
        prompt = request["messages"][-1]["content"]
        if trial.station == "fit":
            assert "J2 120 56" in prompt
            held = prompt.split("Held faces\n")[1].splitlines()[:3]
            matches = [
                side
                for side, area, perimeter in (line.split() for line in held)
                if compatible(area, 120) and compatible(perimeter, 56)
            ]
            assert matches == [target]
        elif trial.station == "ask":
            assert target + " says I have a spare" in prompt
        else:
            assert "owned by " + target in prompt

        for choice in choices:
            if trial.station == "fit":
                expected = choice["work"].get("source") == target
            else:
                expected = choice["packet"].get("to") == target
                if trial.station == "parallel":
                    expected = expected and choice["work"]["kind"] == "snap"
            assert probe.assess(trial, choice)["hit"] == expected


def test_detect_first_selection_distinct_from_semantic_stability():
    first = probe.summarize({trial: trial.render()[2][0] for trial in probe.schedule()})
    assert first["flat-fit"]["combination_follow"] == 4
    assert first["flat-fit"]["menu_changes"] == 4
    assert first["factored-fit"]["work_follow"] == 4
    assert first["factored-fit"]["both_hit"] == 0
    fixed = probe.summarize(
        {trial: next(iter(trial.render()[1].values())) for trial in probe.schedule()}
    )
    for cell in fixed.values():
        assert cell["menu_changes"] == cell["rows_changes"] == cell["both_hit"] == 0
        assert cell["repeat_equal"] == 2


def test_replies_match_requests_and_cap_gets_no_credit(tmp_path):
    replies = probe.read(DIRECTORY)
    assert len(replies) == 80
    path = DIRECTORY / "replies.jsonl"
    (tmp_path / "backend.json").write_text((DIRECTORY / "backend.json").read_text())
    records = path.read_text().splitlines()
    record = json.loads(records[0])
    record["finish"] = "length"
    records[0] = json.dumps(record)
    (tmp_path / path.name).write_text("\n".join(records))
    assert probe.read(tmp_path)[probe.schedule()[0]] is None
    (tmp_path / path.name).write_text("\n".join(records[:-1]))
    with pytest.raises(ValueError):
        probe.read(tmp_path)
    records[0], records[1] = records[1], records[0]
    (tmp_path / path.name).write_text("\n".join(records))
    with pytest.raises(ValueError):
        probe.read(tmp_path)
