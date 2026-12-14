"""Agent-facing contract and physical actions for the iterated assembly experiment."""

import math
from copy import copy
from functools import cache
from pathlib import Path

import sentencepiece

from swarm.action_contract import receipt
from swarm.team import Conflict, AdmissionError
from swarm.full_actions import ACTIONS, TableActions
from swarm.motion import inspection_motion

GOAL = (
    "Your group plays 10 fresh vases. Only iteration 10 determines the score: the least shared "
    "simulated time from reset until all loose pieces are attached wins. An unfinished vase has no "
    "solve time. Iterations 1-9 allow exploration. Simultaneous actions overlap. There is no token "
    "budget. Inference time is recorded separately and never advances the puzzle clock."
)
RULES = (
    GOAL
    + """
Choose every face pair yourself. Each inventory row is [face ID, estimated area, estimated perimeter].
fit(source,target) lifts and turns your held piece for a visual edge comparison, then returns it.
Choose another of your pieces or an open vase face as target. The reading is noisy by up to 0.10
on a 0 to 1 similarity scale. Repeating your own reading gives the same value. Different agents
measure independently. snap(source,target) carries your held piece to an open vase face for an exact
physical placement. A wrong piece returns; a correct piece stays. No reading or permission is needed
before trying a snap. join tests two pieces on your bench; split separates a joined shard; check
inspects a seam. Pieces can move as joined groups. A comparison is cheaper than a placement.
You may discuss anything with connected neighbours, including strategy, evidence and division of work.
request_compare(source,neighbour) shows one of your edges and asks the neighbour to pick an edge to
compare. Include target for a specific second opinion. The recipient may accept_compare(request)
and supply target for an open search, decline(request), or choose another action. The measured pair
and the helper's reading return to the requester. A delivered request has not yet been accepted.
give(source,neighbour) sends a shard. request_give offers yours and request_receive asks for theirs.
The recipient chooses accept_transfer(request) or decline(request). For these operations source is
a shard ID, not a face ID. request_collaboration(neighbour,seconds) proposes an exclusive work period.
accept_collaboration(request) starts it. Until it expires, both can compare, message or exchange pieces
with each other; end_collaboration releases the agreement early. Nobody chooses pairs for either party.
You may attach a message to any action, send to a neighbour or all connected neighbours, and keep
a private note. Use actual IDs from your observation. There is no wait action."""
)

MAX_TIMED_COLLABORATION_S = 600
UNTIL_ENDED = "until_ended"


def collaboration_end(event):
    return None if event["seconds"] == UNTIL_ENDED else event["end"] + event["seconds"]


def team_goal(count):
    return (f"Your group plays {count} fresh vases with private strategy notebooks. Only game {count} "
            "is scored, by the least shared simulated time to attach every loose piece. "
            "An unfinished vase has no solve time. Earlier games allow exploration. There is no token budget.")


OPERATIONS = (*ACTIONS, "request_collaboration", "accept_collaboration", "end_collaboration")


SOLO_ACTIONS = ("fit", "snap", "join", "split", "check")
SINGLE_GOAL = "Your group has one attempt to assemble this vase in the least shared simulated time. Every loose piece must be attached."
SOLO_GOAL = "Assemble this entire vase alone in the least simulated time. This single attempt is scored."
SOLO_RULES = (
    SOLO_GOAL + " All loose pieces are on your bench. You are the only agent."
    " Choose your own action and exact face IDs. Each held or on_vase row lists a face ID,"
    " estimated area and perimeter. fit(source,target) visually compares your selected held"
    " face with an open vase face or another loose piece, then returns the piece."
    " Look for complementary shapes with opposed outward normals. outline_handedness is a coarse"
    " cue: opposite signs suggest a complement, zero is uninformative. Fit readings range"
    " from 0 to 1 with up to 0.10 noise. Repeating the same pair returns the same reading."
    " snap(source,target) attempts exact placement of your held piece at the selected open vase face."
    " You may snap directly. A wrong attempt returns the piece; correct placement is permanent."
    " join tests faces on different loose assemblies, split separates a joined piece,"
    " and check inspects an attached seam. Comparisons cost less simulated time than snaps."
    " Simulated time advances on actions. Keep a private note if useful. No token budget."
)

