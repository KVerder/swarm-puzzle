"""Local observer ledger. Only the original command reaches the puzzle."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from http.client import HTTPException
from threading import Lock
from time import monotonic
from urllib.request import Request, urlopen
from uuid import uuid4

_sink = ContextVar("call_log", default=None)
_lock = Lock()


class CallError(ValueError):
    def __init__(self, reason, attempt):
        self.attempt = attempt
        super().__init__(reason)


def traced(path, phase, identity, func, *args):
    token = _sink.set((path, phase, identity))
    try:
        return func(*args)
    finally:
        _sink.reset(token)


def log(row):
    where = _sink.get()
    if where and where[0]:
        with _lock, where[0].open("a") as stream:
            print(json.dumps(row), file=stream)


@contextmanager
def exchange(host, body, timeout, opener=urlopen):
    start = monotonic()
    _, phase, identity = _sink.get() or (None, "decision", None)
    audit = dict(call_id=uuid4().hex, phase=phase, identity=identity, request=body)
    log(dict(audit, state="started"))
    audit["state"] = "failed"
    failure = "backend"
    try:
        request = Request(host + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with opener(request, timeout=timeout) as response:
            raw = response.read()
        try:
            packet = json.loads(raw)
            if not isinstance(packet, dict):
                raise ValueError("backend packet must be an object")
        except ValueError:
            audit["raw"] = raw.decode(errors="replace") if isinstance(raw, bytes) else raw
            raise
        audit["response"] = packet
        if packet.get("done_reason") == "length" or packet.get("done") is False:
            raise ValueError("incomplete model reply")
        if packet.get("prompt_eval_count", 0) >= body["options"].get("num_ctx", 32768):
            raise ValueError("context window filled")
        content = packet["message"]["content"]
        if not isinstance(content, str):
            raise ValueError("missing response text")
        failure = "malformed_reply"
        yield content, audit
        audit["state"] = "completed"
    except (HTTPException, OSError, ValueError, KeyError, TypeError) as error:
        audit["failure_kind"] = "timeout" if isinstance(error, TimeoutError) else failure
        audit["error"] = str(error)
        raise CallError(str(error), audit) from error
    finally:
        audit["seconds"] = monotonic() - start
        log(audit)


def usage(phases):
    counts, unknown = {}, 0
    for phase, attempts in phases.items():
        for item in attempts:
            response = item.get("response", {})
            unknown += any(response.get(key) is None for key in ("prompt_eval_count", "eval_count"))
        for suffix, key in (("input", "prompt_eval_count"), ("output", "eval_count")):
            counts[f"{phase}_{suffix}"] = sum(a.get("response", {}).get(key) or 0 for a in attempts)
    return counts, unknown
