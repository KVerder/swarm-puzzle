"""Reproducible study cells. A block shares non-treatment random draws."""

import json
import os
import random
import sys
from hashlib import sha256
from pathlib import Path

import networkx as nx

from .graphs import prescribed_graph


def digest(data):
    return sha256(data).hexdigest()


def identity(settings):
    root = Path(__file__).resolve().parents[1]
    modules = [
        *sorted((root / "swarm").glob("*.py")),
        *(
            root / "scripts" / name
            for name in (
                "logical_pilot.py",
                "diagnostic_trial.py",
                "paired_trials.py",
                "network_study.py",
                "validity_baselines.py",
                "team_audit.py",
                "check_paired_trials.py",
            )
        ),
        root / "uv.lock",
        root / "agents/solo/README.md",
        root / "agents/team/README.md",
    ]
    return dict(
        settings=settings,
        sources={
            str(p.relative_to(root)): digest(p.read_bytes()) for p in modules if "Conflict" not in p.name
        },
        python=sys.version,
        inference={
            k: os.getenv(k) for k in ("OLLAMA_NUM_PARALLEL", "OLLAMA_KV_CACHE_TYPE", "OLLAMA_FLASH_ATTENTION")
        },
    )


def pin(path, settings, resume=False):
    if "cells" in settings:
        from .team import matched_profile
        profile = matched_profile(settings["assistance"], settings.get("notebook_revision", 3))
        settings = dict(settings, protocol=profile)
    data = json.dumps(identity(settings), sort_keys=True, indent=2)
    if resume:
        if not path.exists() or data != path.read_text():
            raise ValueError("series identity changed or missing, start a new series")
    else:
        with path.open("x") as stream:
            stream.write(data)
    return digest(data.encode())


def draws(n, block):
    def seed(key):
        return int(digest(f"{block}/{key}".encode())[:8], 16)

    def permutation(key):
        ids = list(range(n))
        random.Random(seed(key)).shuffle(ids)
        return ids

    return dict(
        deal_order=permutation("deal_order"),
        seats=permutation("seats"),
        **{key + "_seed": seed(key) for key in ("deal", "noise", "tie", "pose", "model")},
    )


def metrics(graph):
    return dict(
        edges=graph.number_of_edges(),
        density=nx.density(graph),
        degrees=[graph.degree(i) for i in range(len(graph))],
        components=nx.number_connected_components(graph),
        clustering=nx.average_clustering(graph),
        path_length=nx.average_shortest_path_length(graph) if nx.is_connected(graph) else None,
    )


def cells(n, block, degrees=(4, 6)):
    """Match degree sequences exactly, including a silent control per network."""
    rng = random.Random(block)
    ids = list(range(n))
    rng.shuffle(ids)
    result = []
    for k in degrees:
        if k < 2 or k % 2 or k >= n:
            raise ValueError("choose a feasible even lattice degree below the group size")
        lattice = nx.watts_strogatz_graph(n, k, 0)
        for _ in range(100):
            regular = nx.random_regular_graph(k, n, seed=rng)
            if nx.is_connected(regular) and not nx.is_isomorphic(regular, lattice):
                break
        else:
            raise ValueError("no distinct connected regular graph found for this degree")
        for name, g in (("lattice", lattice), ("random_regular", regular)):
            edges = sorted(sorted([ids[u], ids[v]]) for u, v in g.edges)
            graph = prescribed_graph(n, edges)
            if not nx.is_connected(graph) or set(dict(graph.degree()).values()) != {k}:
                raise ValueError("unmatched graph")
            for channel in ("silent", "messages", "full"):
                result.append(
                    dict(
                        block=block,
                        agents=n,
                        family=name,
                        degree=k,
                        graph_edges=edges,
                        communication=channel,
                        metrics=metrics(graph),
                        **draws(n, block),
                    )
                )
    rng.shuffle(result)
    return result


