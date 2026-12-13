"""Run the one-agent diagnostic with the original command-line arguments."""

import argparse
from pathlib import Path

from scripts.diagnostic_trial import run
from swarm.experiment import Experiment

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "private", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11437")
    args = parser.parse_args()
    run(args.root, args.private, args.out, args.host,
        Experiment(agents=1, graph="empty", decision_seconds=480))
