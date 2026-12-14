"""Public team actions. No private ownership, reservations or solution keys here."""

from collections import defaultdict

from .verified_memory import LOCATIONS, ORDERS


def capabilities(obs):
    variants = []

    def add(verb, optional=(), **args):
        props = {"action": {"const": verb}}
        for k, spec in args.items():
            if isinstance(spec, dict):
                props[k] = spec
            elif spec:
                props[k] = {"enum": list(dict.fromkeys(spec))}
            elif k not in optional:
                return
        variants.append(
            dict(
                type="object",
                properties=props,
                required=[k for k in props if k not in optional],
                additionalProperties=False,
            )
        )

    held = [f for f, *_ in obs["held"]]
    vase = [f for f, *_ in obs["on_vase"]]
    groups = {str(s): tuple(g) for g in obs["bench_groups"] for s in g}
    partner = obs["collaboration"]
    neighbours = [partner["with"]] if partner else obs["neighbours"]
    closed = {f for pair in obs["seams"] for f in pair}
    sources = defaultdict(list)
    for f in held:
        shard = f.split(".")[0]
        sources[groups.get(shard, (int(shard),))].append(f)
    free = [f for f in held if f not in closed]
    if not partner:
        add("snap", source=free, target=vase)
        add("split", source=[s for s in groups if any(f.startswith(s + ".") for f in held)])
        for a, b in obs["seams"]:
            add("check", source=[a], target=[b])
            add("check", source=[b], target=[a])
    for group, faces in sources.items():
        other = [f for f in held if f not in faces]
        add("inspect_edges", source=faces, target=other + vase)
        if not partner:
            add("join", source=[f for f in faces if f in free], target=[f for f in other if f in free])
    # A quote has exactly the same admissible pairs as its physical operation.
    for branch in list(variants):
        props = branch["properties"]
        verb = props["action"]["const"]
        if verb in ("inspect_edges", "join", "snap"):
            add("quote", operation=[verb], source=props["source"], target=props["target"])
    if obs.get("search_assistance") == "optional" and held:
        add(
            "browse",
            source=["all", *held],
            search_location=LOCATIONS,
            worksheet_order=ORDERS,
            offset={"type": "integer", "minimum": 0, "maximum": obs["worksheet"]["unmeasured_count"]},
        )
    if obs["communication"] == "silent" or not neighbours:
        return {"anyOf": variants}
    msg = dict(
        to=["all", *neighbours],
        message={"type": "string", "minLength": 1},
        relay_of=[e["message_id"] for e in obs["recent_events"] if "message_id" in e],
        disclose=held,
    )
    add("message", optional=("relay_of", "disclose"), **msg)
    if obs["communication"] == "messages":
        return {"anyOf": variants}
    if partner:
        add("end_collaboration")
    else:
        add(
            "request_collaboration",
            neighbour=neighbours,
            seconds={
                "anyOf": [{"type": "number", "exclusiveMinimum": 0, "maximum": 600}, {"const": "until_ended"}]
            },
        )
    shards = sorted({f.split(".")[0] for f in held})
    for verb in ("give", "request_give"):
        add(verb, source=shards, neighbour=neighbours)
    reports = obs["inventory_reports"]
    for n in neighbours:
        remote = reports[str(n)]
        add("request_receive", source=remote["shards"], neighbour=[n])
        for group, faces in sources.items():
            targets = [f for f in held + vase + remote["faces"] if int(f.split(".")[0]) not in group]
            add("request_compare", optional=("target",), source=faces, neighbour=[n], target=targets)
    for q in obs["requests"]:
        if q["requester"] not in neighbours:
            continue
        rid = [q["request"]]
        add("decline", request=rid)
        op = q["accept_action"]
        if op == "accept_compare" and len(q["pair"]) == 1:
            available = held + vase + reports[str(q["requester"])]["faces"]
            add(
                op,
                request=rid,
                target=[f for f in available if int(f.split(".")[0]) not in q["shown_shards"]],
            )
        elif op != "accept_collaboration" or not partner:
            add(op, request=rid)
    outgoing = [q["request"] for q in obs["outgoing_requests"]]
    add("withdraw", request=outgoing)
    if not held:
        add("wait_for_update", request=outgoing)
    return {"anyOf": variants}


def team_rules(obs):
    from .assembly_protocol import CURRENT_RULES, GOAL, RULES, SINGLE_GOAL, team_goal

    goal = (
        obs.get("objective")
        or obs.get("scoring")
        or (
            team_goal(obs["team_series_length"])
            if obs.get("team_series_length")
            else SINGLE_GOAL
            if obs.get("single_attempt")
            else GOAL
        )
    )
    rules = (
        RULES.split("You may discuss")[0].replace(GOAL, goal).replace("fit(source", "inspect_edges(source")
    )
    rules = rules.replace("up to 0.10", f"up to {obs.get('fit_noise', 0.1):.3g}")
    rules += CURRENT_RULES.split(" A helper")[0]
    rules += (
        " Use one command from the current schema. Choose any legal operands. The outcome is in "
        "action_history. Only successful snaps add pieces to the vase. All players see the open vase."
    )
    if obs.get("search_assistance") == "optional":
        rules += (
            " Worksheet rows are optional suggestions. Readings never restrict your choices. "
            "browse changes your view for 0.05 simulated seconds. Choose a source or all, sort, "
            "location priority and zero-based offset. Pages contain up to ten rows."
        )
    rules += (
        " quote(operation,source,target) gives a conditional time estimate for comparison or placement "
        "without making a test. It costs 0.05 seconds. Times can change when pieces move."
    )
    channel = obs.get("communication", "full")
    if channel == "silent":
        return rules + " All direct communication and exchanges are disabled."
    rules += (
        " Message one direct neighbour or all with up to 65 Mistral tokens for 0.05 seconds. "
        "Use disclose for a held face. Only typed references enter inventory_reports. "
        "A reported ID may become stale. Use relay_of for an incoming message ID."
    )
    if channel == "messages":
        return rules + " Joint operations and transfers are disabled."
    return (
        rules
        + " You may discuss"
        + RULES.split("You may discuss")[1].split("You may attach")[0]
        + (
            " For collaboration choose up to 600 seconds or until_ended. Acceptance books the selected "
            "participants for the next compatible opportunity, even while the requester is busy. "
            "A booking takes 0.05 seconds to register and commits both people until start or cancellation. "
            f"Requests expire after {obs.get('request_lifetime_s', 15):g} simulated seconds. "
            "withdraw cancels your pending request. With no held pieces wait_for_update listens for changes. "
            "peer_readings are attributed measurements from other players, separate from your own."
        )
    )
