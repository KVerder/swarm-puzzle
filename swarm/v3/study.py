"""Execute or verify every planned game and keep all missing IDs in analysis."""

import json
import sqlite3
from pathlib import Path

import networkx as nx

from . import analysis
from .journal import Journal, JournalError
from .keys import digest
from .register import load, read_puzzle, require, write_once
from .run import play

_EVIDENCE_ERRORS = (
    OSError,
    ValueError,
    KeyError,
    TypeError,
    IndexError,
    ArithmeticError,
    RecursionError,
    JournalError,
    sqlite3.Error,
)


def gate(phase, rows, complete):
    """Decisions are based on pooled performance and engagement, never on signs."""
    if phase not in ("solo", "engineering", "pilot"):
        return None
    candidate = [r for r in rows if r["cell"] != "uniform"]
    decisions = sum(r["decisions"] for r in candidate)
    invalid = sum(r["invalid"] for r in candidate)
    solved = sum(r["solved"] for r in candidate)
    ok = complete and decisions > 0 and invalid * 20 <= decisions
    details = {"solved": solved, "decisions": decisions, "invalid": invalid, "complete": complete}
    if phase == "solo":
        uniform = sum(r["placed"] for r in rows if r["cell"] == "uniform")
        progress = sum(r["placed"] for r in candidate)
        ok = ok and solved >= 6 and progress > uniform
        details.update(progress=progress, uniform_progress=uniform)
    else:
        used = sum(r["forwarders"] >= 2 and r["actionable"] > 0 for r in candidate)
        ok = ok and 0 < solved < len(candidate) and used * 2 >= len(candidate)
        details.update(games_with_relay=used)
        if phase == "pilot":
            ok = ok and 15 * len(candidate) <= solved * 100 <= 85 * len(candidate)
    return dict(passed=ok, **details)


def _retained_outcomes(path, root, phase):
    """Index a redundant report once. Even an unreadable report forbids dispatch."""
    if not path.exists():
        return None
    try:
        report = json.loads(path.read_bytes())
        if report["register"] != root or report["phase"] != phase:
            return {}
        outcomes = {}
        for row in report["rows"]:
            key = row["block"], row["cell"]
            outcomes[key] = (
                None if key in outcomes else {k: v for k, v in row.items() if k not in ("block", "cell")}
            )
        return outcomes
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return {}


def _game(path, manifest, root, b, p, assignment, model, verify, retained):
    cell, block = assignment["cell"], b["block"]
    name = f"{block}-{cell}"
    db, record = path / f"{name}.sqlite", path / f"{name}.result.json"
    policy = "uniform" if cell == "uniform" else manifest["controller"]
    header = {
        "register": root,
        "block": block,
        "cell": cell,
        "controller": policy,
        "puzzle": b["puzzle"],
        "rules": dict(seed=b["game_seed"], **manifest["rules"]),
        "model": manifest["model"],
        "workers": manifest["workers"],
    }
    graph = nx.empty_graph(p.players)
    graph.add_edges_from(assignment["edges"])
    # The dispatch marker also detects accidental loss of a whole database.
    marker = path / f"{name}.started"
    if marker.exists():
        require(json.loads(marker.read_bytes()) == digest(header), "changed game marker")
    if verify or record.exists() or retained is not None:
        require(marker.exists() and db.is_file(), "game journal absent")
        backup = retained.get((block, cell)) if retained is not None else None
        if record.exists():
            saved = json.loads(record.read_bytes())
            require(saved["header"] == digest(header), "game assignment mismatch")
            expected = saved["outcome"]
            if backup is not None:
                require(digest(backup) == digest(expected), "game result changed")
        else:
            require(backup is not None, "game result absent")
            expected = backup
        outcome = play(db, header, p, graph, verify=True, expected=expected["seal"])
        require(digest(expected) == digest(outcome), "game result changed")
        if not verify and not record.exists():
            write_once(record, {"header": digest(header), "outcome": outcome})
    else:
        if not marker.exists():
            Journal.initialize(db, header)
            write_once(marker, digest(header))
        else:
            require(db.is_file(), "missing database after game start, refuse redispatch")
        outcome = play(db, header, p, graph, model=model)
        write_once(record, {"header": digest(header), "outcome": outcome})
    return dict(block=block, cell=cell, **outcome)


def collect(path, *, verify, expected=None, model=None, redraw=False, batch=None):
    """A batch executes a contiguous set of whole blocks without statistical analysis.

    All outcome analyses and qualification gates require the original register.
    Run verify after the last batch, even if some jobs were interrupted.
    """
    path = Path(path)
    require(not verify or batch is None, "invalid execution range")
    manifest, root = load(path, expected, batch=batch)
    if not verify and manifest["controller"] == "model":
        require(model is not None and model.identity == manifest["model"], "registered model required")
    phase = manifest["phase"]
    blocks = [b["block"] for b in manifest["blocks"]]
    schedule = manifest["blocks"]
    if batch is not None:
        schedule = schedule[batch[0] : batch[1]]
    rows, missing = [], []
    retained = _retained_outcomes(path / "results.json", root, phase)
    for b in schedule:
        try:
            p = read_puzzle(path, b, manifest, redraw)
        except _EVIDENCE_ERRORS as error:
            if not verify:
                raise
            missing.extend(
                {"block": b["block"], "cell": a["cell"], "reason": str(error)} for a in b["games"]
            )
            continue
        for assignment in b["games"]:
            try:
                row = _game(path, manifest, root, b, p, assignment, model, verify, retained)
            except _EVIDENCE_ERRORS as error:
                if not verify:
                    raise
                missing.append({"block": b["block"], "cell": assignment["cell"], "reason": str(error)})
            else:
                rows.append(row)
    if batch is not None:
        return {
            "register": root,
            "phase": phase,
            "batch": list(batch),
            "gate": None,
            "missing": [],
            "seals": [{"block": r["block"], "cell": r["cell"], "seal": r["seal"]} for r in rows],
        }
    report = {
        "register": root,
        "phase": phase,
        "missing": missing,
        "rows": rows,
        "gate": gate(phase, rows, not missing),
    }
    if manifest["size"] == 45:
        report["analysis"] = analysis.report(
            rows, blocks, profile=manifest["profile"], pilot=manifest["pilot"]
        )
        if phase == "pilot":
            report["plan"] = analysis.plan(rows, blocks)
    if not verify:
        write_once(path / "results.json", report)
    return report
