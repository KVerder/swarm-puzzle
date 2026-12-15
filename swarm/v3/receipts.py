"""Offline consistency checks for a journaled llama.cpp decision.

The independent manifest and journal seal authenticate the retained bytes. We
can reconstruct the grammar and entire user turn without loading model weights.
Token IDs, template wrappers and server-side settings remain observations. A
digest alone cannot attest to the server or reproduce its tokenizer.
"""

import json
import math
import re
from pathlib import Path

from . import model


class ReceiptError(ValueError):
    """A receipt is missing evidence or disagrees with its recorded inputs."""


def _require(condition, label):
    if not condition:
        raise ReceiptError(f"Invalid model receipt: {label}")


def _sorted(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def validate_receipt(view: dict, seed: int, identity: dict, envelope: dict) -> None:
    """Raise ReceiptError for inconsistent evidence. Bad player moves remain data."""
    try:
        _verify(view, seed, identity, envelope)
    except ReceiptError:
        raise
    except (
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        ValueError,
        RecursionError,
        OverflowError,
        OSError,
    ) as error:
        raise ReceiptError("Incomplete or malformed model receipt") from error


def _verify(view, seed, identity, envelope):
    _require(type(seed) is int and seed >= 0 and type(view) is dict, "decision address")
    _require(
        type(envelope) is dict
        and set(envelope) == {"raw", "reply", "metrics", "rendered", "request_json"},
        "response fields",
    )
    metrics = envelope["metrics"]
    _require(
        type(metrics) is dict
        and type(identity) is dict
        and identity["kind"] == "llama.cpp"
        and metrics["identity_sha256"] == model.sha(_sorted(identity)),
        "controller identity",
    )
    guide = model.GUIDE_FILE.read_text(encoding="utf-8")
    _require(
        identity["adapter_sha256"] == model._file_sha(Path(model.__file__))
        and identity["guide_sha256"] == model.sha(guide)
        and _sorted(identity["generation"]) == _sorted(model.GENERATION)
        and identity["reserve"] == model.RESERVE,
        "adapter, guide or decoding profile",
    )
    for name in ("server", "weights", "template", "defaults"):
        _require(re.fullmatch("[0-9a-f]{64}", identity[f"{name}_sha256"]), name)
    for name in ("grammar", "settings"):
        _require(re.fullmatch("[0-9a-f]{64}", metrics[f"{name}_sha256"]), name)

    grammar = model.schema(view, seed)
    turn = model.messages(view, grammar, guide)[0]["content"]
    rendered = envelope["rendered"]
    _require(
        type(rendered) is str and turn in rendered and metrics["rendered_sha256"] == model.sha(rendered),
        "rendered player turn",
    )
    body = envelope["request_json"]
    _require(type(body) is str and metrics["request_sha256"] == model.sha(body), "request digest")
    tokens = model._loads(body)["prompt"]
    context = identity["context"]
    _require(
        type(context) is int
        and type(tokens) is list
        and 0 < len(tokens) <= min(context, 32768) - model.MAX_OUTPUT - model.RESERVE
        and all(type(t) is int and t >= 0 for t in tokens)
        and type(metrics["input_tokens"]) is int
        and metrics["input_tokens"] == len(tokens),
        "token sequence or context capacity",
    )
    expected = {**model.GENERATION, "seed": seed % (2**32 - 1), "prompt": tokens, "json_schema": grammar}
    _require(body == model.compact(expected), "decoding settings, seed or ordered grammar")

    finish, output, elapsed = metrics["finish"], metrics["output_tokens"], metrics["elapsed_s"]
    _require(
        finish in ("eos", "limit")
        and type(output) is int
        and 0 <= output <= model.MAX_OUTPUT
        and type(elapsed) in (int, float)
        and math.isfinite(elapsed)
        and elapsed >= 0,
        "completion accounting",
    )
    raw = envelope["raw"]
    _require(type(raw) is str and len(raw.encode("utf-8")) <= model.MAX_RESPONSE_BYTES, "model text")
    try:
        reply = model._loads(raw) if finish != "limit" else None
    except (ValueError, RecursionError):
        reply = None
    # A truncated, malformed or non-object reply is still an observed decision.
    # Compare JSON types too, since Python treats False and 0 as equal.
    _require(model.compact(reply) == model.compact(envelope["reply"]), "raw and parsed reply disagree")