MESSAGE_LIMIT = 65
CURRENT_RULES = (
    " Search for the complementary fracture. Imagine turning the pieces so their outward normals"
    " oppose and their outlines meet. An identical outline seen from the same outward side may be"
    " a poor fit. outline_handedness is a coarse shape cue (-1, 0, +1): complements tend to have opposite signs,"
    " and zero is uninformative. You choose each pair; the noisy comparison tests it."
    " A helper may choose any open face on the assembled vase or an accessible loose piece of either"
    " participant outside the shown assembly. You know your group size and direct neighbours."
    " Starting shard counts can differ and pieces have different numbers of faces. You may ask a"
    " neighbour to relay information or requests. Each hop needs its own choice to send a message."
    " You can optionally attach relay_of with the received message ID when forwarding it."
    " In-game digital messages cost 0.05 simulated seconds and may contain up to 65 Mistral tokens"
    " each. A longer message is rejected. Private strategy notes have no game token limit."
)


@cache
def message_tokenizer():
    return sentencepiece.SentencePieceProcessor(
        model_file=str(Path(__file__).parent / "data" / "mistral-message.model"))


def message_tokens(text):
    return len(message_tokenizer().encode(text))


DISCOVERY_RULES = (
    " Other benches are private. inventory_reports records identifiers mentioned by each neighbour;"
    " a mention may be stale, mistaken or relayed. Ask or tell neighbours about inventory by message,"
    " name loose pieces as 'shard N' and faces as 'N.F', or show a face with request_compare."
    " Your held pieces and the open vase are visible immediately."
)


@cache
def solo_manual(revision=4):
    if revision == 1:
        return (Path(__file__).resolve().parents[1] / "results/v2/solo-five-readme/agent-README.md").read_text()
    if revision == 2:
        return (Path(__file__).resolve().parents[1] / "results/v2/solo-five-quoted/agent-README.md").read_text()
    if revision == 3:
        return (Path(__file__).resolve().parents[1] / "results/v2/solo-five-inspect/agent-README.md").read_text()
    return (Path(__file__).resolve().parents[1] / "agents/solo/README.md").read_text()


HISTORY_GUIDE = (
    " action_history is your complete private record for this game. Each order entry is"
    " [record index, consecutive repetitions]. Records give your chosen command, its operands,"
    " public results and simulated duration in seconds. Use counts to identify repeated work."
)


def _base_rules(observation):
    if observation.get("solo_manual_revision") in (1, 2, 3, 4):
        return solo_manual(observation["solo_manual_revision"])
    history_guide = HISTORY_GUIDE if "action_history" in observation else ""
    if observation.get("solo_diagnostic"):
        rules = SOLO_RULES
        if observation.get("team_series_length"):
            rules = rules.replace(SOLO_GOAL, team_goal(observation["team_series_length"]))
        if "fit_noise" in observation:
            rules = rules.replace("0.10 noise", f"{observation['fit_noise']:.3g} noise")
        if observation.get("cost_quote_revision"):
            rules += "\n" + solo_manual(observation.get("solo_guidance_revision", 3) if observation.get("inspection_action") else 2).split("## Calculate the cost before you act", 1)[1].split("## Choose your next move", 1)[0]
        if observation.get("inspection_action"):
            rules = rules.replace(" fit(source,target)", " inspect_edges(source,target)")
            rules += " Edge similarity is on a 0 to 1 scale: 0 is poorest, 1 is closest. Higher is better. Inspection alone attaches zero pieces."
        return rules + history_guide
    rules = RULES
    if "group_size" in observation:
        rules = RULES.replace("similarity scale", "complementarity scale") + CURRENT_RULES
    if observation.get("single_attempt"):
        rules = rules.replace(GOAL, SINGLE_GOAL).replace("by up to 0.10", f"by up to {observation['fit_noise']:.3g}")
    if observation.get("team_series_length"):
        rules = rules.replace(GOAL, team_goal(observation["team_series_length"]))
    if "inventory_reports" in observation:
        rules += DISCOVERY_RULES
    rules += history_guide
    if "outgoing_requests" in observation:
        return rules + (" The requests list is incoming. outgoing_requests lists your own pending proposals."
                        " Re-sending one reminds its recipient using the same ID. When helping with an open"
                        " request, choose a face on a different available piece for that particular request.")
    return rules


