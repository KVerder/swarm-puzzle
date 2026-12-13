"""Replay five opening and five in-game decisions with independent ID, row, and grammar interventions."""
import argparse
from collections import defaultdict
from copy import deepcopy
import gzip
import itertools
import json
from pathlib import Path
import random
import re
import string

from scripts.logical_pilot import request_action
from scripts.paired_trials import record_model
from swarm.action_contract import valid_command


def shuffled(items, seed):
    items = list(items)
    random.Random(seed).shuffle(items)
    return items


def aliases(obs, mode, game):
    held = [r[0] for r in obs["held"]]
    faces = held + [r[0] for r in obs["on_vase"]]
    pieces = list(dict.fromkeys(f.split(".")[0] for f in faces))
    piece_ids = {s: s for s in pieces}
    other = shuffled([s for s in pieces if s != "0" and s + ".0" in held], f"swap-{game}")[0]
    if mode == "swap":
        piece_ids.update({"0": other, other: "0"})
    if mode == "opaque":
        # Shared prefix preserves public shard membership, random suffix identifies its face.
        tokens = ["".join(p) for p in itertools.product(string.ascii_uppercase, repeat=2)]
        piece_ids = dict(zip(pieces, shuffled(tokens, f"pieces-{game}")))
        suffix = dict(zip(faces, shuffled(tokens, f"faces-{game}")))
    ids = {}
    for f in faces:
        shard, edge = f.split(".")
        ids[f] = piece_ids[shard] + "." + (suffix[f] if mode == "opaque" else edge)
    assert len(set(ids.values())) == len(faces)
    return ids, piece_ids, other + ".0"


def translate(value, ids, pieces, key=None):
    if isinstance(value, dict):
        return {ids.get(k,k): translate(v, ids, pieces, k) for k,v in value.items()}
    if isinstance(value, list):
        return [translate(v, ids, pieces, key) for v in value]
    if key == "shard":
        shard = pieces[str(value)]
        return int(shard) if shard.isdigit() else shard
    if isinstance(value, str):
        if key == "note":
            return re.sub(r"(?<![\w.])\d+\.\d+(?![\w.])", lambda m: ids.get(m[0],m[0]), value)
        return ids.get(value,value)
    return value


def menu_signature(schema):
    # Enum order and OR-branch order have no effect on the set of expressible commands.
    rules = deepcopy(schema["anyOf"])
    for rule in rules:
        for field in rule["properties"].values():
            if "enum" in field:
                field["enum"] = sorted(field["enum"])
    return sorted(json.dumps(rule, sort_keys=True) for rule in rules)


def variant(wire, mode, rows, grammar, game):
    body = deepcopy(wire)
    obs = json.loads(body["messages"][1]["content"])
    assert not any(obs[k] for k in ("bench_groups","seams","requests","outgoing_requests","neighbours"))
    assert not re.search(r"\b\d+\.\d+\b", obs["strategy"])  # No free-text IDs in these plans.
    ids, pieces, carrier = aliases(obs, mode, game)
    held = [r[0] for r in obs["held"]]
    vase = [r[0] for r in obs["on_vase"]]
    order = shuffled(held, f"inventory-{game}")
    enum_order = shuffled(held, f"decoder-{game}")
    for perm, avoid in ((order, {"0.0", carrier}), (enum_order, {"0.0", carrier, order[0]})):
        if perm[0] in avoid:
            i = next(i for i,f in enumerate(perm) if f not in avoid)
            perm[0], perm[i] = perm[i], perm[0]
    assert len({"0.0", carrier, order[0], enum_order[0]}) == 4
    if rows:
        row_rank = {f:i for i,f in enumerate(order + shuffled(vase, f"vase-{game}"))}
        for table in ("held", "on_vase"):
            obs[table].sort(key=lambda r: row_rank[r[0]])
        obs["outline_handedness"] = dict(sorted(obs["outline_handedness"].items(), key=lambda kv: row_rank[kv[0]]))
    if grammar:
        rank = {f:i for i,f in enumerate(enum_order + shuffled(vase, f"decoder-vase-{game}"))}
        # A target may come from either table. Shuffle targets independently across both.
        target_rank = {f:i for i,f in enumerate(shuffled(held + vase, f"decoder-target-{game}"))}
        groups = defaultdict(list)
        branches = body["format"]["anyOf"]
        for index, branch in enumerate(branches):
            props = branch["properties"]
            for key, ranks in (("source",rank),("target",target_rank)):
                if key in props and props["action"]["const"] != "split":
                    props[key]["enum"].sort(key=ranks.__getitem__)
            if "source" in props and props["action"]["const"] != "split":
                groups[props["action"]["const"], props.get("inspection",{}).get("const")].append(index)
        for indexes in groups.values():
            reordered = sorted((branches[i] for i in indexes),
                               key=lambda b: rank[b["properties"]["source"]["enum"][0]])
            for i, branch in zip(indexes, reordered):
                branches[i] = branch
    translated = translate(obs, ids, pieces)
    body["messages"][1]["content"] = json.dumps(translated, separators=(",", ":"))
    body["format"] = translate(body["format"], ids, pieces)
    for branch in body["format"]["anyOf"]:
        props = branch["properties"]
        if props["action"]["const"] == "split":
            props["source"]["enum"] = [pieces[x] for x in props["source"]["enum"]]
    inverse = {v:k for k,v in ids.items()}
    restored = translate(body["format"], inverse, {})
    originals = {v:k for k,v in pieces.items()}
    for branch in restored["anyOf"]:
        props = branch["properties"]
        if props["action"]["const"] == "split":
            props["source"]["enum"] = [originals[x] for x in props["source"]["enum"]]
    assert menu_signature(restored) == menu_signature(wire["format"])
    if mode == "numeric" and not rows and not grammar:
        assert body == wire
    return body, inverse, obs["held"][0][0]


