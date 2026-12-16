"""Audit a complete qualification chain without returning any network contrast.

Read trusted digests from a separate directory. Recompute instruction scores,
all three game gates and the confirmation budget from the registered bytes.
No live model, registrations, file writes or retries.
"""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from swarm.v3 import budget, register, study
from swarm.v3.keys import digest
from swarm.v3.register import require


def _load(path):
    return json.loads(path.read_bytes())


def _check_parent(manifest, earlier, summary):
    if not earlier:
        require(manifest["parent"] is None, "unexpected solo predecessor")
        return
    require(
        manifest["parent"] == earlier["register"]
        and manifest["model"] == earlier["model"]
        and set(earlier["grids"]) <= set(manifest["excluded"]),
        "unmatched predecessor",
    )
    require(
        manifest["qualification"] == {
            "previous": earlier["register"],
            "gate": summary["gate"],
            "records": digest(summary["rows"]),
        },
        "parent gate or results changed",
    )


def check(study_path, archive, *, redraw=True):
    """The vault has the independently retained artifacts of this deployment."""
    require(not archive.resolve().is_relative_to(study_path.resolve()), "use the independent archive")
    base = study_path / "model-check"
    config = _load(archive / "frozen.json")
    commitment = _load(archive / "station-commitment.json")
    require(
        config == _load(base / "frozen.json")
        and register.environment() == config["environment"]
        and commitment["plan"] == register.file_hash(base / "frozen.json")
        and commitment["profile"] == register.file_hash(base / "compare-124.json")
        and commitment["seed_sha256"] == register.file_hash(archive / "station-seed"),
        "changed deployment or station commitment",
    )
    earlier, summary = None, None
    pooled = {}
    grids = set()
    for phase in ("solo", "engineering", "pilot"):
        path = study_path / phase
        root = _load(archive / f"{phase}.register")
        manifest, _ = register.load(path, root)
        require(manifest["phase"] == phase, "unexpected phase")
        _check_parent(manifest, earlier, summary)
        if phase == "solo":
            admission = register._admit(
                SimpleNamespace(identity=manifest["model"]), base / "stations.jsonl",
                [base / f"w{i}.jsonl" for i in (1, 2, 4)],
            )
            require(
                admission == manifest["qualification"]
                and admission["stations"]["seed"] == int((archive / "station-seed").read_text())
                and admission["benchmark"]["width"] == commitment["width"],
                "different deployment, instructions or benchmark results",
            )
        new = {b["grid"] for b in manifest["blocks"]}
        require(grids.isdisjoint(new), "reused a fracture across stages")
        grids.update(new)
        earlier = {"register": root, "model": manifest["model"], "grids": grids.copy()}
        summary = study.collect(path, verify=True, expected=root, redraw=redraw)
        archived = _load(archive / f"{phase}.json")
        require(
            root == archived["register"] and summary == _load(archive / f"{phase}.results.json")
            and summary["gate"] == archived["gate"]
            and summary["gate"]["passed"] and not summary["missing"]
            and archived["sha256"] == register.file_hash(path / "run-report.json")
            and summary == _load(path / "run-report.json")
            and archived["elapsed_s"] == _load(archive / f"{phase}.runtime.json")["elapsed_s"],
            f"unverified, failed or changed {phase}",
        )
        pooled[phase] = dict(register=root, **summary["gate"])
    size = sum((path / f"{r['block']}-{r['cell']}.sqlite").stat().st_size for r in summary["rows"])
    return {
        "controller": config["head"],
        "model_digest": digest(earlier["model"]),
        "fractures": len(grids),
        "redraw": redraw,
        "gates": pooled,
        "budget": budget.forecast(summary, archived["elapsed_s"], size),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--archive", required=True, type=Path)
    args = cli.parse_args()
    print(json.dumps(check(args.path, args.archive), sort_keys=True, indent=2, allow_nan=False))
