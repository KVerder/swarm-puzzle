"""V3.1 network study. Prepare a private register, run it, then verify offline."""

import argparse
import json
from pathlib import Path

from .analysis import PROFILES
from .controllers import SCRIPTS
from .model import LocalModel
from .register import PHASES, prepare, resume
from .study import collect


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(required=True, dest="cmd")
    setup = sub.add_parser("prepare", help="freeze inputs in a new private directory")
    recovery = sub.add_parser("resume", help="finish preparing an interrupted register")
    recovery.add_argument("path", type=Path)
    recovery.add_argument("--processes", type=int, default=1)
    run = sub.add_parser("run", help="execute or resume an existing register")
    verify = sub.add_parser("verify", help="offline replay and full report, retaining missing IDs")
    for command in (setup, run, verify):
        command.add_argument("path", type=Path)
    for command in (setup, run):
        command.add_argument("--url")
        command.add_argument("--weights", type=Path)
        command.add_argument("--server", type=Path)
        command.add_argument("--timeout", type=float, default=300)
    for command in (run, verify):
        command.add_argument("--expected", help="independently retained register SHA-256")
    run.add_argument(
        "--batch",
        nargs=2,
        type=int,
        metavar=("START", "STOP"),
        help="execute whole blocks [START, STOP), report seals only",
    )
    verify.add_argument("--redraw", action="store_true", help="rebuild every geometry and witness")
    setup.add_argument("--controller", choices=(*SCRIPTS, "model"), default="relay")
    setup.add_argument("--phase", choices=PHASES, default="demo")
    setup.add_argument("--previous", type=Path)
    setup.add_argument("--previous-sha", help="independently retained parent register SHA-256")
    setup.add_argument("--profile", choices=PROFILES, default="descriptive")
    setup.add_argument("--registration")
    setup.add_argument("--stations", type=Path)
    setup.add_argument("--benchmarks", type=Path, nargs="+")
    setup.add_argument("--seed", help="public reproducible input for demos only")
    setup.add_argument("--size", type=int, choices=(9, 10, 45))
    setup.add_argument("--blocks", type=int)
    setup.add_argument("--clock", choices=("rounds", "seconds"), default="rounds")
    setup.add_argument("--horizon", type=int)
    setup.add_argument("--channel", choices=("full", "messages", "silent"), default="full")
    setup.add_argument("--delivery", choices=("full", "blank", "direct"), default="full")
    setup.add_argument("--processes", type=int, default=1)
    args = vars(cli.parse_args())
    cmd = args.pop("cmd")
    if cmd == "resume":
        print(resume(**args))
        return 0
    if cmd != "verify":
        url, weights, server = (args.pop(k) for k in ("url", "weights", "server"))
        timeout = args.pop("timeout")
        if url or weights or server:
            if not (url and weights and server):
                cli.error("supply --url, --weights and --server together")
            args["model"] = LocalModel(url, weights, server, timeout)
    if cmd == "prepare":
        print(prepare(**args))
        return 0
    report = collect(verify=cmd == "verify", **args)
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(bool(report["missing"]) or bool(report["gate"] and not report["gate"]["passed"]))


if __name__ == "__main__":
    raise SystemExit(main())
