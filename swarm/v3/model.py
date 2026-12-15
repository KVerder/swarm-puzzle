"""Single-turn, loopback-only llama.cpp adapter with auditable context checks.

The protocol uses /apply-template and /tokenize, then supplies those exact token
IDs to /completion. Transport exceptions are fatal. The caller owns persistence
and must never redispatch an ambiguous inference. The native response exposes
effective generation settings, counts and a truncation flag.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import math
import platform
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

from . import presentation

GUIDE_FILE = Path(__file__).resolve().with_name("guide.md")
if not GUIDE_FILE.is_file():
    GUIDE_FILE = Path(__file__).resolve().parents[2] / "agents/v3/README.md"
MAX_OUTPUT = 512
RESERVE = 1536
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
GENERATION = {
    "temperature": 0.0,
    "top_p": 1.0,
    "repeat_penalty": 1.0,
    "stream": False,
    "n_predict": MAX_OUTPUT,
    "cache_prompt": False,
}


class ModelError(RuntimeError):
    """A service, identity or capacity failure. Do not score as bad play."""


class InputTooLong(ModelError):
    """Preflight measured an input larger than the remaining slot capacity."""

    def __init__(self, count, limit):
        self.count = count
        self.limit = limit
        super().__init__(f"Input has {count} tokens, limit {limit}. Refusing truncation.")


def compact(data) -> str:
    return json.dumps(data, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def _bad_constant(value):
    raise ValueError(f"unexpected {value}")


def _loads(text):
    obj = json.loads(text, object_pairs_hook=_object, parse_constant=_bad_constant)
    if type(obj) is not dict:
        raise ValueError("expected object")
    # Reject escaped lone surrogates and floats overflowing to infinity.
    compact(obj).encode("utf-8")
    return obj


def parse_reply(raw, finish, *, require_packet=True):
    """Keep the raw reply for replay. An omitted packet is an invalid slot."""
    if finish == "limit":
        return None
    try:
        reply = _loads(raw)
    except (ValueError, RecursionError):
        return None
    # Scripted and historical engine inputs can omit packet. A live player
    # must choose explicitly. Null fails packet validation but preserves work.
    if require_packet:
        reply.setdefault("packet", None)
    return reply


def _endpoint(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or not parsed.port
    ):
        raise ValueError("Expected local llama.cpp at http://127.0.0.1:PORT")
    return parsed.hostname, parsed.port


def _request(address, timeout, route, payload=None):
    """One direct request. No proxy, redirects, DNS hostname or automatic retries."""
    conn = http.client.HTTPConnection(*address, timeout=timeout)
    try:
        body = compact(payload).encode() if payload is not None else None
        conn.request(
            "POST" if body is not None else "GET", route, body, {"Content-Type": "application/json"}
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ModelError(f"{route} HTTP status {response.status}")
        data = response.read(MAX_RESPONSE_BYTES + 1)
        if len(data) > MAX_RESPONSE_BYTES:
            raise ModelError(f"{route} exceeded response limit")
        return _loads(data.decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError, RecursionError) as error:
        raise ModelError(f"{route} missing or corrupt response") from error
    finally:
        conn.close()


def _profile(props: dict, weights: Path):
    try:
        settings = props["default_generation_settings"]
        template = props["chat_template"]
        path = Path(props["model_path"])
        context = settings["n_ctx"]
        slots = props["total_slots"]
        if not path.is_absolute() or path.resolve() != weights:
            raise ModelError("Launch llama-server with the exact absolute model path")
        if not isinstance(props.get("bos_token") or "", str):
            raise ModelError("Malformed BOS token")
        if not isinstance(template, str) or not template:
            raise ModelError("Missing template")
        if type(context) is not int or context <= MAX_OUTPUT + RESERVE:
            raise ModelError("Context has no room for input and output allowance")
        if type(slots) is not int or slots < 1:
            raise ModelError("Missing slot count")
        if settings["params"].get("lora"):
            raise ModelError("Unexpected runtime model adapters")
        return {
            "engine": props["build_info"],
            "bos_token": props.get("bos_token") or "",
            "alias": props["model_alias"],
            "quantization": props["model_ftype"],
            "template_sha256": sha(template),
            "context": context,
            "slots": slots,
            "defaults_sha256": sha(compact(settings)),
        }
    except (KeyError, TypeError, AttributeError) as error:
        raise ModelError("Incomplete llama.cpp server identity") from error


def _order(items, seed, tag):
    """Order grammar alternatives separately from evidence rows and instructions."""

    # Hash only stable identities. Hashing an entire schema changes the
    # position of a command when its recipient list changes between games.
    def key(item):
        identity = item["properties"]["kind"]["const"] if isinstance(item, dict) else item
        return sha(compact([seed, tag, identity]))

    return sorted(items, key=key)


def schema(view: dict, seed: int, *, previous=False) -> dict:
    """Factored grammar. Exact pair validity remains the actor-local reducer's job."""

    def pool(values, tag):
        return {"enum": _order(set(values), seed, tag)}

    def command(kind, optional=(), **fields):
        # Put the public target and the card before their dependent operands.
        # Retain the previous wire order for byte-exact offline replay only.
        if not previous and "target" in fields:
            fields["source"] = fields.pop("source")
        if not previous and "card" in fields:
            fields["to"] = fields.pop("to")
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["kind", *(f for f in fields if f not in optional)],
            "properties": {"kind": {"const": kind}, **fields},
        }

    # Include all operands with at least one locally eligible partner. Do not
    # enumerate a Cartesian list in either the prompt or decoder.
    work = [
        command("idle"),
        command("standby", ("rounds",), rounds={"type": "integer", "minimum": 1, "maximum": 24}),
    ]
    inspected = {tuple(sorted((a, b))) for a, b, _ in view["inspected"]}
    inspected.update(tuple(sorted(pair)) for pair in view.get("confirmed", ()))
    excluded = {tuple(sorted((a, b))) for a, b in view["failed"]}
    excluded.update(tuple(sorted((a, b))) for a, b, score in view["inspected"] if score < 800)
    groups = {p: j for j, group in enumerate(view["groups"]) for p in group}
    for kind in ("snap", "join", "inspect"):
        sources, targets = set(), set()
        destinations = (
            view["public"]
            if kind == "snap"
            else view["held"]
            if kind == "join"
            else view["held"] + view["public"]
        )
        for x, p, *_ in view["held"]:
            for y, q, *_ in destinations:
                if groups[p] == groups.get(q) or (kind == "snap" and y in view["reserved"]):
                    continue
                pair = (min(x, y), max(x, y))
                if pair in excluded or (kind == "inspect" and pair in inspected):
                    continue
                sources.add(x)
                targets.add(y)
        if sources:
            work.append(command(kind, source=pool(sources, "source"), target=pool(targets, "target")))
    splittable = [p for group in view["groups"] if len(group) > 1 for p in group]
    if splittable:
        work.append(command("split", piece=pool(splittable, "piece")))
    pages = set(range(view["pages"])) - {view["selected_page"]} - set(view.get("unchanged_pages", ()))
    if pages:
        work.append(command("browse", page=pool(pages, "page")))

    packet = [command("none")]
    channel = view["channel"]
    peers = view["neighbours"]
    if peers and channel == "full" and groups:
        work.append(command("give", piece=pool(groups, "piece"), to=pool(peers, "peer")))
    if peers and view["can_send"] and channel != "silent":
        packet.append(
            command(
                "text", to=pool(peers, "peer"), text={"type": "string", "minLength": 1, "maxLength": 200}
            )
        )
        if view["cards"]:
            packet.append(
                command(
                    "forward",
                    to=pool(peers, "peer"),
                    card=pool([row["card"] for row in view["cards"]], "card"),
                )
            )
        if channel == "full":
            pending = {r["to"]: r["request"] for r in view["requests"] if r["from"] == view["actor"]}
            incoming = [r["request"] for r in view["requests"] if r["to"] == view["actor"]]
            available = set(peers) - pending.keys()
            if available:
                other = set(range(view["total"] + 3)) - set(view["attached"]) - groups.keys()
                named = {"piece": pool(other, "piece")} if other else {}
                packet.append(command("request_piece", ("piece",), to=pool(available, "peer"), **named))
            if pending:
                packet.append(command("withdraw", request=pool(pending.values(), "request")))
            if incoming:
                packet.append(command("decline", request=pool(incoming, "request")))
    slots = {"packet": packet, "work": work}
    if previous:
        slots = {"work": work, "packet": packet}
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(slots),
        "properties": {
            **{name: {"anyOf": _order(values, seed, name)} for name, values in slots.items()},
            "note": {"type": "string", "maxLength": 400},
        },
    }


