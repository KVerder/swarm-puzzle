"""Compare proposed snaps on the exact same sealed development positions.

Use only after a game ends. The model and each scripted control choose
independently from actor observations. No choices are executed. Comparison
cannot predict wins, new decisions, contention or graph effects.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from scripts.v31_scale_controls import POLICIES, choose
from swarm.v3.actions import validate
from swarm.v3.journal import Journal
from swarm.v3.presentation import chart
from swarm.v3.register import draw, require
from swarm.v3.run import decision_seed


def compare(journal, game_seed, mate):
    counts = Counter()
    positions = Counter()
    for frame in journal.frames():
        views = journal.views(frame["step"])
        for row in frame["decisions"]:
            work = row["work"]
            if work["kind"] != "snap":
                continue
            v = views[row["actor"]]
            require(v["clock"] == "rounds", "development round games only")
            selected = work["target"], work["source"]
            options = list(dict.fromkeys(
                (t, h) for ts, hs in chart(v) for t in ts for h in hs
            ))
            if selected in options:
                degree = Counter(z for pair in options for z in pair)
                positions["in_chart"] += 1
                positions["first"] += selected == options[0]
                positions["last"] += selected == options[-1]
                positions["fewest_options"] += (
                    sum(degree[i] for i in selected) == min(degree[t] + degree[h] for t, h in options)
                )
                positions["centre"] += any(
                    selected[0] in ts and selected[1] in hs for ts, hs in chart(v, centres=True)
                )
            seed = decision_seed(game_seed, v["actor"], v)
            proposals = {}
            for policy in POLICIES:
                response = choose(v, seed, policy)
                guess = response["work"]
                require(not validate(v, response)[-1] and guess["kind"] == "snap", "bad control")
                proposals[policy] = guess["target"], guess["source"]
            # Identify true choices independently of the display, after all decisions.
            held = {row[0] for row in v["held"]}
            true = {(t, mate[t]) for t, *_ in v["public"] if mate[t] in held}
            require(true.issubset(options), "missing true option")
            counts["n"] += 1
            counts["opportunity"] += bool(true)
            counts["actual"] += selected in true
            for policy, guess in proposals.items():
                counts[policy] += guess in true
                counts["same_as_" + policy] += guess == selected
    return {"proposals": dict(counts), "positions": dict(positions)}


def development(path):
    """Require a sealed, local single-game development journal and puzzle digest."""
    header = json.loads((path / "game.json").read_bytes())
    report = json.loads((path / "scores.json").read_bytes())["report"]
    require(header["register"] == "development only", "wrong study phase")
    p, _ = draw(header["seed"], "demo", header["block"], 45)
    require(header["puzzle"] == p.to_dict()["digest"], "wrong puzzle")
    with Journal(path / "game.sqlite", header, read_only=True) as journal:
        journal.verify(report["seal"])
        require(journal.semantic_digest() == report["semantic"], "wrong semantic digest")
        return dict(compare(journal, header["rules"]["seed"], p.mate), semantic=report["semantic"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    print(json.dumps(development(cli.parse_args().path), sort_keys=True, indent=2))
