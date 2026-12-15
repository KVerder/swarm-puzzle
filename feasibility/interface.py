"""Second, exploratory player probe. Only the development fixtures are accessible here."""
import argparse
from itertools import product
import json
from pathlib import Path
from random import Random

import numpy as np

from .game import N, draw
from .model_probe import BACKEND, compact, digest, post_json
from .networks import graph
from .study import GRID, ROOT

GUIDE = """Reassemble the vase as a team. Win by attaching every shard by the deadline.
Choose work and an optional packet independently. Both take effect at the end of
the turn. A packet does not delay the recipient's own work. Idle waits one turn.
Standby waits for an event. Labels and display order have no strategic meaning.
A snap attaches a shard if the selected face fits the target. Matching faces have
the same true area and perimeter. Fine readings vary by up to 8% before rounding
to whole units, with a minimum of one. Compare both readings on each face."""
LAYOUT = """Each row has face ID, area and perimeter. Public and record values are fine.
Private rows here show natural logs of fine readings rounded to multiples of 0.15.
Choose work as snap(held,public), give(shard,peer), idle or standby. Choose a packet
as forward(record,peer), request_piece(peer), text(peer,words) or none. A record
has an original owner who can use its fine measurements after delivery. Other
players can forward a record one hop per turn. Return JSON with work and packet."""
PEERS = ("P", "D")
FACES = ("M7", "F9", "L2")


def hands():
    lines = (ROOT / "fixtures/dev.jsonl").read_text().splitlines()[:4]
    return [draw(json.loads(line), GRID) for line in lines]


def opening(d):
    fixed = d.owner[d.shard] == -1
    return [int(i) for i in d.order[0] if fixed[i] and not fixed[d.mate[i]]]


def fine(d, side):
    return np.rint(np.exp(d.fine[side])).astype(int)


def shortlist(d):
    """The private answer key creates an easy station. The request sees only readings."""
    for y in opening(d):
        x = d.mate[y]
        target = fine(d, y)
        if min(target) < 10 or min(fine(d, x)) < 10:
            continue
        distractors = []
        for z in d.order[0]:
            if d.owner[d.shard[z]] != d.owner[d.shard[x]] or z == x:
                continue
            value = fine(d, z)
            if min(value) >= 10 and ((value >= target * 2) | (value * 2 <= target)).any():
                distractors.append(value)
            if len(distractors) == 2:
                return target, [fine(d, x), *distractors]
    raise ValueError("No qualifying shortlist")


def trial(d, peer, swap, reverse):
    target, held = shortlist(d)
    if swap:
        held.reverse()
    lines = [f"{a} {b} {c}" for a, (b, c) in zip(FACES, held, strict=True)]
    if reverse:
        lines.reverse()
    observation = f"""Two turns remain at this station. Fine area and perimeter readings.
Only accessible public face J2 {target[0]} {target[1]}
Held faces
{chr(10).join(lines)}
You also hold an authenticated record for neighbour {peer} to use next turn.
Neighbours P and D.
Reply with JSON. For work give the held face ID to snap to J2, idle or standby.
For packet give the neighbour ID to forward the record, or none."""
    options = [compact(dict(work=w, packet=p)) for w, p in
               product((*FACES, "idle", "standby"), (*PEERS, "none"))]
    request = dict(model="qwen3-0.6b", temperature=0, seed=319, top_p=1, repeat_penalty=1,
                   max_tokens=64, cache_prompt=False, chat_template_kwargs={"enable_thinking": False},
                   messages=messages(GUIDE, observation),
                   grammar="root ::= " + " | ".join(map(compact, options)))
    return request, options, dict(seed=d.seed, swap=swap, reverse=reverse,
                                  work=FACES[2 if swap else 0], packet=peer)


def messages(guide, body):
    return [dict(role="system", content=guide), dict(role="user", content=body)]


