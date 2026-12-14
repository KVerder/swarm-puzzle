"""Prepare GUI fixtures once outside the checkout, then hand off to the existing trial runner."""

import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile

from scripts.paired_trials import check_private_directory, prepare_fractures
from swarm.experiment import Experiment


def fixture_bundle(cache, puzzle_seed, shard_count=30, iterations=1):
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    check_private_directory(cache)
    name = "archived-71000" if puzzle_seed is None else f"seed-{puzzle_seed}"
    sized = shard_count != 30 or iterations != 1
    if sized:
        name = f"shards-{shard_count}-games-{iterations}-first-{puzzle_seed if puzzle_seed is not None else 'auto'}"
    bundle = cache / name
    with (cache / ".prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not bundle.exists():
            with tempfile.TemporaryDirectory(dir=cache) as staging:
                staged = Path(staging) / "bundle"
                if sized:
                    first_seed = 119001 if puzzle_seed is None else puzzle_seed
                    prepare_fractures(staged / "public", staged / "private", first_seed - 1, iterations,
                                      shard_count=shard_count, attempts=100 if puzzle_seed is None else 1)
                elif puzzle_seed is None:
                    prepare_fractures(staged / "public", staged / "private", 71000)
                else:
                    prepare_fractures(staged / "public", staged / "private", puzzle_seed - 1, 1, attempts=1)
                staged.rename(bundle)
    return bundle


if __name__ == "__main__":
    out, config_path = sys.argv[1:]
    config = Experiment(**json.loads(Path(config_path).read_text()))
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "swarm-puzzle" / "fixtures-v1"
    bundle = fixture_bundle(cache, config.puzzle_seed, config.shard_count, config.iterations)
    os.environ["SWARM_WORKBENCH_LOCK"] = str(cache / ".diagnostic-gpu.lock")
    runner = Path(__file__).with_name("run_diagnostic.sh").resolve()
    os.execv(runner, [str(runner), str(bundle / "public"), str(bundle / "private"), out, config_path])
