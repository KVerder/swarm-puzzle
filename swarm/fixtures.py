"""Observer-only fixture integrity. Never send the private file hashes to players."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .study import digest


def fingerprint(asset):
    return {
        name: digest((asset / name).read_bytes()) for name in ("puzzle.json", "puzzle.npz", "siblings.json")
    }


def bind(entry, asset, public):
    """Validate legacy files too, by reconstructing both views of the saved puzzle."""
    from scripts.logical_pilot import prepare

    if digest(public) != entry["digest"]:
        raise ValueError("public fixture hash mismatch")
    hashes = fingerprint(asset)
    if entry.get("private_hashes", hashes) != hashes:
        raise ValueError("private fixture hash mismatch")
    with TemporaryDirectory() as directory:
        key, obs = Path(directory) / "key", Path(directory) / "obs"
        prepare(asset, key, obs)
        if json.loads(key.read_bytes()) != json.loads((asset / "siblings.json").read_bytes()):
            raise ValueError("answer key differs from saved puzzle")
        if obs.read_bytes() != public:
            raise ValueError("public observations differ from saved puzzle")
    return dict(entry, private_hashes=hashes)


def load_entry(root, private, entry, expected):
    if entry["iteration"] != expected:
        raise ValueError("missing or misordered fracture")
    data = (root / f"observations-{expected:02}.json").read_bytes()
    return bind(entry, private / f"fracture-{expected:02}", data)
