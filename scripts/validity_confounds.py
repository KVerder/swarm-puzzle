"""Small paired apparatus checks using the same fractures, actions, graph and non-treatment draws."""

import argparse
import json
import random
from pathlib import Path

from scripts.validity_baselines import play_cell

# The silent-blind contrast uses silent, and the local-duration contrast uses broadcast.
# The other budgeted treatments share the same full-communication reference.
SETTINGS = {
    "reference": {},
    "per-player": {"proposals": None, "per_agent": 12},
    "wall": {"proposals": None, "seconds": 30},
    "horizon": {"proposals": None, "horizon": 6, "seconds": 30},
    "silent": {"channel": "silent"},
    "messages": {"channel": "messages"},
    "assistance-off": {"assistance": "off"},
    "silent-blind": {"channel": "silent", "blind_silent": True},
    "reservations-hidden": {"hide_reservations": True},
    "noise-zero": {"noise": 0},
    "noise-quarter": {"noise": 0.25},
    "broadcast": {"policy": "broadcast"},
    "local": {"policy": "local"},
}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--model", action="store_true")
    cli.add_argument("--host", default="http://127.0.0.1:11443")
    args = cli.parse_args()
    for n in (1, 2):
        names = list(SETTINGS)
        random.Random(74000 + n).shuffle(names)
        for name in names:
            if args.model and name in ("broadcast", "local"):
                continue
            folder = args.out / f"{n:02}" / name
            if (folder / "score.json").is_file():
                continue
            opts = {
                "proposals": 24,
                "policy": "model" if args.model else "dimensions",
                **SETTINGS[name],
            }
            score = play_cell(args.bundle, folder, 2, n, host=args.host, **opts)
            print(
                json.dumps(
                    {
                        "block": n,
                        "condition": name,
                        "correct": score["endpoint_correct"],
                        "stop": score["stop"],
                        "exposure": score["exposure_ok"],
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
