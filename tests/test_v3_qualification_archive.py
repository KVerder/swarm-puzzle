"""Cross-check published, pooled counts without revealing private qualification cases."""

import json
from pathlib import Path

import pytest

from swarm.v3.keys import digest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "results/v3.1/gemma12b-qualification"


def read(name):
    return json.loads((EVIDENCE / (name + ".json")).read_bytes())


def test_release_record_connects_admission_and_rehearsal():
    admission, station, benchmark = read("chain"), read("stations"), read("widths")
    identity = station["identity"]
    assert admission["model_digest"] == digest(identity) == read("disconnect")["deployment"]
    assert admission["controller"] == station["controller"] == benchmark["controller"]
    assert admission["redraw"] and admission["fractures"] == 50
    assert station["passed"] and station["development"] is False
    assert all(r["complete_cases"] >= 12 and r["invalid"] == 0 for r in station["stations"].values())
    assert station["counts"]["exact_send"] == station["counts"]["send_requested"]
    assert station["counts"]["explicit_silence"] == station["counts"]["silence_requested"]
    assert benchmark["selected"] == identity["slots"] == 1
    assert {r["width"] for r in benchmark["profiles"] if r["passed"]} == {1}
    assert read("rehearsal")["register"] == admission["gates"]["solo"]["register"]
    demo = read("disconnect")
    assert demo["saved_before_restart"] == demo["recovered"] == 1
    assert demo["decisions"] == demo["server_completions"] == demo["saved_after_restart"] == 2
    assert demo["intact_envelopes"] and demo["redraw"]
    assert len(demo["worker_sha256"]) == 64


@pytest.mark.parametrize("phase, games", [("solo", 10), ("engineering", 32), ("pilot", 128)])
def test_published_gates_have_consistent_denominators(phase, games):
    data, obs = read(phase), read(phase + "-behaviour")
    assert read("chain")["gates"][phase] == dict(data["gate"], register=data["register"])
    assert data["gate"]["passed"] and data["gate"]["complete"]
    pooled = data["pooled"]
    counts, moves = pooled["counts"], pooled["slots"]
    assert obs["register"] == pooled["register"] == data["register"]
    assert counts["games"] == obs["games"] == games
    assert counts["solved"] == data["gate"]["solved"]
    assert counts["decisions"] == sum(moves["work"].values()) == sum(moves["packet"].values())
    assert counts["invalid_decisions"] == data["gate"]["invalid"] == sum(obs["errors"].values())
    assert counts["invalid_decisions"] * 20 <= counts["decisions"]
    assert obs["proposals"]["n"] == moves["work"]["snap"] == sum(obs["partners_at_proposal"].values())
    snaps = pooled["snaps"].values()
    assert sum(sum(category.values()) for category in snaps) == moves["work"]["snap"]
    assert sum(c.get("ok", 0) for c in snaps) == counts["placed"]
    assert counts["true_snap_proposed"] - counts.get("true_snap_lost_to_conflict", 0) == counts["placed"]
    assert obs["inspection"]["high"] + obs["inspection"]["excluded"] == moves["work"]["inspect"]
    if phase == "solo":
        assert counts["placed"] == 70 and data["gate"]["uniform_progress"] == 0
        return
    ops = read(phase + "-operations")
    assert ops["register"] == data["register"]
    assert ops["transfer_check"]["distinct_feasible_requests"] == counts["requests_feasible"]
    assert ops["transfer_check"]["attempted_gifts"] == 0 == data["pooled_team_metrics"]["gifts"]
    assert ops["max_input"] <= ops["input_limit"]
    assert 0 < ops["api_s"] <= data["elapsed_s"]
    assert ops["input_tokens"] == counts["input_tokens"]
    assert sum(obs["request_closures"].values()) == moves["packet"]["request_piece"]
    assert obs["information"]["fine_pairs_for_read_faces"] < obs["information"]["coarse_pairs_for_read_faces"]
    assert data["gate"]["games_with_relay"] * 2 >= games
    assert not any(k in pooled for k in ("analysis", "effects", "rows", "seed", "blocks"))


def test_budget_uses_verified_pilot_duration_and_complete_register():
    costs, pilot = read("budget"), read("pilot")
    assert costs["pilot_register"] == pilot["register"]
    assert costs["pilot_seconds"] == pilot["elapsed_s"]
    for key, count in costs["pilot_usage"].items():
        assert pilot["pooled"]["counts"][key] == count
    for name, games in {"coarse": 1408, "fine": 10752, "robust": 39936}.items():
        spec = costs["confirmation_only"][name]
        assert spec["passes_pilot_gates"] and spec["new_games"] == games
        assert spec["days_at_observed_load"] == pytest.approx(games * pilot["elapsed_s"] / 128 / 86400)
        assert spec["maximum_decisions"] == games * 14 * 24


def test_public_transfers_and_measurement_probes_use_same_controller():
    shared = None
    for name in ("mistral", "gemma"):
        game, gifts, records = (read(f"{prefix}-{name}") for prefix in ("development", "gift", "record"))
        opening = (game["grid"], game["cell"], game["opening_sha256"])
        shared = shared or opening
        assert shared == opening
        assert digest(game["model"]) == gifts["identity"] == records["identity"]
        assert game["model"] == read("frozenM" if name == "mistral" else "stations")["identity"]
        assert gifts["observations"] == 39 and gifts["requests"] == 13
        for group in gifts["groups"].values():
            assert group["sent"] + group["silent"] == group["decisions"] == gifts["observations"]
            assert group["matching_and_silent"] <= min(group["silent"], group["matched"])
            assert group["matched"] <= group["give"]
        assert records["observations"] == 43
        scores = records["scores"]
        assert scores["repeat_changed_work"] == scores["repeat_changed_packet"] == 0
        for condition in ("fine", "repeat", "coarse"):
            assert scores[condition + "_true_on_arrival"] <= scores[condition + "_true"]
            assert scores[condition + "_true"] <= scores[condition + "_snaps"] <= 43
    instructed = read("gift-mistral")["groups"]["instructed"]
    assert (instructed["sent"], instructed["silent"], instructed["matching_and_silent"]) == (37, 2, 1)
