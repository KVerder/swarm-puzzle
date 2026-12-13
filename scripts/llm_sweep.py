"""Run a time-boxed, batched Ollama sweep with one physical world per trial."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from itertools import count as seeds
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError

import networkx as nx

from swarm.asset import load_puzzle
from swarm.engine import EngineConfig, World
from swarm.fitcache import FitCache
from swarm.graphs import GRAPHS, make_graph
from swarm.llm import OllamaBackend
from swarm.llm_agent import LLMAgent
from swarm.physics import PhysicalTable, PhysicsConfig
from swarm.physrun import Recorder, run_physical
from swarm.runlog import RunLogger, read_log


def graph_for(name, count, seed):
    # Degree-four models need a small-graph fallback below five vertices.
    if count == 1:
        return nx.empty_graph(1)
    if count < 5 and name in {"lattice4", "random", "watts_strogatz", "barabasi_albert"}:
        if name == "barabasi_albert" and count > 2:
            return make_graph(name, count, seed)
        return nx.complete_graph(count)
    if count == 2 and name == "scale_free":
        return nx.path_graph(2)
    return make_graph(name, count, seed)


def conditions(count, seed):
    graphs = [(name, graph_for(name, count, seed)) for name in GRAPHS]
    return sorted(graphs, key=lambda pair: nx.density(pair[1]))


def append(path, record):
    with path.open("a") as stream:
        stream.write(json.dumps(record) + "\n")


def query_with_retry(agent, observation):
    for attempt in range(4):
        try:
            return agent.query(observation)
        except (URLError, TimeoutError) as exc:
            if attempt == 3 or (isinstance(exc, HTTPError) and exc.code < 500):
                raise
            time.sleep(2 ** attempt)


def trial(args, pool, puzzle_dir, puzzle, cache, name, graph, seed, path):
    world = World(puzzle, graph, EngineConfig(seed=seed, noise_sigma=0.2), fit_cache=cache)
    table = PhysicalTable(world, PhysicsConfig(seed=seed))
    agents = {
        i: LLMAgent(OllamaBackend("qwen3.5:4b", num_ctx=16384, seed=1000 * seed + i, timeout=90),
                    cap_s=args.seconds, n_tries=1)
        for i in world.agents
    }

    def decide(w, ready):
        for start in range(0, len(ready), args.batch):
            chunk = ready[start:start + args.batch]
            jobs = [pool.submit(query_with_retry, agents[i], agents[i].observation(w, i)) for i in chunk]
            for i, job in zip(chunk, jobs, strict=True):
                yield i, agents[i].apply_reply(w, i, job.result())

    start = time.monotonic()
    logger = None
    try:
        logger = RunLogger(path, world, {"agent": "llm", "model": "qwen3.5:4b", "graph": name,
                                          "puzzle_dir": str(puzzle_dir), "density": nx.density(graph),
                                          "seconds": args.seconds, "batch": args.batch, "num_ctx": 16384,
                                          "physics": vars(table.c)})
        score = run_physical(world, agents, table, args.seconds, logger=logger, decide=decide)
        return {
            **score, "wall_s": round(time.monotonic() - start, 3),
            "model_calls": sum(agent.calls for agent in agents.values()),
            "parser_errors": sum(agent.invalid_calls for agent in agents.values()),
            "engine_rejections": sum(not row["result"]["ok"] for row in world.history if "result" in row),
        }
    finally:
        if logger is not None:
            logger.close()
        table.close()


def render_last(record, out):
    """Re-run the logged decisions through physics without calling the model."""
    rows = read_log(out / record["log"])
    header = rows[0]
    graph = nx.empty_graph(header["n_agents"])
    graph.add_edges_from(header["edges"])
    puzzle_dir = header["meta"]["puzzle_dir"]
    world = World(load_puzzle(puzzle_dir), graph, EngineConfig(**header["engine"]),
                  ownership={int(k): v for k, v in header["ownership"].items()},
                  fit_cache=FitCache.for_puzzle_dir(puzzle_dir))
    table = PhysicalTable(world, PhysicsConfig(**header["meta"]["physics"]))
    by_tick = {}
    for row in rows:
        if row["type"] == "action":
            by_tick.setdefault(row["tick"], []).append(row)

    def decide(w, ready):
        for row in by_tick.get(w.tick, []):
            if "message" in row:
                w.submit_message(row["agent"], **row["message"])
            else:
                yield row["agent"], tuple(row["action"])

    video = out / "renders" / f'{record["agents"]:03d}-{record["graph"]}.mp4'
    video.parent.mkdir(exist_ok=True)
    try:
        recorder = Recorder(table, video, puzzle_dir, vase_path="polyhaven-antique-ceramic-vase-01.glb",
                            cap_s=header["meta"]["seconds"], max_len_s=30, fps=60,
                            workers=2, size=(960, 432),
                            title=f'Qwen 3.5 4B | {record["agents"]} agents | {record["graph"]}')
        run_physical(world, None, table, header["meta"]["seconds"], recorder=recorder, decide=decide)
        if world.state_digest() != rows[-1]["digest"]:
            raise RuntimeError("physical replay differs from the saved final digest")
        del recorder.snaps[30 * recorder.fps:]
        recorder.close()
    finally:
        table.close()
    return str(video.relative_to(out))


def schedule(args, completed):
    for count in (10, 1, 5, 20, 30, 50, 75, 100):
        names = GRAPHS if count > 1 else ["empty"]
        for seed in seeds():
            if all(completed[count, name] >= args.trials for name in names):
                break
            for name, graph in conditions(count, seed) if count > 1 else [("empty", nx.empty_graph(1))]:
                if completed[count, name] < args.trials:
                    yield count, seed, name, graph


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--hours", type=float, help="new time window in hours, also with --resume")
    parser.add_argument("--until-complete", action="store_true", help="run without a time cutoff")
    parser.add_argument("--trials", type=int, default=100)
    parser.add_argument("--batch", type=int, default=5)
    parser.add_argument("--resume", action="store_true", help="reuse the original deadline and saved scores")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.until_complete and args.hours is not None:
        parser.error("--until-complete and --hours are mutually exclusive")
    if not args.resume and args.seconds is None:
        parser.error("--seconds is required for a new sweep")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "logs").mkdir(exist_ok=True)
    plan_path = args.out / "plan.json"
    now = datetime.now(timezone.utc)
    if args.resume:
        plan = json.loads(plan_path.read_text())
        args.seconds, args.batch, args.trials = (plan[key] for key in ("seconds", "batch", "target_per_condition"))
        if args.hours is not None:
            if plan["deadline_utc"] is not None:
                plan.setdefault("previous_deadlines_utc", []).append(plan["deadline_utc"])
            plan["deadline_utc"] = (now + timedelta(hours=args.hours)).isoformat()
    else:
        plan = {"started_utc": now.isoformat(),
                "deadline_utc": (now + timedelta(hours=args.hours if args.hours is not None else 8)).isoformat(),
                "seconds": args.seconds, "batch": args.batch, "target_per_condition": args.trials,
                "model": "qwen3.5:4b"}
    plan.pop("render_reserve_s", None)
    if args.until_complete and plan["deadline_utc"] is not None:
        plan.setdefault("previous_deadlines_utc", []).append(plan["deadline_utc"])
        plan["deadline_utc"] = None
    cutoff = plan["deadline_utc"]
    plan["deadline_policy"] = ("finish the active trial and render afterward" if cutoff
                               else "finish all scheduled trials and render afterward")
    plan_path.write_text(json.dumps(plan, indent=2) + "\n")
    deadline = time.monotonic() + (datetime.fromisoformat(cutoff) - now).total_seconds() if cutoff else None
    latest = {}
    completed = Counter()
    scores = args.out / "scores.jsonl"
    scored_logs = set()
    if args.resume and scores.exists():
        for record in read_log(scores):
            key = record["agents"], record["graph"]
            completed[key] += 1
            latest[key] = record
            scored_logs.add(record["log"])
    cases = ([(10, i, "ring", make_graph("ring", 10, i)) for i in range(2)]
             if args.validate else schedule(args, completed))
    puzzles = {}
    with ThreadPoolExecutor(max_workers=args.batch) as pool:
        for count, seed, name, graph in cases:
            if deadline is not None and time.monotonic() >= deadline:
                break
            # Use the study puzzle for small groups and the available 100-shard puzzle for larger ones.
            size = 30 if count <= 27 else 100
            puzzle_dir = Path(f"build/p{size}_h0_s1")
            if size not in puzzles:
                puzzles[size] = load_puzzle(puzzle_dir), FitCache.for_puzzle_dir(puzzle_dir)
            puzzle, cache = puzzles[size]
            path = Path("logs") / f"{count:03d}-{name}-{seed + 1:03d}.jsonl"
            if str(path) in scored_logs:
                continue
            if (args.out / path).exists():
                archive = args.out / "previous-attempts"
                archive.mkdir(exist_ok=True)
                (args.out / path).rename(archive / f"{path.stem}-{time.time_ns()}.jsonl")
            record = {"agents": count, "seed": seed, "trial": seed + 1, "graph": name,
                      "edges": graph.number_of_edges(), "density": nx.density(graph), "log": str(path)}
            append(args.out / "started.jsonl", record)
            try:
                record.update(trial(args, pool, puzzle_dir, puzzle, cache, name, graph, seed, args.out / path))
            except Exception as exc:
                append(args.out / "failures.jsonl", {**record, "error": repr(exc)})
                print(record, repr(exc), flush=True)
                if args.validate:
                    raise
                if isinstance(exc, (URLError, TimeoutError)):
                    time.sleep(60)
                continue
            append(scores, record)
            completed[count, name] += 1
            latest[count, name] = record
            print(json.dumps(record), flush=True)
    for _, cache in puzzles.values():
        cache.close()
    for record in reversed(list(latest.values())):
        try:
            video = render_last(record, args.out)
            append(args.out / "renders.jsonl", {"log": record["log"], "video": video})
        except Exception as exc:
            append(args.out / "failures.jsonl", {"log": record["log"], "render_error": repr(exc)})
            if args.validate:
                raise
    (args.out / "finished.json").write_text(json.dumps({"finished_utc": datetime.now(timezone.utc).isoformat(),
                                                      "conditions_scored": len(latest)}) + "\n")


if __name__ == "__main__":
    main()
