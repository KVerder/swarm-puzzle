"""An agent can cite a completed event. Its own receipts determine every historical assertion."""

from collections import Counter
import json

from .events import completed_actions
from .action_contract import receipt, receipt_validator, valid_command

ORDERS = ("nearest public dimensions", "one source at a time", "inventory order")
LOCATIONS = ("vase first", "bench first", "both locations")


def own_receipts(events, agent):
    if events:
        completed_actions(events[0], events)
    decisions = {}
    receipts = {}
    pending = set()
    for event in events:
        if event["type"] == "request_status" and event["status"] in ("expired", "stale", "withdrawn", "closed"):
            pending.discard(event["request"])
        if event["type"] == "scheduled" and event.get("kind") in (
            "accept_compare",
            "decline",
            "accept_transfer",
            "accept_collaboration",
        ):
            pending.discard(event["request"])
        if event["type"] == "completed" and "request_kind" in event:
            pending.add(event["request"])
        if event.get("agent") != agent:
            continue
        if event["type"] == "decision":
            decisions[event["decision_id"]] = event["reply"]
        if event["type"] != "completed":
            continue
        row = event["receipt"]
        receipt_validator().validate(row)
        event_id = row["event_id"]
        command = decisions.get(event["decision_id"])
        if command is None or event_id in receipts:
            raise ValueError("unattributed or duplicate completion")
        kind = row["kind"]
        command_verb = command.get("action")
        if kind == "communicate":
            command_verb_ok = command_verb == "message"
        elif kind == "message":
            command_verb_ok = (
                command_verb == "message" and command.get("message") == event["text"]
            )
        else:
            command_verb_ok = command_verb == kind
        if not command_verb_ok or command.get("execute") is False:
            raise ValueError("receipt conflicts with the actor's command or consent")
        elected_notice = command_verb in ("follow_request", "wait_for_update", "standby") or command.get("after_delivery") == "notify_on_change"
        if bool(event.get("notify_on_change")) != elected_notice:
            raise ValueError("decision schedule differs from the actor's election")
        if kind in ("fit", "inspect_edges", "snap", "join", "check"):
            if [command.get("source"), command.get("target")] != event.get("pair"):
                raise ValueError("receipt operands differ from the actor's choice")
        if kind.startswith("request_"):
            if command["neighbour"] != event["recipient"]:
                raise ValueError("request addressed to the wrong neighbour")
            if kind == "request_compare" and event["pair"] != [
                command[k] for k in ("source", "target") if k in command
            ]:
                raise ValueError("request showed a different edge")
        if "request" in command and command["request"] != event.get("request"):
            raise ValueError("answered a different request")
        if kind == "accept_transfer" and "source" in command and str(event["shard"]) != command["source"]:
            raise ValueError("transferred a different shard than the holder chose")
        if kind in ("give", "split", "request_give", "request_receive") and str(
            event["shard"]
        ) != str(command["source"]):
            raise ValueError("handled a different shard")
        if kind == "request_collaboration" and command["seconds"] != event["seconds"]:
            raise ValueError("proposed a different collaboration duration")
        gained = (
            1 + len(event.get("followers", {}))
            if event["kind"] == "snap" and event["result"] is True
            else 0
        )
        expected = receipt(event, event.get("result"), gained)
        # The environment explicitly distinguishes a delivered late reminder.
        if (
            expected.get("status") == "reminder_delivered"
            and event["request"] not in pending
        ):
            expected["status"] = "already_resolved"
        if expected != row:
            raise ValueError("claim evidence differs from the executed event")
        receipts[event_id] = row
    return receipts


