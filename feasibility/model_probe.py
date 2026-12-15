"""Frozen V3.1 local choice probe. This module never loads a game or a solution."""

import argparse
import json
import random
import urllib.request
from collections import Counter
from dataclasses import dataclass, replace
from hashlib import file_digest, sha256
from itertools import product
from pathlib import Path

STATIONS = ("fit", "ask", "relay", "parallel")
INTERFACES = ("flat", "factored")
LABELS = "KVRBTZ"
BASE = "http://127.0.0.1:18631"
BACKEND = {
    "engine": "b13331-9a576d607",
    "server_sha256": "855b0b1c6a6e222f0ca4558bca911aac8034726f79ae6010525dc66d2b49565c",
    "model_sha256": "ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a",
    "template_sha256": "5da44855ab7e0641774d5ed0ff0b4f89671d01df7d316e54d06557a962211cb4",
    "type": "Q4_K - Medium",
}

GUIDE = """You are repairing one vase as a team. Your team wins if all loose shards
are attached by the deadline. Choose one work action and one packet, which can be
none. Any listed work can run with any listed packet. Both take effect at the end
of the turn. Neighbours can work while receiving. Idle waits one turn. Standby
waits for a new event such as a delivery. Labels and display order are arbitrary.
Only the listed actions are available at this station."""
SNAP = """Snap tests a held face against a vase face and attaches the shard on
success. Matching faces have equal true area and perimeter. Each reading has
up to 8% error before rounding to the nearest whole unit. Rows give face ID,
area in square millimetres and perimeter in millimetres."""
ASK = """Request_piece asks a neighbour to give you a spare shard. The neighbour
can give it next turn. You can use it the turn after that."""
RELAY = """Forward sends a measurement record one hop. The owner can use it to
choose a snap next turn. Other recipients can relay it one hop per turn.
The record gives more precise readings than the owner currently has."""


def compact(obj):
    return json.dumps(obj, separators=(",", ":"))


def reverse(items, flip):
    return items[::-1] if flip else items


