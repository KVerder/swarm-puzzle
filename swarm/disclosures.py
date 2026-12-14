"""Inventory references learned from delivered communication, independent of world state."""

import re

FACE = re.compile(r"(?<![\w.])(\d+\.\d+)(?!\w|\.\d)")
SHARD = re.compile(r"\b(?:shard|piece)\s*#?\s*(\d+)\b", re.I)


def possession_claims(inbox, neighbours, local):
    # The most recent explicit holder wins. A comparison target or a measurement
    # does not imply possession, even when a partner chose the target.
    claims = {}
    for e in inbox:
        kind = e.get("type")
        if kind == "peer_message" and "disclose" in e:
            actor, face = e["from"], e["disclose"]
            shard = face.split(".")[0]
        elif kind == "request_notice" and e.get("kind") == "request_compare":
            actor, face = e["requester"], e["pair"][0]
            shard = face.split(".")[0]
        elif kind == "request_notice" and e.get("kind") == "request_give":
            actor, face, shard = e["requester"], None, str(e["shard"])
        elif kind == "ownership_notice" or (kind == "action_receipt" and e.get("status") == "transferred"):
            actor, face, shard = e.get("to", e.get("holder")), None, str(e["shard"])
            claims.pop(shard, None)
        else:
            continue
        if shard not in claims or claims[shard][0] != actor:
            claims[shard] = (actor, set())
        if face:
            claims[shard][1].add(face)
    excluded = {str(s) for s in local}
    reports = {str(n): {"faces": [], "shards": []} for n in neighbours}
    for shard, (actor, faces) in sorted(claims.items()):
        if shard not in excluded and str(actor) in reports:
            reports[str(actor)]["shards"].append(shard)
            reports[str(actor)]["faces"].extend(sorted(faces))
    return reports


def inventory_reports(inbox, neighbours, *, typed=False, local=()):
    if typed:
        return possession_claims(inbox, neighbours, local)
    reports = {str(n): {"faces": set(), "shards": set()} for n in neighbours}
    for entry in inbox:
        if entry.get("type") == "action_receipt":
            continue
        sender = entry.get("from", entry.get("requester", entry.get("comparison_by")))
        if str(sender) not in reports:
            continue
        refs = reports[str(sender)]
        text = entry.get("text", "")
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
        if reply["target"] not in local and not any(reply["target"] in report["faces"] for report in reports):
            raise ValueError("choose a visible or communicated comparison target")