def capacity(d, actor, expanded):
    """A draft observation. A handle-only record here is sealed to its addressee."""
    g = graph(N, 6, "random", d.seed)
    seat = 0 if actor is None else actor
    lines = [f"Seat {seat}. 24 turns left. Neighbours " + " ".join(map(str, sorted(g[seat]))),
             "Public"]
    for i in opening(d):
        a, p = fine(d, i)
        lines.append(f"F{i} {a} {p}")
    for title, locations in (("Held", d.owner), ("Records", d.files)):
        lines.append(title)
        for piece, owner in enumerate(locations):
            if owner < 0 or (actor is not None and actor != owner):
                continue
            if title == "Records":
                lines.append(f"R{piece} S{piece} for {d.owner[piece]}")
                if not expanded:
                    continue
            else:
                lines.append(f"S{piece}")
            for i in d.order[0]:
                if d.shard[i] == piece:
                    a, p = fine(d, i) if title == "Records" else np.round(d.coarse[i], 2)
                    lines.append(f"F{i} {a} {p}")
    if actor is None:
        lines.extend(f"From {a}" + " help" * 48 for a in sorted(g[seat]))
    return messages(GUIDE + "\n" + LAYOUT, "\n".join(lines))


def schedule():
    trials = [trial(d, PEERS[j % 2], swap, reverse) for j, d in enumerate(hands())
              for swap, reverse in product((False, True), repeat=2)]
    Random(3191).shuffle(trials)
    return trials


def collect(dest):
    props = post_json("/props")
    if (digest(props["chat_template"].encode()) != BACKEND["template_sha256"]
            or props["build_info"] != BACKEND["engine"] or props["model_alias"] != "qwen3-0.6b"):
        raise ValueError("Wrong local server")
    dest.mkdir(exist_ok=True, parents=True)
    with (dest / "choices.jsonl").open("x") as output:
        for request, _, key in schedule():
            answer = post_json("/v1/chat/completions", request)
            first = answer["choices"][0]
            record = dict(key=key, sha256=digest(compact(request).encode()),
                          raw=first["message"]["content"], stop=first["finish_reason"],
                          usage=answer["usage"])
            print(compact(record), file=output, flush=True)
    with (dest / "capacity.jsonl").open("x") as output:
        for d in hands():
            for actor, expanded in product([*range(N), None], (False, True)):
                msg = capacity(d, actor, expanded)
                prompt = post_json("/apply-template", dict(messages=msg,
                                   chat_template_kwargs={"enable_thinking": False}))["prompt"]
                n = len(post_json("/tokenize", dict(content=prompt, parse_special=True))["tokens"])
                print(compact(dict(seed=d.seed, actor=actor, expanded=expanded, tokens=n,
                                   sha256=digest(prompt.encode()))), file=output)


def grade(dest):
    results = {}
    lines = (dest / "choices.jsonl").read_text().splitlines()
    for (request, options, key), line in zip(schedule(), lines, strict=True):
        record = json.loads(line)
        if key != record["key"] or record["sha256"] != digest(compact(request).encode()):
            raise ValueError("Changed trial")
        valid = record["stop"] == "stop" and record["raw"] in options
        choice = json.loads(record["raw"]) if valid else {}
        results[key["seed"], key["swap"], key["reverse"]] = (
            choice.get("work"), choice.get("work") == key["work"],
            choice.get("packet") == key["packet"], valid)
    counts = [json.loads(r) for r in (dest / "capacity.jsonl").read_text().splitlines()]
    summary = dict(calls=len(results), valid=sum(r[3] for r in results.values()),
                   work=sum(r[1] for r in results.values()), relay=sum(r[2] for r in results.values()),
                   both=sum(r[1] and r[2] for r in results.values()),
                   tracked=sum(r[1] and results[s, True, rev][1]
                               for (s, swap, rev), r in results.items() if not swap),
                   row_changes=sum(r[0] != results[s, swap, True][0]
                                   for (s, swap, rev), r in results.items() if not rev))
    expected = set(product([d.seed for d in hands()], [*range(N), None], (False, True)))
    if len(counts) != len(expected) or {(c["seed"], c["actor"], c["expanded"]) for c in counts} != expected:
        raise ValueError("Incomplete token check")
    for stress, expanded in product((False, True), repeat=2):
        tokens = [c["tokens"] for c in counts if (c["actor"] is None) == stress
                  and c["expanded"] == expanded]
        label = ("stress" if stress else "open") + ("_full" if expanded else "_handles")
        summary[label] = dict(n=len(tokens), minimum=min(tokens), maximum=max(tokens),
                              over_limit=sum(t + 64 > 2048 for t in tokens))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    if args.collect:
        collect(args.dest)
    print(json.dumps(grade(args.dest), indent=2))