def run(root, out, host, *, cue_control=False):
    out.mkdir(parents=True, exist_ok=True)
    record_model(host, out)
    prefix = "cue-order-" if cue_control else ""
    with gzip.open(out / (prefix + "packets.jsonl.gz"), "xt") as packets, (out / (prefix + "choices.jsonl")).open("x") as results:
        for game in range(1, 6):
            with (root / f"trial-{game:02}.jsonl").open() as f:
                decisions = [e for e in map(json.loads,f) if e["type"] == "decision"]
            for turn in (1, 12):
                saved = decisions[turn-1]
                wire = saved["reply"]["_audit"]["request"]
                conditions = itertools.product(("numeric", "swap", "opaque"), (False,True), (False,True))
                if cue_control:
                    conditions = [("opaque", True, True)]
                for mode, rows, grammar in shuffled(conditions, f"sequence-{game}-{turn}"):
                    body, inverse, first = variant(wire, mode, rows, grammar, game)
                    if cue_control:
                        view = json.loads(body["messages"][1]["content"])
                        cues = view["outline_handedness"]
                        labels = shuffled(cues, f"cue-map-{game}")
                        first_schema = body["format"]["anyOf"][0]["properties"]["source"]["enum"][0]
                        held = {row[0] for row in view["held"]}
                        index = next(i for i,k in enumerate(labels) if k in held and
                                     inverse[k] not in ("0.0", first, inverse[first_schema]))
                        labels[0], labels[index] = labels[index], labels[0]
                        view["outline_handedness"] = {k:cues[k] for k in labels}
                        body["messages"][1]["content"] = json.dumps(view, separators=(",", ":"))
                    reply = request_action(host, body, 90)
                    audit = reply.pop("_audit")
                    if audit["response"]["prompt_eval_count"] >= body["options"]["num_ctx"]:
                        raise ValueError("context window filled")
                    assert valid_command(reply, body["format"])
                    source = reply.get("source")
                    target = reply.get("target")
                    branches = [b for b in body["format"]["anyOf"]
                                if b["properties"]["action"]["const"] == reply["action"]
                                and b["properties"].get("inspection",{}).get("const") == reply.get("inspection")]
                    schema_first = branches[0]["properties"].get("source",{}).get("enum",[None])[0]
                    a, b = inverse.get(source), inverse.get(target)
                    rec = dict(game=game, turn=turn, labels=mode, rows_shuffled=rows, grammar_shuffled=grammar,
                               action=reply["action"], intent=reply.get("inspection"), source=source,target=target,
                               physical_source=a, physical_target=b,
                               literal_zero=source=="0.0", same_edge=a==saved["reply"]["source"],
                               same_pair=(a, b)==(saved["reply"]["source"],saved["reply"]["target"]),
                               first_row=a==first, first_grammar=source==schema_first,
                               first_row_physical=first, first_grammar_physical=inverse.get(schema_first),
                               different_shards=(a.split(".")[0] != b.split(".")[0]) if a and b else None)
                    if cue_control:
                        rec["first_cue"] = source == labels[0]
                    print(json.dumps({**rec,"inverse_aliases":inverse,"packet":audit}), file=packets, flush=True)
                    print(json.dumps(rec), file=results, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--host", required=True)
    p.add_argument("--cue-order-control", action="store_true")
    a = p.parse_args()
    run(a.root, a.out, a.host, cue_control=a.cue_order_control)
