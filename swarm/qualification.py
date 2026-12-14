"""Predeclared elementary screen for live matched network studies."""

from .study import digest

GAMES = 10
MIN_SOLVES = 6
SHARDS = 10
PROPOSALS = 42
SEED_BASE = 630000


def policies(assistance):
    # "first" requires worksheet access. The dimensions control can compute
    # its own ranking from public measurements even with the worksheet off.
    controls = ("dimensions", "uniform-physical")
    return ("model", *controls, "first") if assistance == "optional" else ("model", *controls)


def assess(games, assistance, excluded):
    """Compare complete matched cohorts. Discard no hard or failed fractures."""
    names = policies(assistance)
    if set(games) != set(names) or any(len(group) != GAMES for group in games.values()):
        raise ValueError("missing solo qualification games")
    fixtures = [r["fixture"] for r in games["model"]]
    if len(set(fixtures)) != GAMES or set(fixtures).intersection(excluded):
        raise ValueError("solo qualification requires distinct held-out fractures")
    summary = {}
    for name in names:
        group = games[name]
        for i, row in enumerate(group, 1):
            if (row["fixture"] != fixtures[i-1] or row["policy"] != name or row["agents"] != 1
                    or row["trial"] != i or row["total"] != SHARDS - 3
                    or not row["exposure_ok"] or row["model_errors"] or row["suspended"]
                    or row["decisions"] > PROPOSALS or row["stop"] not in ("solved", "sample_complete", "all_idle")
                    or (row["stop"] == "sample_complete" and row["decisions"] != PROPOSALS)
                    or row["complete"] != (row["stop"] == "solved")
                    or row["complete"] != (row["correct"] == row["total"])):
                raise ValueError(f"ineligible solo qualification game {name}/{i}")
        summary[name] = dict(solved=sum(r["complete"] for r in group),
                             attached=sum(r["correct"] for r in group))

    def beats(control):
        model = summary["model"]
        rival = summary[control]
        for key in ("solved", "attached"):
            if model[key] != rival[key]:
                return model[key] > rival[key]
        # Time breaks ties only on fractures solved by both policies.
        common = [(a["solve_seconds"], b["solve_seconds"])
                  for a, b in zip(games["model"], games[control], strict=True)
                  if a["complete"] and b["complete"]]
        return sum(a for a, _ in common) < sum(b for _, b in common)

    wins = {name: beats(name) for name in names[1:]}
    return dict(revision=1, games=GAMES, minimum_solves=MIN_SOLVES, proposals=PROPOSALS,
                fixtures=fixtures, scores=summary, beats=wins,
                passed=summary["model"]["solved"] >= MIN_SOLVES and all(wins.values()))


def evidence(folder, assistance, excluded):
    """Bind the decision to the complete replayed evidence, including model calls."""
    import json
    games = {}
    for name in policies(assistance):
        games[name] = [json.loads((folder / f"{i:02}" / name / "score.json").read_bytes())
                       for i in range(1, GAMES + 1)]
    report = assess(games, assistance, excluded)
    files = {str(p.relative_to(folder)): digest(p.read_bytes()) for p in sorted(folder.rglob("*")) if p.is_file()}
    return dict(report, evidence_digest=digest(json.dumps(files, sort_keys=True).encode()))