def outcomes(records):
    """Observer-only progress and request funnel. Never infer purpose from later use."""
    chains = {}
    milestones = {}
    total = records[-1]["total"]
    attached = 0
    errors = 0
    for e in records:
        if e["type"] == "completed":
            if "request_kind" in e:
                chains[e["request"]] = dict(delivered=e["end"], visible_turns=0, attempts=0)
            if e["kind"] in ("snap", "join") and not e["result"]:
                errors += 1
            if e["kind"] == "snap" and e["result"]:
                attached += 1 + len(e.get("followers", {}))
                for pct in (10, 25, 50, 75, 100):
                    if attached * 100 >= total * pct:
                        milestones.setdefault(str(pct), e["end"])
        elif e["type"] == "decision":
            obs = e["observation"]
            for q in obs["requests"]:
                chain = chains[q["request"]]
                chain.setdefault("first_visible", e["time"])
                chain["visible_turns"] += 1
                options = e["reply"].get("_audit", {}).get("request", {}).get("format", {})
                if any(
                    branch["properties"]["action"]["const"] == q["accept_action"]
                    and q["request"] in branch["properties"]["request"]["enum"]
                    for branch in options.get("anyOf", [])
                ):
                    chain.setdefault("first_offered", e["time"])
                if e["reply"]["action"] == q["accept_action"] and e["reply"]["request"] == q["request"]:
                    chain["attempts"] += 1
            for reading in obs["peer_readings"]:
                chain = chains[reading["request"]]
                chain.setdefault("result_visible", e["time"])
                cmd = e["reply"]
                if {cmd.get("source"), cmd.get("target")} == set(reading["pair"]):
                    chain.setdefault("pair_selected_later", e["time"])
        elif e["type"] == "request_status":
            chain = chains[e["request"]]
            chain[e["status"]] = e["time"]
            if e["status"] == "started":
                chain["queue_s"] = e["time"] - chain["queued"]
    if attached != records[-1]["correct"]:
        raise ValueError("progress differs from final score")
    return dict(requests=chains, milestones_s=milestones, wrong_tests=errors)


def trajectory_digest(records):
    """Semantic decisions, observations and effects, excluding backend and wall timings."""
    normalized = []
    for e in records[1:]:
        item = {k: v for k, v in e.items() if k not in ("attempt", "wall_seconds")}
        if "unadmitted" in item:
            # UUIDs, timing and raw backend packets are not physical transitions.
            item["unadmitted"] = [a["identity"] for a in item["unadmitted"]]
        if "reply" in item:
            item["reply"] = {k: v for k, v in item["reply"].items() if k != "_audit"}
        normalized.append(item)
    return digest(json.dumps(normalized, sort_keys=True).encode())


def exposure(records):
    """Keep compute attempts separate from participation and executable decisions."""
    from collections import Counter

    meta = records[0]["manifest"]
    end = records[-1]
    attempts = Counter({i: 0 for i in range(records[0]["agents"])})
    admitted = set()
    failures = Counter()
    suspended = []
    decoded = 0
    diagnostics = []
    for e in records:
        if e["type"] in ("decision", "model_error"):
            attempts[e["agent"]] += 1
            decoded += e["type"] == "decision"
            packet = e.get("attempt", e.get("reply", {}).get("_audit", {}))
            if packet:
                diagnostics.append(packet)
            if e["type"] == "model_error":
                failures[packet.get("failure_kind", "backend")] += 1
        elif e["type"] == "scheduled":
            admitted.add(e["decision_id"])
        elif e["type"] == "suspended":
            suspended.append(e["agent"])
    cap = meta.get("proposal_limit")
    each = meta.get("decision_budget")
    stop = end["stop"]
    if cap:
        complete = stop == "sample_complete" and sum(attempts.values()) == cap
    elif each:
        complete = stop == "decision_budget" and all(n == each for n in attempts.values())
    elif meta.get("horizon_s"):
        complete = stop == "horizon"
    else:
        complete = stop == "wall_deadline"
    attempted = sum(attempts.values())
    if attempted != end["decisions"]:
        raise ValueError("attempt count differs from score")
    errors = sum(failures.values())
    latencies = [p["seconds"] for p in diagnostics if "seconds" in p]
    return dict(
        exposure_ok=bool((complete or stop == "solved" or
                          (stop == "all_idle" and meta.get("handoff_revision") == 1))
                         and admitted and not errors and not suspended),
        model_errors=errors,
        failure_kinds=failures,
        suspended=suspended,
        decoded=decoded,
        executable=len(admitted),
        opportunities=attempts,
        largest_actor_share=max(attempts.values()) / attempted if attempted else None,
        retry_agent_seconds=sum(e["eligible"] - e["time"] for e in records if e["type"] == "retry"),
        latency_mean_s=sum(latencies) / len(latencies) if latencies else None,
        max_prompt_tokens=max(
            (p.get("response", {}).get("prompt_eval_count") or 0 for p in diagnostics), default=None
        ),
        action_mix=Counter(e["reply"]["action"] for e in records if e["type"] == "decision"),
        trajectory=trajectory_digest(records),
    )
