"""Run paired fresh-fracture trials with stateless model calls and explicit strategy memory."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import Request, urlopen

import numpy as np

from swarm.action_history import ActionHistory
from swarm.full_actions import RULES
from swarm import assembly_protocol, model_calls, team, team_brief, fixtures
from swarm.skill_notes import record_game_reference, record_skill, skill_entry
from swarm.graphs import GRAPHS, prescribed_graph
from scripts import logical_pilot as pilot
from scripts.audit_logical_trials import audit



def reflection_request(
    agent, previous, score, events, phase="after", full=False, moving=False, natural_summary=False
):
    if "brief_revision" in score:
        return team_brief.notebook_request(pilot.MODEL, agent, previous, score, events, phase)

    receipts = {}
    outcomes = Counter(
        (r.get("agent_action", r["kind"]), str(r.get("result", "")))
        for r in events
        if r["type"] == "completed" and r["agent"] == agent and r["kind"] != "message"
    )
    feedback = {
        "previous_strategy": previous,
        "team_score": score,
        "outcomes": [[kind, result, n] for (kind, result), n in outcomes.items()],
    }
    request = {
        "model": pilot.MODEL,
        "stream": False,
        "options": {"temperature": 0, "num_predict": 100},
        "messages": [
            {
                "role": "system",
                "content": "Write a short general strategy for the next fresh fracture. "
                "Use your feedback. Omit piece IDs, face IDs, and specific placements.",
            },
            {"role": "user", "content": json.dumps(feedback)},
        ],
    }
    if full:
        feedback["mechanics"] = assembly_protocol.RULES if moving else RULES
        feedback.pop("previous_strategy")
        feedback["your_prior_summary"] = previous
        feedback["phase"] = phase
        feedback["your_observed_outcomes"] = [
            {k: row[k] for k in ("type", "kind", "result", "reason", "text", "recipients") if k in row}
            for row in events
            if row.get("agent") == agent and row["type"] in ("completed", "rejected")
        ]
        system = (
            "Summarise your intended strategy for this run, including how you intend to communicate."
            if phase == "before"
            else "Summarise what you actually did, the outcome and what you would do on the next fresh fracture."
        )
        request["messages"] = [
            {"role": "system", "content": system + " Use a few sentences. Omit shard and face IDs."},
            {"role": "user", "content": json.dumps(feedback)},
        ]
        request["options"].update(seed=42, num_predict=140)
        if moving:
            request["options"].update(num_ctx=8192, num_predict=-1 if natural_summary else 65)
            if natural_summary:
                request["messages"][0]["content"] = (
                    system + " Write a brief practical notebook entry to yourself. Save the most important actionable lesson."
                    " Skip restating the rules. Preserve useful thresholds and collaboration lessons. Omit fracture-specific IDs."
                )
    if moving and natural_summary:
        feedback["mechanics"] += assembly_protocol.CURRENT_RULES + assembly_protocol.DISCOVERY_RULES
        if phase == "after":
            feedback["last_private_note"] = next(
                (e["reply"]["note"] for e in reversed(events) if e["type"] == "decision"
                 and e["agent"] == agent and isinstance(e["reply"].get("note"), str)), "")
        if score.get("single_attempt"):
            feedback["mechanics"] = assembly_protocol.rules_for({**score, "inventory_reports": {}})
            request["messages"][0]["content"] = ("Write your private plan for this single vase attempt."
                if phase == "before" else "Write your private reflection on this attempt.")
        if score.get("solo_diagnostic"):
            feedback["mechanics"] = assembly_protocol.rules_for(score)
            request["messages"][0]["content"] = (
                "Write your personal vase-repair plan for this solo attempt." if phase == "before" else
                "Record what you tried and learned from this solo attempt in your private vase repair notebook.")
            request["options"]["num_ctx"] = 16384
        request["messages"][1]["content"] = json.dumps(feedback)
    if score.get("action_contract_revision"):
        statuses = Counter(r["receipt"]["status"] for r in events if r.get("receipt") and r["agent"] == agent)
        feedback["outcomes"] = dict(statuses)
        feedback["mechanics"] = assembly_protocol.rules_for({**score, "inventory_reports": {}})
        request["messages"][1]["content"] = json.dumps(feedback)
    if score.get("action_history_revision"):
        feedback["action_history"] = ActionHistory.from_events(events).view(agent)
        feedback.pop("your_observed_outcomes", None)
        request["messages"][1]["content"] = json.dumps(feedback)
    if score.get("combined_solo_turn"):
        from swarm.solo_turn import compact_history
        request["options"]["num_ctx"] = 32768
        feedback["action_history"] = compact_history(feedback["action_history"])
        request["messages"][1]["content"] = json.dumps(feedback, separators=(",", ":"))
    if score.get("verified_memory"):
        from swarm.verified_memory import memory_schema, own_receipts, verify_terminal
        request["options"]["num_ctx"] = 32768
        if phase == "after":
            verify_terminal(events, score)
        receipts = own_receipts(events, agent)
        request["format"] = memory_schema(receipts, score.get("notebook_revision", 1), score.get("search_assistance"))
        request["messages"][0]["content"] = (
            "Write your prospective search settings. Choose how to order your public comparison worksheet "
            "and the minimum noisy reading worth an exact placement. 0.8 is strong evidence. "
            "If reflecting, select any own completed event IDs you want to cite. Each claim is filled from "
            "its receipt. Team score is separate from your actions. Elapsed time alone never means solved.")
        if score["verified_memory"] >= 2:
            request["messages"][0]["content"] += (
                " A practical starting strategy is nearest public dimensions and vase first: a successful "
                "vase placement exposes new edges. Decide your own order, location and threshold.")
        if score["verified_memory"] >= 3:
            feedback["choice"] = (
                "Choose the worksheet order, location and threshold for your optional worksheet route. "
                "Inventory order sorts by meaningless shard IDs. Nearest public dimensions sorts unmeasured "
                "pairs by area/perimeter discrepancy, then you choose the pair. Vase first avoids an extra "
                "bench join. On this route your strong readings are available for an exact test before "
                "further searching. Direct mode can always override this plan.")
            request["messages"][1]["content"] = json.dumps(feedback, separators=(",", ":"))
    if score.get("notebook_revision", 1) >= 2:
        request["messages"][0]["content"] = (
            "Choose your own search settings and a short future_plan for this game or a fresh fracture. "
            "The plan can include how you work with other players. Avoid specific IDs. "
            "Historical evidence must cite your completed events. No threshold forces an action.")
        if score["notebook_revision"] >= 3:
            request["messages"][0]["content"] += (" Write test_at_or_above as a decimal string between 0 and 1 inclusive. "
                "0 is the poorest edge reading and 1 is the strongest. Use one short sentence for future_plan.")
        feedback.pop("choice", None)
        request["messages"][1]["content"] = json.dumps(feedback, separators=(",", ":"))
    if score.get("search_assistance") == "off":
        request["messages"][0]["content"] = (
            "Write a short private future_plan. Avoid specific IDs. Cite completed events for historical claims.")
    if score.get("interface_revision") == 3 and (
        not score.get("neighbours") or score.get("communication") == "silent"
    ):
        request["messages"][0]["content"] = request["messages"][0]["content"].replace(
            "The plan can include how you work with other players.", "Plan only local actions."
        )
    if score.get("messaging_revision") == 2:
        from swarm.messaging import compact_history
        feedback["action_history"] = compact_history(
            feedback["action_history"], runs=score.get("decision_revision") == 2
        )
        request["messages"][1]["content"] = json.dumps(feedback, separators=(",", ":"))
    return request, receipts


def reflect(host, agent, previous, score, events, phase="after", full=False, moving=False, natural_summary=False):
    request, receipts = reflection_request(agent, previous, score, events, phase, full, moving, natural_summary)
    flags = {}
    with model_calls.exchange(host, request, 140, urlopen) as (note, audit):
        packet = audit["response"]
        if score.get("verified_memory"):
            from swarm.verified_memory import notebook_response
            note, flags = notebook_response(note, receipts, score, phase, previous)
    if not natural_summary:
        note = re.sub(r"\b\d+\.\d+\b", "[number]", note)[:600]
    return {"agent": agent, "phase": phase, "request": request, "response": packet, "strategy": note, "call_id":audit["call_id"],
            **flags}


def check_private_directory(private):
    workspace = Path(__file__).resolve().parents[1]
    if private.resolve().is_relative_to(workspace):
        raise ValueError("choose a private asset directory outside the workspace")
    if private.stat().st_uid != os.getuid() or private.stat().st_mode & 0o077:
        raise ValueError("private asset directory must be owned by you and restricted to you")


def record_model(host, root, *, resume=False):
    with urlopen(host + "/api/tags", timeout=15) as response:
        installed = json.load(response)["models"]
    model = next((m for m in installed if m["name"] == pilot.MODEL), None)
    if not model or model["digest"] != pilot.MODEL_ID:
        raise ValueError("installed model differs from the build recorded in trial headers")
    with urlopen(
        Request(
            host + "/api/show",
            json.dumps({"model": pilot.MODEL}).encode(),
            {"Content-Type": "application/json"},
        ),
        timeout=15,
    ) as response:
        info = json.load(response)["model_info"]
    metadata = {k: model[k] for k in ("name", "digest", "size", "details")}
    metadata["parameter_count"] = info["general.parameter_count"]
    with urlopen(host + "/api/version", timeout=15) as response:
        metadata["ollama_version"] = json.load(response)["version"]
    path = root / "model.json"
    if resume:
        if json.loads(path.read_text()) != metadata:
            raise ValueError("inference model changed")
    else:
        with path.open("x") as stream:
            stream.write(json.dumps(metadata, indent=2))
    return metadata


def prepare_fractures(root, private, seed_base, count=10, *, shard_count=30, attempts=100):
    import networkx as nx
    from swarm.asset import build_puzzle, load_vase, save_puzzle

    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    check_private_directory(private)
    root.mkdir(parents=True, exist_ok=True)
    vase = load_vase("polyhaven-antique-ceramic-vase-01.glb")
    with (root / "fractures.jsonl").open("x") as manifest:
        for iteration in range(1, count + 1):
            # Separate seed sequences keep regeneration independent across trials.
            for attempt in range(attempts):
                seed = seed_base + iteration + max(10, count) * attempt
                puzzle = build_puzzle(vase, shard_count, 0.0, seed)
                graph = nx.Graph()
                graph.add_nodes_from(s.id for s in puzzle.shards)
                graph.add_edges_from((a, b) for a, fa, b, fb in puzzle.adjacency)
                if (
                    len(graph) == shard_count
                    and nx.is_connected(graph)
                    and len(puzzle.true_partner()) == sum(len(s.faces) for s in puzzle.shards)
                ):
                    break
            else:
                raise ValueError(f"No eligible fracture for iteration {iteration} (last seed {seed}). Try another puzzle seed.")
            asset = private / f"fracture-{iteration:02}"
            asset.mkdir()
            save_puzzle(puzzle, asset)
            public = root / f"observations-{iteration:02}.json"
            pilot.prepare(asset, asset / "siblings.json", public)
            print(
                json.dumps(
                    {
                        "iteration": iteration,
                        "seed": seed,
                        "digest": hashlib.sha256(public.read_bytes()).hexdigest(),
                        "private_hashes": fixtures.fingerprint(asset),
                    }
                ),
                file=manifest,
                flush=True,
            )


def run(
    root,
    private,
    host,
    full=True,
    trial_seconds=32,
    agents=10,
    graph="ring",
    final_seconds=180,
    graph_file=None,
    graph_seed=0,
    summary_mode="natural",
    request_revision=2,
):
    if not (1 <= agents and 0 < trial_seconds <= 450 and 0 < final_seconds <= 450):
        raise ValueError("invalid group size or compute allocation")

    manifest = [json.loads(l) for l in (root / "fractures.jsonl").read_text().splitlines()]
    if len(manifest) != 10 or len({r["digest"] for r in manifest}) != 10:
        raise ValueError("ten unique validated fractures required")
    if not full and (graph_file or graph != "ring"):
        raise ValueError("the legacy limited interface supports only a ring")
    profile = team.current_protocol() if full and agents > 1 and request_revision >= 2 and summary_mode == "natural" else {}
    network = {"graph": graph, "graph_seed": graph_seed}
    if graph_file:
        specification = json.loads(graph_file.read_text())
        if specification["agents"] != agents:
            raise ValueError("network and cohort sizes differ")
        network = {
            "graph": "prescribed",
            "graph_edges": sorted(sorted(e) for e in prescribed_graph(agents, specification["edges"]).edges),
        }
    graph_instance = pilot.trial_graph(agents, network)
    group_info = [{"group_size": agents, "neighbours": sorted(set(graph_instance[a]) - {a})}
                  for a in range(agents)]
    check_private_directory(private)
    from swarm.study import pin
    manifest = [fixtures.load_entry(root, private, e, i) for i, e in enumerate(manifest, 1)]
    metadata = record_model(host, root)
    study_hash = pin(root / "study.json", dict(network=network, agents=agents, model=metadata,
                     graph_edges=sorted(sorted(e) for e in graph_instance.edges), fractures=manifest,
                     profile=profile, practice=trial_seconds, final=final_seconds, full=full,
                     request_revision=request_revision, summary=summary_mode))
    import random
    start = time.monotonic()
    conditions = ["strategy", "no-memory"]
    random.Random(graph_seed).shuffle(conditions)
    (root / "order.json").write_text(json.dumps(conditions))
    for condition in conditions:
        out = root / condition
        out.mkdir()
        notes = [""] * agents
        cumulative_tokens = 0
        with ThreadPoolExecutor(max_workers=agents) as pool:
            for i, entry in enumerate(manifest):
                asset = private / f"fracture-{i + 1:02}"
                public_file = root / f"observations-{i + 1:02}.json"
                if hashlib.sha256(public_file.read_bytes()).hexdigest() != entry["digest"]:
                    raise ValueError("fracture digest mismatch")
                public = json.loads(public_file.read_text())
                if fixtures.fingerprint(asset) != entry["private_hashes"]:
                    raise ValueError("private fixture changed during series")
                with np.load(asset / "puzzle.npz") as geometry_file:
                    geom = {k: geometry_file[k] for k in geometry_file.files if k.endswith(("_pose", "_V", "_seg0", "_seg1"))}
                trial_start = time.monotonic()
                window = final_seconds if i == 9 else trial_seconds
                goal = {**profile, "iteration": i + 1, "scoring": assembly_protocol.GOAL, "memory_condition": condition}
                if full:
                    goal.update(action_history_revision=1, action_contract_revision=1, inspection_action="inspect_edges")
                    if summary_mode == "natural":
                        goal["verified_memory"] = 8 if agents > 1 else 3
                def personal_goal(a):
                    if profile:
                        return team.planning_goal(dict(goal, condition=condition, decision_window_s=window),
                                                  agents, graph_instance[a])
                    return {**goal, **group_info[a]}

                current = notes
                if full:
                    pre = list(
                        pool.map(
                            lambda a: model_calls.traced(out / "calls.jsonl", "planning", f"{i}.{a}", reflect,
                                host, a, notes[a], personal_goal(a), [], "before", True, True, summary_mode == "natural"
                            ),
                            range(agents),
                        )
                    )
                    (out / f"before-{i + 1:02}.json").write_text(json.dumps(pre, indent=1))
                    current = [r["strategy"] for r in pre]
                log = out / f"trial-{i + 1:02}.jsonl"
                with subprocess.Popen(
                    [sys.executable, pilot.__file__, "verify", str(asset / "siblings.json")],
                    text=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                ) as verifier:
                    try:
                        with log.open("x") as stream:
                            score = pilot.trial(
                                public,
                                geom,
                                verifier,
                                host,
                                i,
                                agents,
                                None,
                                pool,
                                stream,
                                time.monotonic() + window,
                                call_log=out / "calls.jsonl",
                                strategies=current,
                                manifest={
                                    **entry,
                                    **({"action_contract_revision": 1, "inspection_action": "inspect_edges"} if full else {}),
                                    **({"verified_memory": goal["verified_memory"]} if "verified_memory" in goal else {}),
                                    "condition": condition,
                                    "decision_budget": None,
                                    "show_budget": False,
                                    "decision_window_s": window,
                                    "full_actions": full,
                                    "action_history_revision": int(full),
                                    "motion_revision": 3,
                                    "assembly_revision": 2 if full else 1,
                                    "inventory_visibility": "communicated" if full else "legacy",
                                    "summary_mode": summary_mode,
                                    "request_revision": request_revision,
                                    "study_hash": study_hash, **network, **profile,
                                },
                            )
                    finally:
                        verifier.stdin.close()
                events = [json.loads(l) for l in log.read_text().splitlines()]
                reflections = list(
                    pool.map(
                        lambda a: model_calls.traced(out / "calls.jsonl", "reflection", f"{i}.{a}", reflect,
                            host,
                            a,
                            current[a],
                            {**score, **personal_goal(a)},
                            events,
                            "after",
                            full,
                            full,
                            summary_mode == "natural",
                        ),
                        range(agents),
                    )
                )
                (out / f"strategy-{i + 1:02}.json").write_text(json.dumps(reflections, indent=1))
                for a, reflection in enumerate(reflections):
                    if not full:
                        if condition == "strategy":
                            notes[a] = reflection["strategy"]
                        continue
                    feedback = json.loads(reflection["request"]["messages"][1]["content"])
                    if "action_history" in feedback:
                        record_game_reference(out, a, i + 1, feedback)
                    notebook = record_skill(out, a, i + 1, current[a], reflection["strategy"])
                    if condition == "strategy":
                        if goal.get("verified_memory"):
                            previous = notes[a] or f"# Vase repair skill · agent {a}\n"
                            expected = previous + skill_entry(i + 1, current[a], reflection["strategy"])
                            if notebook != expected:
                                raise ValueError("saved notebook differs from the verified series")
                        notes[a] = notebook
                phases = dict(planning=pre if full else [], reflection=reflections,
                              decision=[r["reply"]["_audit"] if r["type"] == "decision" else r.get("attempt", {})
                                        for r in events if r["type"] in ("decision", "model_error")])
                phases["decision"].extend(a for e in events if e["type"] == "admission_closed"
                                          for a in e.get("unadmitted", []))
                tokens, unknown = model_calls.usage(phases)
                score["calls_with_unknown_usage"] = unknown
                total = sum(tokens.values())
                cumulative_tokens += total
                score.update(
                    tokens=dict(tokens),
                    total_tokens=total,
                    cumulative_tokens=cumulative_tokens,
                    compute_seconds=round(time.monotonic() - trial_start, 3),
                    scored=(i == 9),
                    **team_brief.labels(profile, current),
                )
                with (out / "scores.jsonl").open("a") as stream:
                    print(json.dumps(score), file=stream)
                print(condition, score, flush=True)
        (out / "audit.json").write_text(json.dumps(audit(out), indent=2))
        from scripts.render_logical_trial import render

        render(out, private / "fracture-10", 4)
    (root / "wall-seconds.txt").write_text(str(time.monotonic() - start))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11435")
    parser.add_argument(
        "--trial-seconds",
        type=float,
        default=32,
        help="admit decisions immediately for this many real seconds per practice, then finish admitted actions",
    )
    parser.add_argument("--agents", type=int, default=10)
    graphs = parser.add_mutually_exclusive_group()
    graphs.add_argument("--graph", choices=GRAPHS, default="ring")
    graphs.add_argument("--graph-file", type=Path, help="JSON object with agents and undirected edges")
    parser.add_argument("--graph-seed", type=int, default=0)
    parser.add_argument("--summary-mode", choices=("natural", "archived-65"), default="natural")
    parser.add_argument("--request-revision", type=int, choices=(1, 2), default=2)
    parser.add_argument("--final-seconds", type=float, default=180)
    parser.add_argument("--prepare", action="store_true", help="generate 10 assets and exit")
    parser.add_argument("--shard-count", type=int, default=30)
    parser.add_argument("--seed-base", type=int, default=60000)
    parser.add_argument(
        "--limited-interface", action="store_true", help="reproduce the historical independent pilot"
    )
    args = parser.parse_args()
    if args.prepare:
        prepare_fractures(args.root, args.private, args.seed_base, shard_count=args.shard_count)
    else:
        run(
            args.root,
            args.private,
            args.host,
            not args.limited_interface,
            args.trial_seconds,
            args.agents,
            args.graph,
            args.final_seconds,
            args.graph_file,
            args.graph_seed,
            args.summary_mode,
            args.request_revision,
        )
