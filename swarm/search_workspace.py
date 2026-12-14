"""Public comparison worksheet. Rows use only dimensions and receipts visible to this player."""

import json
import math


def worksheet(obs):
    plan = obs["strategy"].splitlines()[0]
    settings = json.loads(plan.removeprefix("Next search settings "))
    page = obs.get("page", {})
    navigation = obs.get("interface_revision") == 3
    if navigation and not page:
        page.update(source="all", offset=0, search_location=settings["search_location"],
                    worksheet_order=settings["worksheet_order"])
    counts = {}
    settings.update(page)
    if page.get("source", "all") not in ("all", *(f[0] for f in obs["held"])):
        settings["source"] = page["source"] = "all"
        page["offset"] = 0
    offset = page.get("offset", 0)
    vase = {r[0] for r in obs["on_vase"]}
    closed = {f for p in obs["seams"] for f in p}
    failed = {frozenset(p) for p in obs["own_failed_snaps"]}
    for row in obs["action_history"]["records"]:
        failed.update(
            frozenset(e["pair"]) for e in row["events"] if e.get("exact_match") is False
        )
    readings = {frozenset((a, b)): v for a, b, v in obs["own_fit_readings"]}
    groups = {str(s): tuple(g) for g in obs["bench_groups"] for s in g}
    new, measured, seen = [], [], set()
    for a, area, perim in obs["held"]:
        if a in closed:
            continue
        x = a.split(".")[0]
        for b, area_b, perim_b in obs["on_vase"] + obs["held"]:
            key = frozenset((a, b))
            y = b.split(".")[0]
            if (
                b in closed
                or x == y
                or key in seen
                or key in failed
                or (x in groups and groups[x] == groups.get(y))
            ):
                continue
            seen.add(key)
            location = "vase" if b in vase else "bench"
            priority = settings["search_location"] not in (
                "both locations",
                location + " first",
            )
            if key in readings:
                measured.append((readings[key], a, b, location))
            else:
                gap = abs(math.log(max(area, 0.001) / max(area_b, 0.001))) + abs(
                    math.log(max(perim, 0.001) / max(perim_b, 0.001))
                )
                order = settings["worksheet_order"]
                ranks = (
                    (gap, a, b)
                    if order == "nearest public dimensions"
                    else (a, gap, b)
                    if order == "one source at a time"
                    else (a, b)
                )
                if navigation:
                    for face in ("all", a, b):
                        counts[face] = counts.get(face, 0) + 1
                source = page.get("source", "all")
                if source in ("all", a, b):
                    new.append(((priority, ranks), a, b, location))
    if "offset" in page and offset >= len(new):
        offset = page["offset"] = 0
    if obs.get("verified_memory", 0) >= 2:
        return {
            "unmeasured_count": len(new),
            **({"source_counts": {k: counts[k] for k in ("all", *(f[0] for f in obs["held"]))
                                  if k in counts}} if navigation else {}),
            "test_at_or_above": settings["test_at_or_above"],
            "exact_failures": [
                sorted(pair) for pair in sorted(failed, key=lambda k: sorted(k))
            ],
            "unmeasured_rows": [
                {"pair": a + ">" + b, "target_location": loc}
                for _, a, b, loc in sorted(new)[offset:offset+10]
            ],
            "measured_rows": [
                {"pair": a + ">" + b, "target_location": loc, "similarity": v}
                for v, a, b, loc in sorted(measured, reverse=True)
            ],
        }
    return {
        "unmeasured_rows": [[a, b, loc] for _, a, b, loc in sorted(new)[:10]],
        "unmeasured_count": len(new),
        "measured_rows": [
            [a, b, loc, reading]
            for reading, a, b, loc in sorted(measured, reverse=True)
        ],
        "exact_failures": [
            sorted(pair) for pair in sorted(failed, key=lambda k: sorted(k))
        ],
        "test_at_or_above": settings["test_at_or_above"],
    }


