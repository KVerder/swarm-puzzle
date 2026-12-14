"""Version 1 of the action interface. Receipts expose only effects of the chosen action."""

from functools import cache
import json
from pathlib import Path

from jsonschema import Draft202012Validator


def valid_command(command, schema):
    return Draft202012Validator(schema).is_valid(command)


@cache
def receipt_validator():
    path = Path(__file__).parent / "data/action-receipt-v1.schema.json"
    return Draft202012Validator(json.loads(path.read_text()))


def receipt(event, result, pieces_added):
    kind = event["kind"]
    row = {k: event[k] for k in ("event_id", "decision_id", "agent", "duration", "pair", "shard", "request",
                                  "requester", "recipient", "recipients") if k in event}
    row.update(type="action_receipt", kind=event.get("agent_action", kind), pieces_added_to_vase=pieces_added)
    if kind in ("fit", "accept_compare"):
        row.update(status="inspected", similarity_0_to_1=result, piece_disposition="returned")
    elif kind == "quote":
        row.update(status="quoted", operation=event["operation"], seconds=event["seconds"])
    elif kind in ("snap", "join"):
        success = "attached_to_vase" if kind == "snap" else "joined_on_bench"
        row.update(status="tested", exact_match=result, piece_disposition=success if result else "returned")
    elif kind == "check":
        row.update(status="seam_checked", seam_present=result)
    elif kind.startswith("request_"):
        row["status"] = "request_delivered"
        if event.get("reminder"):
            row["status"] = "reminder_delivered"
    elif kind in ("give", "accept_transfer"):
        row.update(status="transferred", holder=event["receiver"], previous_holder=event["holder"])
    elif kind == "accept_collaboration":
        from swarm.assembly_protocol import collaboration_end
        row.update(status="collaborating", until_simulated_s=collaboration_end(event))
    else:
        row["status"] = {"browse": "page_changed", "withdraw": "withdrawn", "split": "split_on_bench", "end_collaboration": "collaboration_ended",
                         "decline": "request_declined", "message": "message_delivered",
                         "standby": "notification_registered", "wait_for_update": "notification_registered",
                         "follow_request": "notification_registered", "communicate": "send_complete"}[kind]
    return row
