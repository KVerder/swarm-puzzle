"""Time recorded comparisons on the original geometry and summarize Ollama's recorded timings."""
import argparse
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

import numpy as np

from scripts.logical_pilot import fit_reading
from swarm.fit import AREA_GATE, boundary_score


def profile(root, assets):
    durations = {"all": [], "aligned": [], "cached": [], "area_rejected": []}
    model = {"decision": [], "cost_review": [], "prediction": []}
    for game in range(1, 6):
        label = f"{game:02}"
        faces = json.loads((root / f"observations-{label}.json").read_text())["faces"]
        with np.load(assets / f"fracture-{label}/puzzle.npz") as archive:
            segments = {k: archive[k] for k in archive.files if k.endswith(("_seg0", "_seg1"))}
        with (root / f"model-games/trial-{label}.jsonl").open() as f:
            events = list(map(json.loads, f))
        inspections = {e["decision_id"] for e in events if e["type"] == "completed" and e["kind"] == "fit"}
        for e in events:
            if e["type"] in model and e["decision_id"] in inspections:
                model[e["type"]].append(e["reply"]["_audit"]["response"])
        for _ in range(3):
            cache = {}
            for event in events:
                if event["type"] != "measurement":
                    continue
                a, b = event["pair"]
                pair = tuple(sorted((a, b)))
                areas = [faces[f]["area_cm2"] for f in pair]
                category = "cached" if pair in cache else "aligned" if min(areas) / max(areas) >= AREA_GATE else "area_rejected"
                start = perf_counter_ns()
                if pair not in cache:
                    cache[pair] = boundary_score(faces, segments, *pair)
                clean, reading = fit_reading(faces, game - 1, event["agent"], a, b, clean=cache[pair])
                ms = (perf_counter_ns() - start) / 1e6
                assert abs(clean - event["clean"]) < 1e-10 and reading == event["noisy"]
                durations["all"].append(ms)
                durations[category].append(ms)
    return {
        "comparison_ms": {k: {"n": len(v), "mean": mean(v), "median": median(v), "p95": np.percentile(v, 95)}
                          for k, v in durations.items()},
        "archived_ollama_mean_seconds": {
            k: {metric: mean(r[metric] for r in v) / 1e9 for metric in ("total_duration", "prompt_eval_duration", "eval_duration")}
            for k, v in model.items()
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("assets", type=Path)
    args = p.parse_args()
    print(json.dumps(profile(args.root, args.assets), indent=2))