def memory_schema(receipts, revision=1, assistance=None):
    properties = {
        "worksheet_order": {"enum": list(ORDERS)},
        "search_location": {"enum": list(LOCATIONS)},
        "test_at_or_above": {"type": "number", "minimum": 0, "maximum": 1},
    }
    if revision >= 3:
        # Ollama constrains string grammars but can emit out-of-range JSON numbers.
        properties["test_at_or_above"] = {"type": "string", "pattern": r"^(0(\.[0-9]+)?|1(\.0+)?)$"}
    if assistance == "off":
        properties = {}
    if revision >= 2:
        properties["future_plan"] = {"type": "string", "maxLength": 480}
    if receipts:
        properties["cite_events"] = {
            "type": "array",
            "items": {"type": "integer", "enum": list(receipts)},
        }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def verified_entry(choice, receipts, score, phase):
    if not valid_command(choice, memory_schema(receipts, score.get("notebook_revision", 1), score.get("search_assistance"))):
        raise ValueError("unsupported notebook claim, citation or strategy setting")
    lines = []
    if score.get("search_assistance") != "off":
        policy = {k: choice[k] for k in ("worksheet_order", "search_location", "test_at_or_above")}
        if score.get("notebook_revision", 1) >= 3:
            policy["test_at_or_above"] = float(policy["test_at_or_above"])
        lines.append("Next search settings " + json.dumps(policy, separators=(",", ":")))
    if "future_plan" in choice:
        lines.append("Private future plan (unverified) " + json.dumps(choice["future_plan"]))
    if phase == "after":
        counts = Counter(r["kind"] for r in receipts.values())
        lines.append("Own completed actions " + json.dumps(counts, sort_keys=True))
        for op in ("snap", "join"):
            attempts = [r for r in receipts.values() if r["kind"] == op]
            rejected = set()
            retries = 0
            for r in attempts:
                if not r["exact_match"]:
                    pair = frozenset(r["pair"])
                    retries += pair in rejected
                    rejected.add(pair)
            lines.append(
                f"Own {op} attempts {len(attempts)}, successes {sum(r['exact_match'] for r in attempts)}, "
                f"failures {sum(not r['exact_match'] for r in attempts)}, known-failure retries {retries}."
            )
        lines.append(
            f"Team result {score['correct']}/{score['total']} loose pieces attached. "
            f"Elapsed {score['elapsed_sim_seconds']} s. Solve time {score['solve_seconds']}."
        )
        for event_id in dict.fromkeys(choice.get("cite_events", [])):
            row = receipts[event_id]
            lines.append(
                f"Own receipt {row['decision_id']} / event {event_id} "
                + json.dumps(row, separators=(",", ":"))
            )
    return "\n".join(lines)


def grade_note(choice, receipts, score, phase):
    """Keep invalid citations in the observer packet, never in player memory."""
    if not isinstance(choice, dict) or not isinstance(
        choice.get("cite_events", []), list
    ):
        raise ValueError("malformed strategy response")
    citations = choice.get("cite_events", [])
    rejected = [
        event for event in citations if type(event) is not int or event not in receipts
    ]
    if rejected:
        choice = {
            **choice,
            "cite_events": [
                event for event in citations if type(event) is int and event in receipts
            ],
        }
    return verified_entry(choice, receipts, score, phase), rejected


def notebook_response(raw_text, receipts, score, phase, previous):
    """An invalid reflection still leaves an auditable result and the prior plan."""
    try:
        note, rejected = grade_note(json.loads(raw_text), receipts, score, phase)
    except ValueError:
        if phase != "after":
            raise
        policy = {} if score.get("search_assistance") == "off" else json.loads(
            previous.splitlines()[0].removeprefix("Next search settings ")
        )
        if "test_at_or_above" in policy and score.get("notebook_revision", 1) >= 3:
            from decimal import Decimal
            policy["test_at_or_above"] = format(Decimal(str(policy["test_at_or_above"])), "f")
        choice = {**policy, **({"cite_events": []} if receipts else {})}
        if score.get("notebook_revision", 1) >= 2:
            prefix = "Private future plan (unverified) "
            choice["future_plan"] = next((json.loads(line[len(prefix):]) for line in previous.splitlines()
                                          if line.startswith(prefix)), "")
        note = verified_entry(choice, receipts, score, phase)
        note += (
            "\nNo valid new strategy was recorded. The pre-game settings were retained."
        )
        return note, {"strategy_source": "retained_pretrial_plan"}
    return note, {"rejected_citations": rejected} if rejected else {}


def verify_terminal(events, score):
    """Do not let a plan, prediction or elapsed clock stand in for a completed solve."""
    end = events[-1]
    if end["type"] != "final" or any(
        score[k] != end[k]
        for k in ("correct", "total", "elapsed_sim_seconds", "solve_seconds", "stop")
    ):
        raise ValueError("score differs from terminal ledger")
    attached = set()
    last_placement = None
    for event in events:
        if (
            event["type"] == "completed"
            and event["kind"] == "snap"
            and event["result"] is True
        ):
            members = {event["shard"], *map(int, event.get("followers", {}))}
            if attached & members:
                raise ValueError("piece attached more than once")
            attached.update(members)
            last_placement = round(event["end"], 6)
    loose = set(map(int, events[0]["ownership"]))
    total = len(loose)
    if (
        not attached <= loose
        or end["total"] != total
        or end["correct"] != len(attached)
        or (end["solve_seconds"] is not None) != (len(attached) == total)
        or (attached == loose and end["solve_seconds"] != last_placement)
    ):
        raise ValueError("terminal attachment claim differs from completed snaps")