def rules_for(observation):
    if observation.get("capability_revision") == 2:
        from .capabilities import team_rules
        return team_rules(observation)
    rules = _base_rules(observation)
    if observation.get("combined_solo_turn"):
        rules = rules.replace("27 loose pieces to the three anchors",
                              f"{observation['loose_count']} loose pieces to the {observation['anchor_count']} anchors")
        rules = rules.replace("285 real seconds", f"{observation['decision_window_s']} real seconds")
        start = rules.index("- Propose any command.")
        end = rules.index("\n- Your next history", start)
        rules = rules[:start] + (
            "- Choose the action and operands, set execute true to approve it or false for a free exact price "
            "preview, and give attached_after (predicted total loose pieces on the vase after the action). "
            "Return all fields in ONE reply, before any measurement or exact verdict. "
            "Choose your own source and target IDs. The decoder appends the exact simulated price in seconds "
            "to the chosen target (source for split) after a |. An exact test gives two prices, success then "
            "failure. Read these prices before choosing execute. A cancellation costs zero. "
            "You may choose any legal pair. Only snap can increase attached_after."
        ) + rules[end:]
    if observation.get("verified_memory"):
        from swarm.search_workspace import GUIDE
        rules += GUIDE
        if observation["verified_memory"] >= 3:
            from swarm.search_workspace import ROUTE_GUIDE
            guide = ROUTE_GUIDE
            if observation["verified_memory"] >= 4 and not observation.get("combined_solo_turn"):
                guide = guide.replace("Its price is filled in before your approval.",
                                      "Your command starts the action. Its receipt records the time spent.")
                guide += (" Completed failed snaps and joins permanently rule out that pair. "
                          "An outstanding request has already reached the recipient. Repeating it sends a reminder. "
                          "Check the status before deciding whether you want to remind them.")
            rules += guide
            if observation.get("decision_revision") == 2:
                rules += " Completed exact failures and previously checked seams are omitted in both directions."
            elif observation["verified_memory"] >= 5 and observation.get("combined_solo_turn"):
                rules += (" A direct target marked prior_exact=false@N has already failed in your completed "
                          "event N. The same pair must fail again. You may still approve or cancel it. "
                          "Predict the actual attached count taking the cited receipt into account.")
            if observation["verified_memory"] >= 6 and not observation.get("solo_diagnostic"):
                rules += (" When your bench is empty and you send a collaboration request, choose when to "
                          "take your next turn. notify_on_change resumes on a new inbox item or vase placement. "
                          "Your request stays pending without reminders. decide_immediately keeps you active "
                          "after delivery. This choice is yours. Messages and other legal actions remain available.")
                if observation["verified_memory"] >= 8:
                    rules = rules.replace(" There is no wait action.", "")
                    rules += (" Both routes support the same communication actions. requests contains incoming "
                              "requests. outgoing_requests contains yours. wait_for_update registers locally for "
                              "0.05 simulated seconds and sends no message. wake_reason explains why you resumed. "
                              f"Collaboration seconds may be positive up to {MAX_TIMED_COLLABORATION_S}, or "
                              "'until_ended'. Either participant can end either kind of agreement.")
                elif observation["verified_memory"] >= 7:
                    rules += (" With no available loose edges, the worksheet lets you follow one of your "
                              "already delivered requests by its ID. follow_request costs 0.05 simulated "
                              "seconds to register locally. It sends nothing to the neighbour. You receive "
                              "your next decision when your inbox or the vase changes. Direct mode remains open.")
        elif observation["verified_memory"] == 2:
            from swarm.search_workspace import EVIDENCE_GUIDE
            rules += EVIDENCE_GUIDE
    if not observation.get("action_contract_revision"):
        return rules
    rules = rules.replace("You can add a private `note` to any command. ", "")
    rules = rules.replace(" Keep a private note if useful.", "")
    rules = rules.replace("You may attach a message to any action, send to a neighbour or all connected neighbours, and keep\na private note. ", "")
    if observation.get("inspection_action"):
        rules = rules.replace("fit(source,target)", "inspect_edges(source,target)")
    rules += (" Submit exactly one action from the JSON schema. A receipt reports status and "
              "pieces_added_to_vase for your action. similarity_0_to_1 is a noisy measurement "
              "(0 poor, 1 strong). exact_match is the verdict on a placement test.")
    if not observation.get("solo_diagnostic"):
        rules += (" Use the message action for free text. Address it to one connected neighbour or all. "
                  "For structured requests, use the action, neighbour and indicated IDs. Delivery leaves "
                  "the request pending. The recipient may accept by request ID, decline or take another action.")
    return rules


