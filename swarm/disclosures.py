"""Inventory references learned from delivered communication, independent of world state."""

import re

FACE = re.compile(r"(?<![\w.])(\d+\.\d+)(?!\w|\.\d)")
SHARD = re.compile(r"\b(?:shard|piece)\s*#?\s*(\d+)\b", re.I)


def inventory_reports(inbox, neighbours, *, typed=False):
    reports = {str(n): {"faces": set(), "shards": set()} for n in neighbours}
    for entry in inbox:
        if entry.get("type") == "action_receipt":
            continue
        sender = entry.get("from", entry.get("requester", entry.get("comparison_by")))
        if str(sender) not in reports:
            continue
        refs = reports[str(sender)]
        text = "" if typed else entry.get("text", "")
        if typed and "disclose" in entry:
            refs["faces"].add(entry["disclose"])
            refs["shards"].add(entry["disclose"].split(".")[0])
        faces = set(FACE.findall(text))
        faces.update(entry.get("pair", []))
        refs["faces"].update(faces)
        refs["shards"].update(f.split(".")[0] for f in faces)
        refs["shards"].update(SHARD.findall(text))
        for key in ("shard", "received_shard"):
            if key in entry:
                refs["shards"].add(str(entry[key]))
    return {n: {k: sorted(v) for k, v in refs.items()} for n, refs in reports.items()}


def validate_references(reply, obs):
    """Reject an unreported remote ID before consulting current ownership or availability."""
    action = reply.get("action")
    reports = obs["inventory_reports"].values()
    if action == "request_receive":
        if not any(reply.get("source") in report["shards"] for report in reports):
            raise ValueError("choose a shard previously mentioned in communication")
    if action in ("request_compare", "accept_compare") and "target" in reply:
        local = {f for f, *_ in obs["held"] + obs["on_vase"]}
        if reply["target"] not in local and not any(
            reply["target"] in report["faces"] for report in reports
        ):
            raise ValueError("choose a visible or communicated comparison target")