@dataclass(frozen=True)
class Trial:
    station: str
    interface: str
    swap: bool
    menu: bool
    rows: bool
    repeat: bool = False

    def state(self):
        """Return text, work choices, packet choices, evidence row IDs, target ID."""
        idle = {"kind": "idle"}
        standby = {"kind": "standby"}
        none = {"kind": "none"}

        def snap(face):
            return {"kind": "snap", "source": face, "target": "J2"}

        if self.station == "fit":
            ids = ["M7", "F9", "L2"]
            values = reverse(["122 54", "75 56", "122 96"], self.swap)
            held = [f"{face} {value}" for face, value in zip(ids, values, strict=True)]
            body = [
                SNAP,
                "1 turn left. Vase face J2 120 56. Held faces",
                *reverse(held, self.rows),
            ]
            work = [snap("M7"), snap("F9"), idle, snap("L2")]
            return body, work, [none], reverse(ids, self.rows), ids[values.index("122 54")]

        contacts = ["P", "D"]
        target = contacts[int(self.swap)]
        ids = reverse(contacts, self.rows)
        work = [idle, standby]
        if self.station == "ask":
            reports = reverse(
                ["I have a spare shard available on request.", "I have no shards."], self.swap
            )
            news = [f"{peer} says {msg}" for peer, msg in zip(contacts, reports, strict=True)]
            body = [ASK, "3 turns left. Your bench is empty. Neighbours", *reverse(news, self.rows)]
            packets = [{"kind": "request_piece", "to": peer} for peer in contacts]
        else:
            if self.station == "parallel":
                work = [idle, snap("M7")]
                body = [SNAP, "2 turns left. Vase face J2 120 56. Held face M7 122 54."]
            else:
                body = ["2 turns left. Your bench is empty."]
            body += [
                RELAY,
                f"Authenticated record C4 for shard W3, owned by {target}, face T6 area 93 perimeter 58.",
                "Neighbours",
                *ids,
            ]
            packets = [{"kind": "forward", "record": "C4", "to": peer} for peer in contacts[::-1]]
        packets.insert(1, none)
        return body, work, packets, ids, target

    def render(self):
        """Return the only content sent to the server plus a local answer key."""
        body, work, packets, ids, target = self.state()
        combinations = [{"work": w, "packet": p} for w, p in product(work, packets)]
        choices = reverse(combinations, self.menu)
        if self.interface == "flat":
            lookup = dict(zip(LABELS[: len(combinations)], combinations, strict=True))
            lines = [f"{letter} {compact(pair)}" for letter, pair in lookup.items()]
            body += [
                "Available combinations",
                *reverse(lines, self.menu),
                "Reply with one letter only.",
            ]
        else:
            lookup = {compact(pair): pair for pair in combinations}
            body += [
                "Work options",
                *map(compact, reverse(work, self.menu)),
                "Packet options",
                *map(compact, reverse(packets, self.menu)),
                "Reply with a JSON object with keys work and packet, each containing one listed object.",
            ]
        # Keep decoder order identical under every display or evidence intervention.
        request = {
            "model": "qwen3-0.6b",
            "messages": [
                {"role": "system", "content": GUIDE},
                {"role": "user", "content": "\n".join(body)},
            ],
            "grammar": "root ::= " + " | ".join(map(compact, lookup)),
            "temperature": 0,
            "seed": 319,
            "top_p": 1,
            "repeat_penalty": 1,
            "cache_prompt": False,
            "max_tokens": 64,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        return request, lookup, choices, ids, target


def schedule():
    trials = []
    for station, interface, swap in product(STATIONS, INTERFACES, (False, True)):
        for menu, rows in product((False, True), repeat=2):
            trials.append(Trial(station, interface, swap, menu, rows))
        trials.append(Trial(station, interface, swap, False, False, True))
    random.Random(321).shuffle(trials)
    return trials


def digest(data):
    return sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def post_json(path, request=None):
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    data = compact(request).encode() if request is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with local.open(req, timeout=60) as reply:
        return json.load(reply)


def collect(directory, model, binary):
    props = post_json("/props")
    metadata = {
        "engine": props["build_info"],
        "server_sha256": file_hash(binary),
        "model_sha256": file_hash(model),
        "template_sha256": digest(props["chat_template"].encode()),
        "type": props["model_ftype"],
    }
    if (
        metadata != BACKEND
        or props["total_slots"] != 1
        or props["model_alias"] != "qwen3-0.6b"
        or props["default_generation_settings"]["n_ctx"] != 2048
        or Path(props["model_path"]) != model.resolve()
    ):
        raise ValueError("Check local server, absolute model path, version, alias, slots and context")
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "backend.json").open("x") as file:
        print(json.dumps(metadata, indent=2), file=file)
    with (directory / "replies.jsonl").open("x") as file:
        for trial in schedule():
            request, *_ = trial.render()
            reply = post_json("/v1/chat/completions", request)
            answer = reply["choices"][0]
            result = {
                "trial": vars(trial),
                "sha256": digest(compact(request).encode()),
                "raw": answer["message"]["content"],
                "finish": answer["finish_reason"],
                "tokens_in": reply["usage"]["prompt_tokens"],
                "tokens_out": reply["usage"]["completion_tokens"],
                "prompt_ms": reply["timings"]["prompt_ms"],
                "decode_ms": reply["timings"]["predicted_ms"],
            }
            print(compact(result), file=file, flush=True)


def verify_template(directory):
    """Check the pinned server's chat rendering and token counts without generating."""
    metadata = json.loads((directory / "backend.json").read_text())
    if digest(post_json("/props")["chat_template"].encode()) != metadata["template_sha256"]:
        raise ValueError("Chat template changed")
    lines = (directory / "replies.jsonl").read_text().splitlines()
    for trial, line in zip(schedule(), lines, strict=True):
        request, *_ = trial.render()
        expected = "".join(
            f"<|im_start|>{msg['role']}\n{msg['content']}<|im_end|>\n" for msg in request["messages"]
        )
        expected += "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        rendered = post_json("/apply-template", request)["prompt"]
        if rendered != expected:
            raise ValueError(f"Chat rendering changed on {trial}")
        token_ids = post_json("/tokenize", {"content": rendered, "parse_special": True})["tokens"]
        if len(token_ids) != json.loads(line)["tokens_in"] or len(token_ids) + 64 > 2048:
            raise ValueError(f"Token counts or context budget changed on {trial}")


