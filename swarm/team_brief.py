"""Render the player-visible sections of the pinned team guide."""

from collections import Counter
from functools import cache
import json
from pathlib import Path
from string import Template

from .action_history import ActionHistory
from .messaging import HISTORY_KEY, RUN_KEY, compact_history

GUIDE = Path(__file__).resolve().parents[1] / "agents/team/README.md"


@cache
def sections(revision):
    if revision != 1:
        raise ValueError("unsupported team brief revision")
    parts = GUIDE.read_text().split("\n## ")[1:]
    result = {}
    for part in parts:
        name, body = part.split("\n", 1)
        if name in result or not body.strip():
            raise ValueError(f"invalid team guide section {name}")
        result[name] = Template(body.strip())
    return result


def objective(meta):
    """Use the same public endpoint for planning, decisions and reflection."""
    guide = sections(meta["brief_revision"])
    parts = []
    if "proposal_limit" in meta:  # Matched trials include this key in every budget mode.
        if meta.get("horizon_s"):
            parts.append(guide["Progress cutoff"].substitute(seconds=meta["horizon_s"]))
        elif meta["proposal_limit"] or meta.get("decision_budget"):
            shared = meta["proposal_limit"]
            key = "Shared decisions" if shared else "Individual decisions"
            parts.append(guide[key].substitute(limit=shared or meta["decision_budget"]))
            parts.append(guide["Decision cost"].substitute())
        else:
            parts.append(guide["Timed progress"].substitute())
    elif meta.get("single_attempt"):
        parts.append(guide["One attempt"].substitute())
    else:
        parts.append(guide["Series"].substitute(
            game=meta.get("iteration", 1), length=meta.get("team_series_length", 10)
        ))
    cutoff = meta.get("workbench_horizon_s")
    if cutoff is not None:
        parts.append(guide["Physical cutoff"].substitute(seconds=cutoff))
    if meta.get("decision_window_s") is not None:
        key = "Timed planning" if cutoff is not None else "Admission"
        parts.append(guide[key].substitute(window=meta["decision_window_s"]))
    return " ".join(parts)


def memory(meta):
    carry = meta.get("workbench_memory", meta.get("condition") == "strategy")
    return sections(meta["brief_revision"])["Carry" if carry else "Fresh"].substitute()


def render(obs):
    guide = sections(obs["brief_revision"])
    parts = [
        "# Team objective", obs["scoring"], obs["memory_condition"],
    ]
    if obs["group_size"] > 1:
        parts.append(guide["Parallel work"].substitute())
    parts.extend([
        guide["Your turn"].substitute(),
        guide["Evidence and actions"].substitute(noise=obs["fit_noise"]),
    ])
    if obs["search_assistance"] == "optional":
        parts.append(guide["Worksheet"].substitute())
    if obs["communication"] == "silent" or not obs["neighbours"]:
        parts.append(guide["Local"].substitute())
    else:
        parts.append(guide["Messages"].substitute())
        if obs["communication"] == "full":
            parts.append(guide["Cooperation"].substitute(lifetime=obs["request_lifetime_s"]))
        else:
            parts.append(guide["Messages only"].substitute())
    parts.append(HISTORY_KEY + RUN_KEY)
    return "\n\n".join(parts)


def notebook(goal, phase, receipts):
    guide = sections(goal["brief_revision"])
    parts = [guide[{"before": "Plan", "after": "Reflect"}[phase]].substitute(),
             guide["Notebook"].substitute()]
    if goal["search_assistance"] == "optional":
        representation = "decimal string" if goal["notebook_revision"] >= 3 else "number"
        parts.append(guide["Settings"].substitute(representation=representation))
    if receipts:
        parts.append(guide["Citations"].substitute())
    return " ".join(parts)


def notebook_request(model, agent, previous, goal, events, phase):
    """Keep instructions for the notebook separate from the in-game command."""
    from .verified_memory import memory_schema, own_receipts, verify_terminal

    if phase == "after":
        verify_terminal(events, goal)
    receipts = own_receipts(events, agent)
    history = ActionHistory.from_events(events).view(agent)
    # Keep scheduler settings and diagnostic counters in the observer log.
    public = ("group_size", "neighbours", "correct", "total", "solve_seconds",
              "elapsed_sim_seconds", "stop")
    feedback = dict(
        phase=phase,
        mechanics=render(goal),
        team_score={k: goal[k] for k in public if k in goal},
        your_prior_summary=previous,
        outcomes=Counter(r["status"] for r in receipts.values()),
        action_history=compact_history(history, runs=True),
        task=sections(goal["brief_revision"])["Plan cue" if phase == "before" else "Reflection cue"].substitute(),
    )
    return {
        "model": model,
        "stream": False,
        "options": dict(temperature=0, num_predict=-1, seed=42, num_ctx=32768),
        "format": memory_schema(receipts, goal["notebook_revision"], goal["search_assistance"]),
        "messages": [
            {"role": "system", "content": notebook(goal, phase, receipts)},
            {"role": "user", "content": json.dumps(feedback, separators=(",", ":"))},
        ],
    }, receipts


def labels(meta, plans):
    """Annotate results with the controller and initial sort in player order."""
    if "brief_revision" not in meta:
        return {}
    orders = []
    if meta["search_assistance"] == "optional":
        for plan in plans:
            line = plan.partition("\n")[0]
            if line.startswith("Next search settings "):
                orders.append(json.loads(line.removeprefix("Next search settings "))["worksheet_order"])
            else:
                orders.append(None)
    return dict(policy=meta.get("policy") or "model", brief_revision=meta["brief_revision"],
                search_assistance=meta["search_assistance"], initial_worksheet_orders=orders)
