"""Public prompts, experimental conditions and presentation controls."""

import json
from types import SimpleNamespace

import pytest

from scripts import network_study, paired_trials
from swarm import team, team_brief
from swarm.assembly_protocol import rules_for
from swarm.study import digest, identity


def matched(channel="full", assistance="optional", **budget):
    args = SimpleNamespace(policy="model", seconds=80, noise=0.25,
                           assistance=assistance, **dict({"proposals": None}, **budget))
    return network_study.trial_manifest(args, dict(communication=channel), dict(iteration=4), "hash")


@pytest.mark.parametrize(("budget", "phrase"), [
    (dict(proposals=28), "28 shared team decisions"),
    (dict(per_agent=9), "9 decisions per player"),
    (dict(horizon=33), "33 simulated seconds"),
    ({}, "close of play"),
])
def test_matched_objective(budget, phrase):
    meta = matched(**budget)
    goal = team.planning_goal(meta, 8, [1, 2])
    objective = meta["objective"]
    assert phrase in objective and "80 real seconds" in objective
    assert "fraction" in objective and "game 10" not in objective
    assert ("Every attempt" in objective) == bool(budget.keys() & {"per_agent", "proposals"})
    assert ("Only placements finished" in objective) == ("horizon" in budget)
    assert goal["scoring"] == objective and objective in rules_for(goal)


@pytest.mark.parametrize(("channel", "neighbours"), [
    ("silent", [2]), ("messages", [2]), ("full", []), ("full", [2])
])
@pytest.mark.parametrize("assistance", ["optional", "off"])
def test_only_available_mechanics(channel, neighbours, assistance):
    meta = matched(channel, assistance, proposals=20)
    goal = team.planning_goal(meta, 4, neighbours)
    packet, _ = paired_trials.reflection_request(1, "", goal, [], "before", True, True, True)
    system, feedback = packet["messages"]
    view = json.loads(feedback["content"])
    assert view["team_score"] == dict(group_size=4, neighbours=neighbours)
    assert "switch" in view["task"]
    assert "scheduler_revision" not in feedback["content"]
    rules = view["mechanics"]
    assert rules == rules_for(goal)
    assert "noise up to 0.25" in rules and "0 (weakest)" in rules and "stays fixed" in rules
    assert "either direction" in rules and "no fit verdict" in rules
    assert ("message(to,message)" in rules) == (bool(neighbours) and channel != "silent")
    full = channel == "full" and bool(neighbours)
    for verb in ["request_piece(", "accept_transfer(", "request_compare(", "end_collaboration("]:
        assert (verb in rules) == full
    assert ("both lose snap, join, split and check" in rules) == full
    assert ("worksheet" in rules) == (assistance == "optional")
    assert ("browse(" in rules) == (assistance == "optional")
    assert ("decimal string" in system["content"]) == (assistance == "optional")
    assert "change course" in system["content"] and "cite_events" not in system["content"]
    after = team_brief.notebook(goal, "after", {12: {}})
    assert "cite_events" in after and "when you would act differently" in after
    assert "cite_events" not in team_brief.notebook(goal, "after", {})


def test_clock_memory_and_revision():
    meta = dict(team.current_protocol(), verified_memory=9, iteration=2, condition="strategy",
                decision_window_s=31, workbench_horizon_s=25, team_series_length=4)
    guide = rules_for(team.planning_goal(meta, 2, [1]))
    assert "Only game 4" in guide and "25 simulated seconds" in guide
    assert "31 real seconds for planning and decisions" in guide and "carries over" in guide
    del meta["workbench_horizon_s"], meta["team_series_length"]
    meta["condition"] = "no-memory"
    paired = rules_for(team.planning_goal(meta, 2, [1]))
    assert "Only game 10" in paired and "fresh private notebook" in paired
    assert "finish after" in paired
    meta["single_attempt"] = True
    assert "least shared simulated time" in team_brief.objective(meta)
    assert "Only game" not in team_brief.objective(meta)
    sources = identity({})["sources"]
    assert sources["agents/team/README.md"] == digest(team_brief.GUIDE.read_bytes())
    with pytest.raises(ValueError, match="unsupported team brief"):
        team_brief.objective(dict(meta, brief_revision=100))


def test_controller_and_sort_labels():
    meta = matched()
    for policy, order in (("first", "inventory order"), ("dimensions", "nearest public dimensions")):
        meta["policy"] = policy
        result = team_brief.labels(meta, [network_study.control_plan(meta)])
        assert result["policy"] == policy
        assert result["initial_worksheet_orders"] == [order]
    assert team_brief.labels(matched(assistance="off"), [""])["initial_worksheet_orders"] == []
    assert team_brief.labels(team.protocol(), []) == {}


def test_saved_probe_variants_match_legal_menus():
    from scripts.probe_team_brief import variants
    from swarm.action_contract import valid_command
    from swarm.assembly_protocol import reply_schema

    folder = team_brief.GUIDE.parents[2] / "results/v2/team-brief-probe"
    with (folder / "choices.jsonl").open() as stream:
        choices = {(r["decision_id"], r["variant"]): r["command"] for r in map(json.loads, stream)}
    with (folder / "positions.jsonl").open() as stream:
        for row in map(json.loads, stream):
            obs = row["observation"]
            original = reply_schema(obs)
            for label, request in variants(obs):
                choice = choices.pop((row["decision_id"], label))
                assert valid_command(choice, original)
                assert valid_command(choice, request["format"])
    assert not choices
