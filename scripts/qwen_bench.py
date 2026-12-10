"""Benchmark a local Ollama model as a swarm agent across settings: thinking on/off, context
length, concurrent agents. Each setting runs `--trials` single decisions on real game
observations (scripts/ollama_check.py), executed in the engine.

Writes a markdown table (valid-action rate with Wilson 95 % CI; latency median and IQR;
decisions per second; generated and thinking tokens) to --out.

Usage: uv run python scripts/qwen_bench.py --model qwen3.5:4b --trials 12
"""
import argparse
import importlib.util
import itertools
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from swarm.asset import load_puzzle

spec = importlib.util.spec_from_file_location("ollama_check", Path(__file__).with_name("ollama_check.py"))
oc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oc)


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--trials", type=int, default=12)
    ap.add_argument("--out", default="docs/figures/qwen_bench.md")
    a = ap.parse_args()
    pz = load_puzzle(a.puzzle)
    env = subprocess.run(["systemctl", "show", "ollama", "-p", "Environment"], capture_output=True, text=True).stdout.strip()
    rows = []
    for think, ctx, par in itertools.product([False, True], [8192, 16384], [1, 4]):
        oc.post("/api/chat", {"model": a.model, "messages": [{"role": "user", "content": "hi"}], "stream": False,
                              "think": False, "options": {"num_ctx": ctx}})          # load at this context
        t0 = time.time()
        with ThreadPoolExecutor(par) as ex:
            res = list(ex.map(lambda s: oc.trial(a.model, think, ctx, s, pz), range(a.trials)))
        wall = time.time() - t0
        ok = sum(r["ok"] for r in res)
        lat = np.array([r["latency_s"] for r in res if "latency_s" in r])
        gen = np.array([r.get("output_tokens") or 0 for r in res])
        th = np.array([r.get("thinking_tokens_est") or 0 for r in res])
        lo, hi = wilson(ok, len(res))
        fails = {}
        for r in res:
            if not r["ok"]:
                fails[r["stage"]] = fails.get(r["stage"], 0) + 1
        rows.append(dict(think=think, ctx=ctx, parallel=par, n=len(res), ok=ok, ci=(lo, hi),
                         lat_med=float(np.median(lat)), lat_q=(float(np.percentile(lat, 25)), float(np.percentile(lat, 75))),
                         rate=len(res) / wall, gen=float(gen.mean()), think_tok=float(th.mean()), fails=fails))
        print(json.dumps(rows[-1]), flush=True)
    L = [f"# Local model benchmark: {a.model}", "",
         f"Each row: {a.trials} decisions on real 30-shard observations (seeds 0–{a.trials - 1}), each executed in the engine. "
         f"Ollama service environment: `{env or 'default'}`.", "",
         "| thinking | context | agents at once | valid actions [95 % CI] | latency median (IQR) s | decisions / s | generated tokens | thinking tokens (est.) | failures |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {'on' if r['think'] else 'off'} | {r['ctx']} | {r['parallel']} | {r['ok']}/{r['n']} "
                 f"[{r['ci'][0]:.2f}, {r['ci'][1]:.2f}] | {r['lat_med']:.2f} ({r['lat_q'][0]:.2f}–{r['lat_q'][1]:.2f}) | "
                 f"{r['rate']:.2f} | {r['gen']:.0f} | {r['think_tok']:.0f} | {r['fails'] or '–'} |")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