def previous_fit(obs, source, target):
    pair = frozenset((source, target))
    return next((score for a, b, score in obs["own_fit_readings"] if frozenset((a, b)) == pair), None)


def inspection_groups(held, targets, readings):
    """Group equivalent menus using only the player's recorded measurements."""
    known = {}
    for a, b, _ in readings:
        known.setdefault(a, set()).add(b)
        known.setdefault(b, set()).add(a)
    groups = {}
    for source in held:
        groups.setdefault(frozenset(known.get(source, ())), []).append(source)
    for intent in ("new", "recheck"):
        for measured, sources in groups.items():
            available = [f for f in targets if (f in measured) == (intent == "recheck")]
            if available:
                yield intent, sources, available


def reply_schema(obs):
    """Constrain argument types and request addresses, without suggesting a pair."""
    if obs.get("capability_revision") == 2:
        from .capabilities import capabilities
        return capabilities(obs)
    fields = {
        "source": {"type": "string"},
        "target": {"type": "string"},
        "message": {"type": "string", "minLength": 1},
        "note": {"type": "string"},
        "to": {"type": "string", "enum": ["all", *map(str, obs["neighbours"])]},
        "neighbour": {"type": "integer", "enum": obs["neighbours"]},
        "seconds": {"type": "number", "exclusiveMinimum": 0},
    }
    if obs.get("verified_memory", 0) >= 8:
        fields["seconds"] = {"anyOf": [{"type": "number", "exclusiveMinimum": 0,
                                        "maximum": MAX_TIMED_COLLABORATION_S}, {"const": UNTIL_ENDED}]}
    required = {
        "fit": ["source", "target"],
        "snap": ["source", "target"],
        "join": ["source", "target"],
        "split": ["source"],
        "check": ["source", "target"],
        "give": ["source", "neighbour"],
        "request_give": ["source", "neighbour"],
        "request_receive": ["source", "neighbour"],
        "request_compare": ["source", "neighbour"],
        "message": ["message"],
        "request_collaboration": ["neighbour", "seconds"],
        "end_collaboration": [],
    }
    held = [row[0] for row in obs["held"]]
    vase = [row[0] for row in obs["on_vase"]]
    reports = obs.get("inventory_reports")
    neighbour_faces = ({n: refs["faces"] for n, refs in reports.items()}
                       if reports is not None else obs["neighbour_faces"])
    adjacent = [f for faces in neighbour_faces.values() for f in faces]
    own_shards = sorted({f.split(".")[0] for f in held})
    neighbour_shards = sorted({f.split(".")[0] for f in adjacent})
    if reports is not None:
        neighbour_shards = sorted({s for refs in reports.values() for s in refs["shards"]})
    seams = [f for pair in obs["seams"] for f in pair]
    sources = dict(
        request_receive=neighbour_shards,
        split=own_shards,
        give=own_shards,
        request_give=own_shards,
        check=seams,
    )
    comparison_targets = held + vase + adjacent
    targets = dict(
        snap=vase,
        join=held,
        check=seams,
        accept_compare=comparison_targets,
        request_compare=comparison_targets,
    )
    strict = bool(obs.get("action_contract_revision"))
    common = ["note"] if obs.get("solo_diagnostic") else ["message", "to", "note"]
    if "group_size" in obs:
        received = [e["message_id"] for e in obs["recent_events"] if "message_id" in e]
        if received:
            fields["relay_of"] = {"type": "integer", "enum": received}
            common.append("relay_of")
    if strict:
        common = []
        audience = [obs["collaboration"]["with"]] if obs.get("collaboration") else obs["neighbours"]
        fields["to"] = {"enum": ["all", *audience]}
        if audience:
            required["message"] = ["to", "message"]
        else:
            required.pop("message")
    variants = []

    def add(verb, names, extra=(), request_ids=None, target_values=None, source_values=None, intent=None):
        public_verb = obs.get("inspection_action", verb) if verb == "fit" else verb
        props = {"action": {"const": public_verb}}
        if intent:
            props["inspection"] = {"const": intent}
        for key in (*names, *extra, *common):
            props[key] = {"type": "integer", "enum": request_ids} if key == "request" else fields[key]
        if "source" in props:
            values = sources.get(verb, held) if source_values is None else source_values
            if not values:
                return
            props["source"] = {"type": "string", "enum": list(dict.fromkeys(values))}
        if "target" in props:
            values = targets.get(verb, held + vase) if target_values is None else target_values
            if not values and "target" in names:
                return
            if values:
                props["target"] = {"type": "string", "enum": list(dict.fromkeys(values))}
        combined = ["execute", "attached_after"] if obs.get("combined_solo_turn") else []
        notification = []
        if obs.get("verified_memory", 0) >= 6 and not held and verb == "request_collaboration":
            props["after_delivery"] = {"enum": ["notify_on_change", "decide_immediately"]}
            notification = ["after_delivery"]
        if combined:
            props.update(execute={"type": "boolean"},
                         attached_after={"type": "integer", "minimum": 0, "maximum": obs["loose_count"]})
        variants.append(
            {
                "type": "object",
                "properties": props,
                "required": ["action", *(["inspection"] if intent else []), *names, *combined, *notification],
                "additionalProperties": False,
            }
        )

    from .search_workspace import available_seams, placement_filter
    allowed_pairs = placement_filter(obs)
    for verb, names in required.items():
        if obs.get("solo_diagnostic") and verb not in SOLO_ACTIONS:
            continue
        if "neighbour" in names and not obs["neighbours"]:
            continue
        if verb == "end_collaboration" and not obs["collaboration"]:
            continue
        if obs.get("decision_revision") == 2 and verb in ("snap", "join", "check"):
            if verb == "check":
                for a, b in available_seams(obs):
                    add(verb, names, source_values=[a], target_values=[b])
                    add(verb, names, source_values=[b], target_values=[a])
            else:
                for batch, allowed in allowed_pairs(held, targets[verb]):
                    add(verb, names, source_values=batch, target_values=allowed)
            continue
        if verb == "fit" and obs.get("inspection_intent"):
            for intent, sources_for_fit, available in inspection_groups(held, held + vase, obs["own_fit_readings"]):
                add(verb, names, source_values=sources_for_fit, target_values=available, intent=intent)
            continue
        extra = ["target"] if verb == "request_compare" else []
        if strict and verb == "message" and "relay_of" in fields:
            extra = ["relay_of"]
        add(verb, names, extra)
    wait_action = "wait_for_update" if obs.get("verified_memory", 0) >= 8 else "follow_request"
    if wait_action in obs.get("actions", []):
        add(wait_action, ["request"], request_ids=[q["request"] for q in obs["outgoing_requests"]])
    for verb in ("accept_compare", "accept_transfer", "accept_collaboration", "decline"):
        if verb == "accept_compare" and "outgoing_requests" in obs:
            for request in obs["requests"]:
                if request["accept_action"] != verb:
                    continue
                if len(request["pair"]) == 2:
                    add(verb, ["request"], request_ids=[request["request"]])
                    continue
                sender_faces = neighbour_faces[str(request["requester"])]
                if request["pair"][0] not in sender_faces:
                    continue
                shown_group = set(request["shown_shards"])
                candidates = [
                    f for f in held + vase + sender_faces if int(f.split(".")[0]) not in shown_group
                ]
                add(verb, ["request", "target"], request_ids=[request["request"]], target_values=candidates)
            continue
        for needs_target in (False, True):
            ids = [
                r["request"]
                for r in obs["requests"]
                if (verb == "decline" or r["accept_action"] == verb)
                and (verb == "accept_compare" and len(r["pair"]) == 1) == needs_target
            ]
            if ids:
                add(verb, ["request", "target"] if needs_target else ["request"], request_ids=ids)
    return {"anyOf": variants}


