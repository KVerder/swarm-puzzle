"""Check that a local Ollama model can play: show it a real game observation, let it pick one
action through tool calling, and run that action in the engine. Reports, per trial, whether
the call was a valid tool call, whether the engine accepted it, latency and generation speed.

Standard library only (talks to Ollama's HTTP API), so no extra dependency.

Usage (see docs/OLLAMA_GUIDE.md):
  uv run python scripts/ollama_check.py --model qwen3.5:4b
  uv run python scripts/ollama_check.py --model qwen3.5:9b --think --trials 10 --num-ctx 16384
  uv run python scripts/ollama_check.py --model qwen3.5:4b --parallel 10      # 10 agents at once
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import networkx as nx

from swarm.asset import load_puzzle
from swarm.engine import EngineConfig, World
from swarm.llm import usage_from_ollama

HOST = "http://localhost:11434"

TOOLS = [
    {"type": "function", "function": {
        "name": "fit",
        "description": "Hold a face of a shard you hold against a face of a shard on the vase (or another "
                       "shard you hold) and read how well they fit: a noisy score from 0 (no fit) to 1.",
        "parameters": {"type": "object", "required": ["my_shard", "my_face", "target_shard", "target_face"],
                       "properties": {"my_shard": {"type": "integer"}, "my_face": {"type": "integer"},
                                      "target_shard": {"type": "integer"}, "target_face": {"type": "integer"}}}}},
    {"type": "function", "function": {
        "name": "snap",
        "description": "Attach your shard to the vase, face against face. Only do this when you are confident.",
        "parameters": {"type": "object", "required": ["my_shard", "my_face", "target_shard", "target_face"],
                       "properties": {"my_shard": {"type": "integer"}, "my_face": {"type": "integer"},
                                      "target_shard": {"type": "integer"}, "target_face": {"type": "integer"}}}}},
    {"type": "function", "function": {
        "name": "request_compare",
        "description": "Ask a neighbour to look at the same pair too (a second, independent reading).",
        "parameters": {"type": "object", "required": ["my_shard", "my_face", "neighbour", "target_shard", "target_face"],
                       "properties": {"my_shard": {"type": "integer"}, "my_face": {"type": "integer"},
                                      "neighbour": {"type": "integer"}, "target_shard": {"type": "integer"},
                                      "target_face": {"type": "integer"}}}}},
    {"type": "function", "function": {
        "name": "wait", "description": "Do nothing this turn.",
        "parameters": {"type": "object", "properties": {}}}},
]
ARGS = {"fit": ["my_shard", "my_face", "target_shard", "target_face"],
        "snap": ["my_shard", "my_face", "target_shard", "target_face"],
        "request_compare": ["my_shard", "my_face", "neighbour", "target_shard", "target_face"],
        "wait": []}

SYSTEM = ("You are one of several agents rebuilding a broken ceramic vase. You hold some shards; some shards "
          "are already on the vase. Each shard has break faces; two shards belong together when a face of one "
          "fits a face of the other. Face sizes you see are rough estimates. Fit readings are noisy. "
          "Choose exactly one action by calling one tool. Use only ids that appear in the observation.")


def observation(w: World, me: int) -> str:
    lines = [f"You are agent {me}. Your neighbours: {w.neighbours(me)}.", "Shards you hold:"]
    for sid in w.held(me):
        d = w.describe_shard(sid, me)
        faces = ", ".join(f"face {f['face']} ({f['area_cm2']} cm2, {f['perimeter_cm']} cm)" for f in d["faces"])
        lines.append(f"- shard {sid}: glaze colour {d['mean_glaze_rgb']}; {faces}")
    lines.append("Open faces on the vase (nothing attached yet):")
    for sid, fi in w.open_faces():
        a, p = w.perceived_face_size(me, sid, fi)
        lines.append(f"- shard {sid} face {fi} ({a} cm2, {p} cm)")
    return "\n".join(lines)


def post(path, body, timeout=600):
    req = urllib.request.Request(HOST + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path):
    with urllib.request.urlopen(HOST + path, timeout=10) as r:
        return json.loads(r.read())


def trial(model, think, num_ctx, seed, puzzle, system=None):
    """One decision: fresh world (seeded), one model call, run the chosen action. For analysis
    only, fit/snap choices also report the pair's noise-free score (`true_score`; the model
    never sees it)."""
    w = World(puzzle, nx.cycle_graph(4), EngineConfig(seed=seed, noise_sigma=0.2))
    me = 0
    body = {"model": model, "stream": False, "tools": TOOLS, "think": think,
            "options": {"num_ctx": num_ctx, "seed": seed},
            "messages": [{"role": "system", "content": system or SYSTEM}, {"role": "user", "content": observation(w, me)}]}
    t = time.time()
    try:
        r = post("/api/chat", body)
    except urllib.error.HTTPError as e:
        return {"ok": False, "stage": "http", "error": e.read().decode()[:200]}
    dt = time.time() - t
    msg = r.get("message", {})
    u = usage_from_ollama(r, dt)
    out = {"latency_s": u["wall_s"], "prompt_tokens": u["prompt_tokens"], "output_tokens": u["output_tokens"],
           "thinking_tokens_est": u["thinking_tokens_est"],
           "gen_tok_per_s": round(r["eval_count"] / (r["eval_duration"] / 1e9), 1) if r.get("eval_duration") else None}
    calls = msg.get("tool_calls") or []
    if not calls:
        return {**out, "ok": False, "stage": "no tool call", "text": (msg.get("content") or "")[:160]}
    fn = calls[0]["function"]
    name, args = fn.get("name"), fn.get("arguments") or {}
    if name not in ARGS:
        return {**out, "ok": False, "stage": "unknown tool", "call": fn}
    try:
        action = (name, *[args[k] for k in ARGS[name]])
    except KeyError as e:
        return {**out, "ok": False, "stage": "missing argument", "call": fn, "error": str(e)}
    if name == "request_compare":       # engine order: my_shard, my_face, to, their_shard, their_face
        action = ("request_compare", args["my_shard"], args["my_face"], args["neighbour"],
                  args["target_shard"], args["target_face"])
    truth = None
    if name in ("fit", "snap"):
        try:
            truth = round(w.true_score(*action[1:]), 4)
        except Exception:  # noqa: BLE001 - invalid ids: the engine reports it below
            truth = None
    w.submit(me, action)
    res = w.step()[me]
    return {**out, "ok": bool(res["ok"]), "stage": "engine", "action": list(action), "true_score": truth,
            "result": res if res["ok"] else res.get("error")}


def main():
    global HOST
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=1, help="concurrent requests (agents acting at once)")
    ap.add_argument("--think", action="store_true", help="let the model think before acting (slower)")
    ap.add_argument("--num-ctx", type=int, default=8192)
    ap.add_argument("--host", default=HOST)
    a = ap.parse_args()
    HOST = a.host
    print("server version:", get("/api/version")["version"])
    names = [m["name"] for m in get("/api/tags")["models"]]
    if a.model not in names:
        raise SystemExit(f"model {a.model!r} not pulled; have: {names}. Run: ollama pull {a.model}")
    caps = post("/api/show", {"model": a.model}).get("capabilities", [])
    print(f"model {a.model}: capabilities {caps}")
    if "tools" not in caps:
        raise SystemExit("this model has no tool-calling support in Ollama; pick one tagged 'tools'")
    pz = load_puzzle(a.puzzle)
    t0 = time.time()
    with ThreadPoolExecutor(a.parallel) as ex:
        results = list(ex.map(lambda s: trial(a.model, a.think, a.num_ctx, s, pz), range(a.trials)))
    wall = time.time() - t0
    for i, r in enumerate(results):
        print(i, json.dumps(r))
    ok = sum(r["ok"] for r in results)
    lat = sorted(r["latency_s"] for r in results if "latency_s" in r)
    tot = {k: sum(r.get(k) or 0 for r in results) for k in ("prompt_tokens", "output_tokens", "thinking_tokens_est")}
    print(f"thinking spend (separate from game time): {sum(lat):.1f} s waiting in total; tokens: "
          f"prompt {tot['prompt_tokens']}, generated {tot['output_tokens']} "
          f"(of which thinking ~{tot['thinking_tokens_est']}, estimated)")
    print(f"\nvalid actions accepted by the engine: {ok}/{len(results)}")
    if lat:
        print(f"latency per decision: median {lat[len(lat) // 2]} s, max {lat[-1]} s; "
              f"{len(results) / wall:.2f} decisions/s overall with {a.parallel} in parallel")
    try:
        ps = get("/api/ps")["models"]
        for m in ps:
            vram = m.get("size_vram", 0)
            print(f"loaded: {m['name']}  {m['size'] / 1e9:.1f} GB total, {vram / 1e9:.1f} GB on GPU "
                  f"({100 * vram / max(m['size'], 1):.0f} %), context {m.get('context_length')}")
    except Exception as e:  # noqa: BLE001 - informational only
        print("could not read /api/ps:", e)


if __name__ == "__main__":
    main()