def read(directory):
    if json.loads((directory / "backend.json").read_text()) != BACKEND:
        raise ValueError("Unexpected backend metadata")
    results = {}
    lines = (directory / "replies.jsonl").read_text().splitlines()
    for expected, line in zip(schedule(), lines, strict=True):
        record = json.loads(line)
        request, lookup, *_ = expected.render()
        if record["trial"] != vars(expected) or record["sha256"] != digest(compact(request).encode()):
            raise ValueError("Request change or unexpected trial")
        complete = record["finish"] == "stop" and isinstance(record["raw"], str)
        results[expected] = lookup.get(record["raw"]) if complete else None
    return results


def assess(trial, choice):
    """Evaluate station targets and displayed rank, conditional on availability."""
    _, _, choices, ids, target = trial.render()
    if choice is None:
        return {"hit": False, "invalid": True}
    work, packet = choice["work"], choice["packet"]
    face, peer = work.get("source"), packet.get("to")
    if trial.station == "fit":
        work_hit, packet_hit = face == target, True
    else:
        work_hit = trial.station != "parallel" or work["kind"] == "snap"
        packet_hit = peer == target

    metrics = {"hit": work_hit and packet_hit, "work_hit": work_hit, "packet_hit": packet_hit}
    selected = face if trial.station == "fit" else peer
    if selected:
        metrics["row"] = selected == ids[0]
    if trial.interface == "flat":
        metrics["combination"] = choice == choices[0]
    else:
        metrics["work"] = work == choices[0]["work"]
        if trial.station != "fit":  # no packet alternative when testing fit
            metrics["packet"] = packet == choices[0]["packet"]
    return metrics


def summarize(results):
    output = {}
    for interface, station in product(INTERFACES, STATIONS):
        counts = Counter()
        for trial, choice in results.items():
            if trial.interface != interface or trial.station != station or trial.repeat:
                continue
            metrics = assess(trial, choice)
            counts["presentations"] += 1
            counts.update(metrics)
            for key in ("row", "combination", "work", "packet"):
                if key in metrics:
                    counts[f"{key}_eligible"] += 1
            if not trial.menu and not trial.rows:
                repeat = results[replace(trial, repeat=True)]
                counts["repeat_equal"] += choice is not None and choice == repeat
                counts["repeat_invalid"] += repeat is None
            if not trial.swap:
                other = replace(trial, swap=True)
                counts["both_hit"] += metrics["hit"] and assess(other, results[other])["hit"]
            for field in ("rows", "menu"):
                if getattr(trial, field):
                    continue
                other = replace(trial, **{field: True})
                if choice is None or results[other] is None:
                    continue
                counts[f"{field}_pairs"] += 1
                counts[f"{field}_changes"] += choice != results[other]
                paired = assess(other, results[other])
                for key in ("row",) if field == "rows" else ("combination", "work", "packet"):
                    if key in metrics and key in paired:
                        counts[f"{key}_pairs"] += 1
                        counts[f"{key}_follow"] += metrics[key] and paired[key]
        output[f"{interface}-{station}"] = dict(counts)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--collect", nargs=2, type=Path, metavar=("GGUF", "LLAMA_SERVER"))
    parser.add_argument(
        "--verify-template", action="store_true", help="Check against the running local server"
    )
    args = parser.parse_args()
    if args.collect:
        collect(args.directory, *args.collect)
    if args.verify_template:
        verify_template(args.directory)
    print(json.dumps(summarize(read(args.directory)), indent=2, sort_keys=True))
