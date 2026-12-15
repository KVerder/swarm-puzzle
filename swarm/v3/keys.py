"""Deterministic draws addressed by purpose, never by invocation order."""

import hashlib
import hmac
import json


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def key(root, *parts):
    return hmac.digest(str(root).encode(), canonical(["v3.1", *parts]), "sha256")


def derive(root, *parts):
    return int.from_bytes(key(root, *parts)[:8], "big") >> 1


def priority(seed, start, actor):
    return key(seed, "claim", start, actor)


def request_id(seed, start, actor, to):
    return key(seed, "request", start, actor, to).hex()[:24]
