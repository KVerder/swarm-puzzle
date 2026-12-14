"""Execute the same scripted trajectory twice, then change only the graph generator seed."""

import argparse
import json
from pathlib import Path

import networkx as nx

from scripts.validity_baselines import play_cell


def run(bundle, folder):
    runs = []
    for label, graph_seed in (("original", 1), ("repeat", 1), ("graph-only", 2)):
        graph = nx.random_regular_graph(4, 10, seed=graph_seed)
        output = folder / label
        score = play_cell(bundle, output, 10, 1, "first", None, 30, graph=graph)
        with (output / "game/trial.jsonl").open() as stream:
            header = json.loads(next(stream))
        runs.append((score, header))
    if runs[0][0]["trajectory"] != runs[1][0]["trajectory"]:
        raise ValueError("identical scripted cells produced different trajectories")
    base, changed = runs[0][1], runs[2][1]
    if base["edges"] == changed["edges"]:
        raise ValueError("graph intervention did not change links")
    for field in ("anchors", "ownership", "hands", "poses", "fit_noise", "agents"):
        if base[field] != changed[field]:
            raise ValueError(f"graph seed changed {field}")
    for field in (
        "digest",
        "private_hashes",
        "model_seed",
        "noise_seed",
        "deal_seed",
        "tie_seed",
        "pose_seed",
        "seats",
        "deal_order",
    ):
        if base["manifest"][field] != changed["manifest"][field]:
            raise ValueError(f"graph seed changed {field}")
    return [r["trajectory"] for r, _ in runs]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    print(json.dumps(run(args.bundle, args.output)))