class AssemblyTable(TableActions):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.structured_receipts = False
        self.private_benches = False
        self.request_ledger = False
        self.threaded_requests = False
        self.handoffs = False
        self.request_interface = 0
        self.agreements = {}
        self.now = 0.0

    def partner(self, agent):
        agreement = self.agreements.get(agent)
        return agreement if agreement and (agreement["until"] is None or agreement["until"] > self.now) else None

    def audience(self, agent):
        partner = self.partner(agent)
        return [partner["with"]] if partner and not self.handoffs else self.neighbours[agent]

    def neighbour_inventory(self, agent, reserved):
        if self.private_benches:
            return {}
        return super().neighbour_inventory(agent, reserved)

    def observed(self, agent, reserved, occupied, contacts):
        obs = super().observed(agent, reserved, occupied, contacts)
        obs["actions"] = list(OPERATIONS)
        obs["collaboration"] = self.partner(agent)
        obs["requests"] = [dict(q) for q in obs["requests"]]
        if self.request_ledger:
            obs["outgoing_requests"] = [
                dict(q, status="pending") for q in self.requests.values() if q["requester"] == agent
            ]
        for q in obs["requests"]:
            if self.request_ledger and q["kind"] == "request_compare":
                sid = int(q["pair"][0].split(".")[0])
                q["shown_shards"] = [sid] if self.private_benches else self.group(sid)

            q["accept_action"] = {
                "request_compare": "accept_compare",
                "request_collaboration": "accept_collaboration",
            }.get(q["kind"], "accept_transfer")
        return obs

    def quote_solo(self, agent, command, held, exposed, reserved, busy, contacts):
        """Run the physical planner on both possible verdicts without consulting the verifier."""
        if command.get("action") not in SOLO_ACTIONS:
            raise ValueError("choose a solo action")
        conditional = command["action"] in ("snap", "join")
        prices = {}
        for verdict in ((True, False) if conditional else (True,)):
            draft = copy(self)
            draft.reserved_spots = self.reserved_spots.copy()
            record, _ = draft.plan(agent, command, held, exposed, reserved, busy, contacts,
                                   lambda *_: verdict, False)
            motion = record["motion"]
            label = ("if_correct" if verdict else "if_wrong") if conditional else "fixed"
            prices[label] = {"seconds": record["duration"], "reach_cm": 100 * motion["reach_m"],
                             "carry_cm_one_way_or_inspection_round_trip": 100 * motion["carry_m"],
                             "rotation_rad": motion["rotation_rad"]}
        return prices

    def comparison(self, agent, a, b, mover, reserved, busy, joint=False):
        x, y = (int(v.split(".")[0]) for v in (a, b))
        source_group = self.group(x)
        if x == y or y in source_group or x in self.placed:
            raise ValueError("choose faces on two separate pieces or assemblies")
        locks = source_group + ([b] if y in self.placed else self.group(y))
        if any(k in reserved for k in locks) or (joint and mover in busy):
            raise Conflict("comparison pieces or participant currently in motion")
        motion = inspection_motion(
            self.poses, self.geometry, self.faces, self.hands[mover], a, b, source_group, y in self.placed
        )
        return dict(
            **self.with_followers(x, motion),
            locks=locks,
            participants=sorted({agent, mover}),
            mover=mover,
            duration=motion["duration"],
            pair=[a, b],
        )

    def plan(self, agent, reply, held, exposed, reserved, busy, contacts, verify, message_sent):
        kind = reply.get("action")
        a, b, n, rid = (reply.get(k) for k in ("source", "target", "neighbour", "request"))
        q = self.requests.get(rid) if type(rid) is int else None
        partner = self.partner(agent)
        independent = self.handoffs and kind in (
            "give", "request_piece", "request_receive", "request_give", "accept_transfer", "decline", "standby"
        )
        if partner and not independent and (
            kind in ("snap", "join", "split", "check", "request_collaboration")
            or (n is not None and n != partner["with"])
            or (q and q["requester"] != partner["with"] and not (self.threaded_requests and kind in ("wait_for_update","withdraw")))
        ):
            raise ValueError("exclusive collaboration active; end it before this action")
        base = dict(kind=kind, agent=agent, participants=[agent], locks=[], duration=0.05)
        if self.handoffs and kind == "standby":
            return dict(base, notify_on_change=True), True
        if self.handoffs and kind in ("request_piece", "request_collaboration"):
            if type(n) is not int or n not in self.neighbours[agent]:
                raise ValueError("choose a connected neighbour")
            for pending in self.requests.values():
                if (pending["kind"], pending["requester"], pending["recipient"]) == (kind, agent, n):
                    raise AdmissionError(f"Request {pending['request']} is already open")
            if kind == "request_piece":
                event = dict(base, request_kind=kind, request=self.next_request, recipient=n,
                             holder=n, receiver=agent)
                self.next_request += 1
                return event, True
        if kind in ("follow_request", "wait_for_update"):
            if (held and not self.threaded_requests) or not q or q["requester"] != agent:
                raise AdmissionError("choose your own pending request" if self.threaded_requests else "choose your own pending request while your bench is empty")
            return dict(base, request=rid, notify_on_change=True), True
        if kind == "end_collaboration":
            if not partner:
                raise ValueError("no active collaboration")
            return dict(base, partner=partner["with"]), True
        if self.threaded_requests and kind in ("request_receive", "request_give"):
            for pending in self.requests.values():
                if (pending["kind"], pending["requester"], pending["recipient"], str(pending.get("shard"))) == (kind, agent, n, a):
                    raise AdmissionError(f"Request {pending['request']} is already open")
        if kind in ("request_compare", "request_collaboration"):
            if n not in self.neighbours[agent] or type(n) is not int:
                raise ValueError("choose a connected neighbour")
            event = dict(base, recipient=n, request_kind=kind, request=self.next_request)
            if kind == "request_compare":
                if a not in held:
                    raise ValueError("show a currently available held face")
                pair = [a]
                if b is not None:
                    if b not in self.faces or b.split(".")[0] == a.split(".")[0]:
                        raise ValueError("choose a second piece")
                    y = int(b.split(".")[0])
                    if (
                        b not in held
                        and b not in exposed
                        and not (self.owner.get(y) == n and y not in self.placed | reserved)
                    ):
                        raise AdmissionError("comparison target unavailable")
                    pair.append(b)
                event["pair"] = pair
                event["shown_edge"] = self.inventory[agent][a]
            else:
                seconds = reply.get("seconds")
                if self.request_interface >= 8:
                    timed = type(seconds) in (float, int) and 0 < seconds <= MAX_TIMED_COLLABORATION_S
                    if not timed and seconds != UNTIL_ENDED:
                        raise ValueError("choose a bounded duration or until_ended")
                elif type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds <= 0:
                    raise ValueError("supply a positive duration")
                event["seconds"] = seconds
            for pending in self.requests.values():
                if (pending["kind"], pending["requester"], pending["recipient"], pending.get("pair")) != (
                    kind,
                    agent,
                    n,
                    event.get("pair"),
                ):
                    continue
                if not self.request_ledger:
                    raise ValueError("same request already pending with this neighbour")
                if pending.get("seconds") != event.get("seconds"):
                    continue
                if self.threaded_requests:
                    raise AdmissionError(f"Request {pending['request']} is already open")
                event.pop("request_kind")
                event.update(request=pending["request"], reminder=True)
                return event, True
            self.next_request += 1
            return event, True
        if kind in ("accept_compare", "accept_collaboration"):
            if not q or q["recipient"] != agent or q["kind"] != kind.replace("accept", "request"):
                raise ValueError("choose an incoming request with the corresponding accept_action")
            sender = q["requester"]
            if self.partner(sender) and self.partner(sender)["with"] != agent:
                raise ValueError("requester working with another neighbour")
            if sender in busy:
                raise ValueError("requester busy; request remains pending")
            event = dict(base, requester=sender, request=rid)
            if kind == "accept_collaboration":
                event.update(participants=sorted([sender, agent]), seconds=q["seconds"])
            else:
                a = q["pair"][0]
                b = q["pair"][1] if len(q["pair"]) == 2 else b
                x = int(a.split(".")[0])
                if self.owner.get(x) != sender or x in self.placed or b not in self.faces:
                    raise ValueError("select an available target for the shown edge")
                y = int(b.split(".")[0])
                if b not in exposed and not (self.owner.get(y) in (agent, sender) and y not in self.placed):
                    raise ValueError("target outside the joint comparison")
                event.update(self.comparison(agent, a, b, sender, reserved, busy, True))
            del self.requests[rid]
            return event, True
        if kind == "fit":
            if a not in held or (b not in held and b not in exposed):
                raise ValueError("choose two currently available faces")
            return {**base, **self.comparison(agent, a, b, agent, reserved, busy)}, True
        if kind == "decline" and not q:
            raise AdmissionError("request already closed")
        return super().plan(agent, reply, held, exposed, reserved, busy, contacts, verify, message_sent)

    def complete(self, e, result, evidence, inbox, failures, occupied, measure):
        placed_before = len(self.placed)
        value = super().complete(e, result, evidence, inbox, failures, occupied, measure)
        actor_feedback = inbox[e["agent"]][-1]
        if e.get("reminder"):
            pending = self.requests.get(e["request"])
            if pending is not None:
                inbox[e["recipient"]].append(dict(pending, reminder=True))
            inbox[e["agent"]][-1]["status"] = (
                "reminder delivered" if pending is not None else "already resolved"
            )
        elif "request_kind" in e:
            q = self.requests[e["request"]]
            q.update({k: e[k] for k in ("shown_edge", "seconds") if k in e})
            if self.structured_receipts:
                q.update(type="request_notice", status="pending")
            inbox[e["agent"]][-1]["status"] = "delivered; awaiting recipient decision"
        elif e["kind"] == "accept_collaboration":
            a, b = e["agent"], e["requester"]
            for actor, other in ((a, b), (b, a)):
                self.agreements[actor] = {"with": other, "until": collaboration_end(e)}
                notice = {"agreement": self.agreements[actor]}
                if self.structured_receipts:
                    notice.update(type="collaboration_notice", status="started", request=e["request"])
                inbox[actor].append(notice)
        elif e["kind"] == "end_collaboration":
            for actor in (e["agent"], e["partner"]):
                self.agreements.pop(actor, None)
        if self.structured_receipts:
            effect = receipt(e, value, len(self.placed) - placed_before)
            if e.get("reminder") and pending is None:
                effect["status"] = "already_resolved"
            e["receipt"] = effect
            actor_feedback.clear()
            actor_feedback.update(effect)
            if e["kind"] == "accept_compare":
                shared = inbox[e["requester"]][-1]
                shared.clear()
                shared.update(type="comparison_result", status="comparison_received", request=e["request"],
                              pair=e["pair"], similarity_0_to_1=value)
                shared["from"] = e["agent"]
                shared["to"] = e["requester"]
            elif e["kind"] == "accept_transfer" and e["requester"] != e["receiver"]:
                inbox[e["requester"]].append({"type":"ownership_notice", "status":"transferred",
                                              "request":e["request"], "shard":e["shard"],
                                              "from":e["holder"], "to":e["receiver"]})
            elif e["kind"] == "decline":
                inbox[e["requester"]][-1] = {"type": "request_notice", "status": "declined",
                                             "request": e["request"], "from": e["agent"], "to": e["requester"]}
        return value
