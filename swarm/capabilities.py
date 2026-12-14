"""Public team actions. No private ownership, reservations or solution keys here."""

from collections import defaultdict

from . import messaging
from .verified_memory import LOCATIONS, ORDERS
from .search_workspace import available_seams, placement_filter


def navigation_options(obs, add):
    """Disjoint integer ranges exclude empty sources, wraparound and the active page."""
    page = obs["page"]
    counts = obs["worksheet"]["source_counts"]
    others = defaultdict(list)
    for source, count in counts.items():
        if source != page["source"]:
            others[count].append(source)
    def offer(sources, locations, orders, start, stop):
        if start < stop:
            add("browse", source=sources, search_location=locations, worksheet_order=orders,
                offset={"type": "integer", "minimum": start, "maximum": stop - 1})

    if "unchanged_views" in obs["worksheet"]:
        # Group equivalent filters so the grammar scales with distinct ranges,
        # not with the number of unmeasured pairs.
        blocked = {(s, loc, order): off for s, loc, order, off in obs["worksheet"]["unchanged_views"]}
        affected = {s for s, _, _ in blocked}
        buckets = defaultdict(list)
        for source, count in counts.items():
            if source not in affected:
                buckets[count, None, (None,) * len(ORDERS)].append(source)
                continue
            for location in LOCATIONS:
                offsets = tuple(blocked.get((source, location, order)) for order in ORDERS)
                buckets[count, location, offsets].append(source)
        for (count, location, offsets), sources in buckets.items():
            for off in dict.fromkeys(offsets):
                orders = [o for o, n in zip(ORDERS, offsets) if n == off]
                offer(sources, [location] if location else LOCATIONS, orders, 0, count if off is None else off)
                if off is not None:
                    offer(sources, [location], orders, off + 1, count)
        return

    for count, sources in others.items():
        offer(sources, LOCATIONS, ORDERS, 0, count)
    source = [page["source"]]
    count = counts.get(source[0], 0)
    location, order = page["search_location"], page["worksheet_order"]
    offer(source, [v for v in LOCATIONS if v != location], ORDERS, 0, count)
    offer(source, [location], [v for v in ORDERS if v != order], 0, count)
    offer(source, [location], [order], 0, page["offset"])
    offer(source, [location], [order], page["offset"] + 1, count)


def capabilities(obs):
    handoffs = obs.get("handoff_revision") == 1
    threaded = obs.get("messaging_revision") == 2
    pending = obs.get("outgoing_requests", []) if threaded else []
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
    neighbours = [partner["with"]] if partner and not handoffs else obs["neighbours"]
    if handoffs:
        add("standby")
    closed = {f for pair in obs["seams"] for f in pair}
    sources = defaultdict(list)
    for f in held:
        shard = f.split(".")[0]
        sources[groups.get(shard, (int(shard),))].append(f)
    free = [f for f in held if f not in closed]
    guarded = obs.get("decision_revision") == 2
    allowed_pairs = placement_filter(obs)

    def placement(verb, sources, targets):
        for batch, allowed in allowed_pairs(sources, targets):
            add(verb, source=batch, target=allowed)

    if not partner:
        placement("snap", free, vase)
        add("split", source=[s for s in groups if any(f.startswith(s + ".") for f in held)])
        for a, b in (available_seams(obs) if guarded else obs["seams"]):
            add("check", source=[a], target=[b])
            add("check", source=[b], target=[a])
    for group, faces in sources.items():
        other = [f for f in held if f not in faces]
        add("inspect_edges", source=faces, target=other + vase)
        if not partner:
            placement("join", [f for f in faces if f in free], [f for f in other if f in free])
    # A quote has exactly the same admissible pairs as its physical operation.
    for branch in list(variants):
        props = branch["properties"]
        verb = props["action"]["const"]
        if verb in ("inspect_edges", "join", "snap"):
            add("quote", operation=[verb], source=props["source"], target=props["target"])
    if obs.get("search_assistance") == "optional" and held and obs.get("interface_revision") == 3:
        navigation_options(obs, add)
    elif obs.get("search_assistance") == "optional" and held:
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
        relay_of=[e["message_id"] for e in [*obs.get("earlier_messages", []), *obs["recent_events"]] if "message_id" in e],
        disclose=held,
    )
    add("message", optional=("relay_of", "disclose"), **msg)
    if obs["communication"] == "messages":
        return {"anyOf": variants}
    if partner:
        add("end_collaboration")
    elif threaded:
        for n in neighbours:
            active = [q for q in pending if q["recipient"] == n and q["kind"] == "request_collaboration"]
            if handoffs and active:
                continue
            durations = messaging.durations_except(active, whole_seconds=obs.get("interface_revision") == 3)
            if durations["anyOf"]:
                add("request_collaboration", neighbour=[n], seconds=durations)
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
        if threaded and verb == "request_give":
            for n in neighbours:
                blocked = {str(q["shard"]) for q in pending if q["kind"] == verb and q["recipient"] == n}
                add(verb, source=[s for s in shards if s not in blocked], neighbour=[n])
        else:
            add(verb, source=shards, neighbour=neighbours)
    reports = obs["inventory_reports"]
    for n in neighbours:
        if handoffs and not any(q["kind"] == "request_piece" and q["recipient"] == n for q in pending):
            add("request_piece", neighbour=[n])
        remote = reports[str(n)]
        blocked = {str(q["shard"]) for q in pending if q["kind"] == "request_receive" and q["recipient"] == n}
        add("request_receive", source=[s for s in remote["shards"] if str(s) not in blocked], neighbour=[n])
        if partner and partner["with"] != n:
            continue
        for group, faces in sources.items():
            targets = [f for f in held + vase + remote["faces"] if int(f.split(".")[0]) not in group]
            for batch, available, open_ended in messaging.comparison_options(faces, targets, n, pending):
                add("request_compare", optional=("target",) if open_ended else (),
                    source=batch, neighbour=[n], target=available)
    for q in obs["requests"]:
        if q["requester"] not in neighbours:
            continue
        rid = [q["request"]]
        add("decline", request=rid)
        op = q["accept_action"]
        if handoffs and q["kind"] == "request_piece":
            add("accept_transfer", request=rid, source=shards)
        elif partner and partner["with"] != q["requester"] and op == "accept_compare":
            continue
        elif op == "accept_compare" and len(q["pair"]) == 1:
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
    if not held or threaded:
        add("wait_for_update", request=outgoing)
    return {"anyOf": variants}


