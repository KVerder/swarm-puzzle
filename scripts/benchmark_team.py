"""Compare client concurrency on identical, frozen, public V2 observations.

No puzzle operations run. Repeat against separately configured Ollama services
to measure server parallelism. The /api/ps endpoint reports model residency,
not the number of parallel inference slots.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import json
import math
from pathlib import Path
import random
import time
from urllib.request import urlopen

from scripts import logical_pilot as pilot, paired_trials
from swarm import model_calls
from swarm.study import digest


def observations(path, count):
    with path.open() as stream:
        rows = (r["observation"] for r in map(json.loads, stream) if r["type"] == "decision")
        batch = list(islice(rows, count))
    if len(batch) != count or any(o.get("interface_revision") != 3 for o in batch):
        raise ValueError("provide enough decisions from an interface revision 3 trial")
    return batch


def measure(host, batch, workers, path, run, timeout):
    def call(item):
        index, obs = item
        try:
            reply = model_calls.traced(path, "benchmark", f"{run}.{index}", pilot.ask, host, obs, timeout)
            return reply["action"], reply["_audit"]
        except model_calls.CallError as error:
            return None, error.attempt

    with ThreadPoolExecutor(workers) as pool:
        start = time.monotonic()
        results = list(pool.map(call, enumerate(batch)))
        elapsed = time.monotonic() - start
    latencies = sorted(a["seconds"] for _, a in results)
    packets = [a.get("response", {}) for _, a in results]

    def total(field, divisor=1):
        if any(p.get(field) is None for p in packets):
            return None
        return sum(p[field] for p in packets) / divisor

    actions = Counter(cmd for cmd, _ in results if cmd)
    return dict(
        run=run, client_workers=workers, requests=len(batch), wall_seconds=elapsed,
        valid_per_second=sum(actions.values()) / elapsed,
        latency_p95_s=latencies[math.ceil(0.95 * len(latencies)) - 1],
        actions=actions, failures=Counter(a["failure_kind"] for cmd, a in results if not cmd),
        prompt_tokens=total("prompt_eval_count"), cached_tokens=total("prompt_eval_cached_count"),
        generated_tokens=total("eval_count"), summed_prefill_s=total("prompt_eval_duration", 1e9),
        summed_decode_s=total("eval_duration", 1e9),
    )


def run(args):
    if args.count < 4 or args.repeats < 1 or args.timeout <= 0:
        raise ValueError("need at least four decisions, one repeat and a positive timeout")
    batch = observations(args.trial, args.count)
    args.out.mkdir(parents=True)
    model = paired_trials.record_model(args.host, args.out)
    identity = digest(json.dumps([pilot.decision_request(o) for o in batch]).encode())
    calls = args.out / "calls.jsonl"
    rng = random.Random(42)
    with (args.out / "benchmark.jsonl").open("x") as stream:
        for repeat in range(args.repeats):
            for workers in rng.sample([1, 2, 4], 3):
                label = f"{repeat}.{workers}"
                warmup = measure(args.host, batch[:4], workers, calls, "warm." + label, args.timeout)
                row = measure(args.host, batch, workers, calls, label, args.timeout)
                with urlopen(args.host + "/api/ps", timeout=15) as response:
                    loaded = json.load(response)["models"]
                resident = next((m for m in loaded if m.get("digest") == model["digest"]), {})
                row.update(workload_sha256=identity, warmup_failures=warmup["failures"],
                           resident_vram_bytes=resident.get("size_vram"),
                           loaded_context=resident.get("context_length"))
                print(json.dumps(row), file=stream, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--host", default="http://127.0.0.1:11438")
    cli.add_argument("--count", type=int, default=12)
    cli.add_argument("--repeats", type=int, default=3)
    cli.add_argument("--timeout", type=int, default=120)
    run(cli.parse_args())