def verify_packet(packet, events, agent, score, phase, goal=None):
    """Reconstruct a notebook entry from the same player's completed events."""
    if packet["agent"] != agent or packet["phase"] != phase:
        raise ValueError("notebook author or phase mismatch")
    from .action_history import ActionHistory
    from .solo_turn import compact_history

    feedback = json.loads(packet["request"]["messages"][-1]["content"])
    expected = ActionHistory.from_events(events).view(agent)
    if feedback["team_score"].get("combined_solo_turn"):
        expected = compact_history(expected)
    delivered = feedback["action_history"]
    if goal and goal.get("messaging_revision") == 2:
        from .messaging import expand_history
        delivered = expand_history(delivered)
    if delivered != expected:
        raise ValueError("notebook prompt differs from player's actual action history")
    receipts = own_receipts(events, agent)
    if phase == "after":
        verify_terminal(events, score)
    if goal is not None:
        from scripts.paired_trials import reflection_request
        actual = {**({k:v for k,v in events[-1].items() if k != "type"} if phase=="after" else {}), **goal}
        request, _ = reflection_request(agent, feedback["your_prior_summary"], actual, events, phase, True, True, True)
        if packet["request"] != request:
            raise ValueError("notebook request differs from the trial contract")
        score = actual
    elif (feedback["team_score"].get("notebook_revision", 1) >= 2
          or "future_plan" in packet["request"].get("format", {}).get("properties", {})):
        raise ValueError("missing trusted notebook contract")
    else:
        score = dict(score, notebook_revision=1)
    if packet["request"].get("format") != memory_schema(receipts, score["notebook_revision"], score.get("search_assistance")):
        raise ValueError("notebook offered an unsupported citation")
    note, flags = notebook_response(
        packet["response"]["message"]["content"],
        receipts,
        score,
        phase,
        feedback.get("your_prior_summary", ""),
    )
    observed = {
        key: packet[key]
        for key in ("rejected_citations", "strategy_source")
        if key in packet
    }
    if note != packet["strategy"] or flags != observed:
        raise ValueError("notebook differs from verified history")
    return note


def read_verified_skill(group, agent, scores):
    return read_verified_skills(group, [agent], scores)[0]


def read_verified_skills(group, agents, scores):
    """Read each game log once and independently verify every requested actor's notebook."""
    from .skill_notes import skill_entry, skill_path

    notebooks = {a: f"# Vase repair skill · agent {a}\n" for a in agents}
    for iteration, score in enumerate(scores, 1):
        if score["trial"] != iteration:
            raise ValueError("missing or out-of-order iteration")
        label = f"{iteration:02}"
        with (group / f"trial-{label}.jsonl").open() as stream:
            events = [json.loads(line) for line in stream]
        plans = json.loads((group / f"before-{label}.json").read_text())
        reflections = json.loads((group / f"strategy-{label}.json").read_text())
        if events[0].get("manifest",{}).get("scheduler_revision")==2:
            from scripts.team_audit import verify_ledger
            verify_ledger(group / "calls.jsonl",events,plans,reflections)
        for agent, previous in notebooks.items():
            plan = plans[agent]
            reflection = reflections[agent]
            before_prompt = json.loads(plan["request"]["messages"][-1]["content"])
            after_prompt = json.loads(reflection["request"]["messages"][-1]["content"])
            prior = "" if iteration == 1 else previous
            if before_prompt["your_prior_summary"] != prior or after_prompt["your_prior_summary"] != plan["strategy"]:
                raise ValueError("previous strategy was not the verified actor notebook or plan")
            from .team import player_goal
            goal = player_goal(events[0],agent)
            before = verify_packet(plan, [], agent, score, "before", goal)
            after = verify_packet(reflection, events, agent, score, "after", goal)
            notebooks[agent] = previous + skill_entry(iteration, before, after)
    for agent, expected in notebooks.items():
        if skill_path(group, agent).read_text() != expected:
            raise ValueError("carry-forward skill differs from the actor's verified entries")
    return list(notebooks.values())