GUIDE = """
Work from your own comparison worksheet. An unmeasured row gives [held face, target face, location].
Your chosen sort uses inventory dimensions only. The first ten rows are displayed. You may name ANY other legal pair.
A measured row gives [held face, target face, location, similarity]. Higher similarity means better fit.
When a measured pair meets your chosen threshold, copy BOTH face IDs from that row together. Use snap for a vase
target or join for a bench target. An exact failure permanently rules out that pair. Otherwise inspect a new pair
you choose. Check has a different purpose: examining an existing seam. Only a successful snap increases the
number of pieces attached to the vase. There is no prize for repeating a failed experiment.
"""


def evidence_class(op, score, rejected, threshold):
    if op == "inspect_edges":
        return "inspect_unmeasured" if score is None else "reinspect_stable_reading"
    if rejected:
        return op + "_repeat_exact_failure"
    if score is None:
        return op + "_without_inspection"
    return op + ("_strong_reading" if score >= threshold else "_below_my_threshold")


def choice_schema(obs, canonical):
    """Partition legal commands by true public facts. No physical face pair is chosen here."""
    from collections import defaultdict

    measured = {frozenset((a, b)): v for a, b, v in obs["own_fit_readings"]}
    failed = {frozenset(pair) for pair in obs["worksheet"]["exact_failures"]}
    categories = defaultdict(list)
    other = []
    for branch in canonical["anyOf"]:
        props = branch["properties"]
        op = props["action"]["const"]
        if op not in ("inspect_edges", "join", "snap"):
            other.append(branch)
            continue
        sources = props["source"].get("enum", [props["source"].get("const")])
        for a in sources:
            for token in props["target"]["enum"]:
                b = token.split("|")[0]
                if a.split(".")[0] == b.split(".")[0]:
                    continue
                pair = frozenset((a, b))
                mode = evidence_class(
                    op,
                    measured.get(pair),
                    pair in failed,
                    obs["worksheet"]["test_at_or_above"],
                )
                categories[mode].append(f"{a}>{token}")
    for mode, choices in categories.items():
        props = {"intent": {"const": mode}, "pair": {"type": "string", "enum": choices}}
        if obs.get("combined_solo_turn"):
            props.update(
                execute={"type": "boolean"},
                attached_after={
                    "type": "integer",
                    "minimum": 0,
                    "maximum": obs["loose_count"],
                },
            )
        other.append(
            {
                "type": "object",
                "properties": props,
                "required": list(props),
                "additionalProperties": False,
            }
        )
    return {"anyOf": other}


def decode_choice(wire, obs):
    from .solo_turn import decode_reply

    if "intent" not in wire:
        return decode_reply(wire) if obs.get("combined_solo_turn") else wire
    intent = wire["intent"]
    a, encoded = wire["pair"].split(">", 1)
    b = encoded.split("|")[0]
    fields = list(wire)
    if obs.get("combined_solo_turn") and (
        len(encoded.split("|")) < 2
        or fields.index("pair")
        >= min(fields.index("execute"), fields.index("attached_after"))
    ):
        raise ValueError("missing price before authorization")
    cmd = {"action": intent.split("_")[0], "source": a, "target": b}
    if cmd["action"] in ("inspect", "reinspect"):
        cmd["action"] = "inspect_edges"
        if obs.get("inspection_intent"):
            cmd["inspection"] = "new" if intent == "inspect_unmeasured" else "recheck"
    if obs.get("combined_solo_turn"):
        cmd.update(execute=wire["execute"], attached_after=wire["attached_after"])
    return cmd


EVIDENCE_GUIDE = """
Choose an intent supported by your receipts. inspect_unmeasured obtains fresh evidence. snap_strong_reading
tests your own measured match on the vase, join_strong_reading on the bench. Copy the two IDs as one pair,
source>target. A score below your threshold or a deterministic rejection has a separate intent. All exact tests
are available directly. The worksheet's different lists distinguish a size-based search from a measured fit.
"""


def worksheet_page(obs):
    """A receipt filter the player opts into. Each result still requires an explicit pair choice."""
    sheet = obs["worksheet"]
    measured = [
        r
        for r in sheet["measured_rows"]
        if r["similarity"] >= sheet["test_at_or_above"]
    ]
    if measured:
        return [
            (("snap" if r["target_location"] == "vase" else "join"), r["pair"])
            for r in measured
        ]
    return [("inspect_edges", r["pair"]) for r in sheet["unmeasured_rows"]]