def team_rules(obs):
    if "brief_revision" in obs:
        from .team_brief import render
        return render(obs)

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
    if obs.get("messaging_revision") == 2:
        rules += " " + messaging.HISTORY_KEY
        if obs.get("decision_revision") == 2:
            rules += messaging.RUN_KEY
            rules += (" A completed failed snap or join rules out that face pair in either direction."
                      " A rejection before testing gives no verdict. Higher readings are stronger evidence."
                      " Each seam can be checked once. Teammates can act simultaneously."
                      " Action order and inventory IDs carry no preference.")
        rules += (" recent_events is your ordered batch since your last successful decision call. "
                  "earlier_messages keeps previous peer messages available for relay.")
    handoffs = obs.get("handoff_revision") == 1
    if handoffs:
        rules += (" standby() pauses with or without pieces until an inbox item, delivery or vase placement."
                  " It costs one decision and 0.05 seconds. If everyone stands by with no future update, play ends.")
    revised = obs.get("interface_revision") == 3
    if revised:
        rules += (" Use the actions list for this turn. A visible worksheet is already open."
                  " Browse only to navigate. It never measures or places a piece."
                  " Each inspection, snap or join requires its own command."
                  if obs.get("search_assistance") == "optional" else " Use the actions list for this turn.")
        if "team_proposals_remaining" in obs:
            rules += " team_proposals_remaining is shared and includes this simultaneous round."
        if not obs.get("neighbours"):
            return rules + " You have no connected players. Work locally with your own pieces and the vase."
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
    if handoffs:
        rules += (
            " Even with an empty bench, request_piece(neighbour) asks for any piece without knowing an ID."
            " The holder chooses accept_transfer(request,source) with a held shard ID, or decline(request)."
            " Send a message to discuss sorting similar pieces or dividing work."
            " give(source,neighbour) drops a shard and its joined group on their bench without a reply."
            " Only the carrier moves. The receiver can keep working and gains the pieces at delivery."
            " request_give and request_receive concern specific shards and use accept_transfer(request)."
            " Messages and handoffs remain available to all direct neighbours during collaboration."
            " Only one outgoing collaboration proposal per neighbour can be pending."
        )
    wait_rule = (" An open request has a stable ID. Check requests and outgoing_requests for its status. "
                 "Sending it again is unnecessary. You can act locally, withdraw it, send new information, "
                 "or explicitly wait_for_update(request) for inbox or vase changes."
                 if obs.get("messaging_revision") == 2 else
                 " With no held pieces wait_for_update listens for changes.")
    if obs.get("decision_revision") == 2:
        rules = rules.replace(" Send a message to discuss sorting similar pieces or dividing work.",
                              " Messages and transfers need no exclusive agreement."
                              " An active agreement disables snap, join, split and check until it ends.")
    return (
        rules
        + " You may discuss"
        + RULES.split("You may discuss")[1].split("You may attach")[0]
        + (
            (" For collaboration choose 1 to 600 whole seconds or until_ended." if revised else
             " For collaboration choose up to 600 seconds or until_ended.")
            + (" Comparisons and collaboration book both players. Transfers book only the carrier."
               " Registration costs 0.05 seconds. "
               if handoffs else " Acceptance books the selected participants for the next compatible opportunity, even while the requester is busy. "
               "A booking takes 0.05 seconds to register and commits both people until start or cancellation. ")
            + f"Requests expire after {obs.get('request_lifetime_s', 15):g} simulated seconds. "
            "withdraw cancels your pending request." + wait_rule + " "
            "peer_readings are attributed measurements from other players, separate from your own."
        )
    )