def _safe_json(obj):
    # Preserve text as JSON data while stripping template control syntax from
    # the byte stream, including common Mistral [INST] and ChatML fragments.
    # Only complete token-like spans can be template control symbols.
    raw = re.sub(r"<(?=[^<>]{1,80}>)", r"\\u003c", compact(obj))
    return re.sub(r"\[(?=/?[A-Z_]+\])", r"\\u005b", raw)


def messages(view, grammar, guide, *, previous=False):
    choices = {
        slot: [op["properties"]["kind"]["const"] for op in grammar["properties"][slot]["anyOf"]]
        for slot in ("work", "packet")
    }
    rendered = _safe_json({"view": view, "available_kinds": choices})
    # One user turn also works with instruction templates without a system role.
    if view["total"] == 7:
        guide += (
            f"\nSolo repair. Attach all seven loose pieces alone by {view['deadline']} {view['clock']}."
        )
    if "exercise" in view:
        guide += "\nThis is an isolated test. Follow the exercise in the view exactly."
    content = guide + "\n\nCurrent view\n" + rendered
    if previous:
        content += "\n\nChoose now. Return one JSON object."
    else:
        content += "\n\n" + presentation.display(view)
        if "exercise" in view:
            content += "\n\nYour task now: " + _safe_json(view["exercise"])
        content += "\nReply with packet and work in JSON."
    return [{"role": "user", "content": content}]