PUBLIC_COMMUNICATION = {"message", "request_compare", "accept_compare", "request_give", "request_receive", "request_piece",
                        "accept_transfer", "give", "request_collaboration", "accept_collaboration",
                        "end_collaboration", "decline", "wait_for_update"}


def routed_schema(obs, canonical):
    from copy import deepcopy

    routes = []
    page = set(worksheet_page(obs))
    failures = {}
    if obs.get("verified_memory", 0) >= 5 and obs.get("combined_solo_turn"):
        for turn in obs["action_history"]["records"]:
            for event in turn["events"]:
                if event.get("exact_match") is False:
                    failures[frozenset(event["pair"])] = event["event_id"]
    for base in canonical["anyOf"]:
        props = base["properties"]
        op = props["action"]["const"]
        for route in ("worksheet", "direct"):
            branch = deepcopy(base)
            fields = branch["properties"]
            shared_command = obs.get("verified_memory", 0) >= 8 and op in PUBLIC_COMMUNICATION
            if route == "worksheet" and op != "follow_request" and not shared_command:
                if op not in ("snap", "join", "inspect_edges"):
                    continue
                sources = props["source"].get("enum", [props["source"].get("const")])
                pairs = [
                    f"{a}>{token}"
                    for a in sources
                    for token in props["target"]["enum"]
                    if (op, f"{a}>{token.split('|')[0]}") in page
                ]
                if not pairs:
                    continue
                fields.pop("source")
                fields.pop("target")
                fields.pop("inspection", None)
                fields = {
                    "action": {"const": op},
                    "pair": {"enum": pairs},
                    **{k: v for k, v in fields.items() if k != "action"},
                }
                branch["required"] = list(fields)
            elif failures and op in ("snap", "join"):
                # A priced solo branch has a single source. Keep every legal target
                # and append the actor's actual negative receipt before approval.
                source = props["source"]["const"]
                targets = fields["target"]["enum"]
                for i, token in enumerate(targets):
                    pair = frozenset((source, token.split("|")[0]))
                    if pair in failures:
                        targets[i] = f"{token}|prior_exact=false@{failures[pair]}"
            branch["properties"] = {"route": {"const": route}, **fields}
            branch["required"] = ["route", *branch["required"]]
            routes.append(branch)
    return {"anyOf": routes}


def decode_routed(wire, obs):
    from .solo_turn import decode_reply

    route = wire["route"]
    body = {k: v for k, v in wire.items() if k != "route"}
    if body["action"] == "follow_request" or (obs.get("verified_memory", 0) >= 8 and body["action"] in PUBLIC_COMMUNICATION):
        return body
    if route == "direct":
        return decode_reply(body) if obs.get("combined_solo_turn") else body
    a, encoded = body["pair"].split(">", 1)
    expanded = {
        "action": body["action"],
        "source": a,
        "target": encoded,
        **{k: v for k, v in body.items() if k not in ("action", "pair")},
    }
    if obs.get("combined_solo_turn"):
        if list(body).index("pair") >= min(
            list(body).index("execute"), list(body).index("attached_after")
        ):
            raise ValueError("approval must follow selection and price")
        expanded = decode_reply(expanded)
    if body["action"] == "inspect_edges" and obs.get("inspection_intent"):
        expanded["inspection"] = "new"
    return expanded


ROUTE_GUIDE = """
You have two ways to choose a command. route=worksheet opens the search you specified in your plan:
if any accessible pair has a measurement at or above your threshold, its exact test appears here.
Otherwise it lists unmeasured comparisons in your chosen order. You decide which row to execute by
copying its action and source>target. Its price is filled in before your approval. Inspecting a new pair is
useful; a failed exact test or a reinspection of a stable low score gives no new information.
route=direct allows any available action and legal operands, even those outside that page, including
requests, messages, direct placements and retries. Use direct whenever your plan needs an exception.
"""