class LocalModel:
    """One fixed llama-server deployment. Never pass a state, graph or truth table."""

    def __init__(self, url, weights, server, timeout=120):
        self.address = _endpoint(url)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be positive and finite")
        self.timeout = timeout
        self.weights = Path(weights).resolve(strict=True)
        self.server = Path(server).resolve(strict=True)
        self.guide = GUIDE_FILE.read_text(encoding="utf-8")
        self.profile = _profile(self._post("/props"), self.weights)
        self._stats = self._fingerprints()
        self.identity = {
            **self.profile,
            "kind": "llama.cpp",
            "server_sha256": _file_sha(self.server),
            "weights_sha256": _file_sha(self.weights),
            "guide_sha256": sha(self.guide),
            "adapter_sha256": _file_sha(Path(__file__)),
            "display_sha256": _file_sha(Path(presentation.__file__)),
            "generation": dict(GENERATION),
            "reserve": RESERVE,
            "host": [platform.system(), platform.machine(), platform.processor()],
        }

    def _post(self, path, payload=None):
        return _request(self.address, self.timeout, path, payload)

    def _fingerprints(self):
        return [(s.st_ino, s.st_size, s.st_mtime_ns) for s in (self.weights.stat(), self.server.stat())]

    def _check(self):
        if (
            _profile(self._post("/props"), self.weights) != self.profile
            or self._fingerprints() != self._stats
        ):
            raise ModelError("Local model configuration changed")

    def check_capacity(self, count):
        limit = min(self.profile["context"], 32768) - MAX_OUTPUT - RESERVE
        if type(count) is not int or count < 1:
            raise ModelError("Invalid input token count")
        if count > limit:
            raise InputTooLong(count, limit)

    def prepare(self, view: dict, seed: int) -> dict:
        """Render and measure exactly, without invoking generation."""
        if type(seed) is not int or seed < 0:
            raise ValueError("Expected a nonnegative integer inference seed")
        self._check()
        grammar = schema(view, seed)
        turns = messages(view, grammar, self.guide)
        rendered = self._post(
            "/apply-template",
            {
                "messages": turns,
                "chat_template_kwargs": {"enable_thinking": False},
            },
        ).get("prompt")
        if not isinstance(rendered, str) or turns[0]["content"] not in rendered:
            raise ModelError("Chat template dropped or changed player text")
        # /apply-template may omit the tokenizer's BOS. Use the model's
        # native automatic special tokens exactly once, never a hard-coded ID.
        bos = self.profile["bos_token"]
        tokens = self._post(
            "/tokenize",
            {
                "content": rendered,
                "parse_special": True,
                "add_special": bool(bos and not rendered.startswith(bos)),
            },
        ).get("tokens")
        if (
            not isinstance(tokens, list)
            or not tokens
            or not all(type(t) is int and t >= 0 for t in tokens)
        ):
            raise ModelError("Tokenizer did not return a nonempty token sequence")
        self.check_capacity(len(tokens))
        request = {**GENERATION, "seed": seed % (2**32 - 1), "prompt": tokens, "json_schema": grammar}
        return {
            "rendered": rendered,
            "input_tokens": len(tokens),
            "request": request,
            "request_sha256": sha(compact(request)),
        }

    def infer(self, prepared: dict) -> dict:
        """One dispatch. Distinguish a bad model reply from an untrustworthy run."""
        req = prepared["request"]
        self.check_capacity(len(req["prompt"]))
        if (
            prepared["request_sha256"] != sha(compact(req))
            or len(req["prompt"]) != prepared["input_tokens"]
            or any(req.get(k) != v for k, v in GENERATION.items())
        ):
            raise ModelError("Prepared request changed")
        self._check()
        start = time.monotonic()
        response = self._post("/completion", req)
        elapsed = time.monotonic() - start
        settings = response.get("generation_settings")
        raw = response.get("content")
        finish = response.get("stop_type")
        output = response.get("tokens_predicted")
        if (
            response.get("model") != self.profile["alias"]
            or response.get("truncated") is not False
            or response.get("tokens_evaluated") != len(req["prompt"])
            or not isinstance(raw, str)
            or type(output) is not int
            or not 0 <= output <= MAX_OUTPUT
            or finish not in ("eos", "limit")
            or not isinstance(settings, dict)
            or not settings.get("grammar")
            or settings.get("lora")
            or settings.get("stop")
            or response.get("stop") is not True
        ):
            raise ModelError("Server identity, context or completion accounting mismatch")
        for field in ("seed", "temperature", "top_p", "repeat_penalty", "n_predict"):
            if settings.get(field) != req[field]:
                raise ModelError(f"Server changed {field}")
        return {
            "reply": parse_reply(raw, finish),
            "raw": raw,
            "request_json": compact(req),
            "rendered": prepared["rendered"],
            "metrics": {
                "identity_sha256": sha(
                    json.dumps(
                        self.identity,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                ),
                "input_tokens": len(req["prompt"]),
                "output_tokens": output,
                "finish": finish,
                "elapsed_s": elapsed,
                "request_sha256": prepared["request_sha256"],
                "rendered_sha256": sha(prepared["rendered"]),
                "settings_sha256": sha(compact(settings)),
                "grammar_sha256": sha(settings["grammar"]),
                "timings": response.get("timings"),
            },
        }

    def decide(self, view: dict, seed: int) -> dict:
        return self.infer(self.prepare(view, seed))
