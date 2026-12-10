# The code base in 40 minutes

A reading order, from what the system does down to how. Each block has a time budget, files to open, and what you should be able to answer afterwards. Line numbers are kept current with the code (last updated 2026-12-10, after textured rendering).

## 0. The one-paragraph model (2 min)

A vase (`polyhaven-antique-ceramic-vase-01.glb`) is broken into shards. Agents sit on the nodes of a fixed communication graph. Each agent holds some shards and can: compare two faces (a noisy score), ask a graph neighbour for a joint compare, give a shard to a neighbour, snap a shard onto the vase, remove its own shard, and send text messages along graph edges. The question is how the graph's shape changes speed, cost and quality. Everything is deterministic given seeds and replays exactly from its log.

```
asset.py ──► Puzzle (shards, faces, true poses, adjacency)       [offline, build/]
                 │
engine.py ──► World: rules, actions, noise, messages, ticks      [the game]
   ▲   ▲            │ timer hook
   │   │            ▼
   │   │      physics.py: PyBullet table, motions → durations   [optional physical time]
   │   │
agents: baselines.py (oracle/random/greedy), pooling.py (evidence pooling)
runners: baselines.run (ticks) · physrun.run_physical (physical time + video)
runlog.py (JSONL log, replay) · scoring.py · analysis.py (metrics from logs)
```

## 1. Orientation (5 min)

- [README.md](../README.md): status, commands, module table.
- [TASKS.md](../TASKS.md): open decisions at the top. This is what is *not* settled.
- Skim the headings of [WORKLOG.md](../WORKLOG.md) only. It is the lab notebook: every result and bug with numbers. Come back to it for any "why".

You should know: which parts are built, which decisions are open.

## 2. The puzzle: `swarm/asset.py` (7 min)

Read in this order:
1. `build_puzzle` [asset.py:418](../swarm/asset.py:418): the pipeline in ~40 lines. Seeds on the wall mid-surface → Voronoi cells → cut the vase → split disconnected cells, merge dust → extract break faces → random local frame per shard (so poses don't leak) → anchors.
2. `fracture` [asset.py:184](../swarm/asset.py:184): cutting with `manifold3d.trim_by_plane`.
3. `extract_faces` [asset.py:279](../swarm/asset.py:279): a *face* = one planar break surface, with boundary samples (geometry) and colour samples (seam glaze).
4. `Puzzle.true_partner` [asset.py:355](../swarm/asset.py:355): the ground truth (face ↔ face). Only scoring and the oracle may touch it.

You should be able to answer: what is a face? Why are shard ids, frames and face order shuffled? (Leaks: see WORKLOG "Leak found".)

## 3. Perception: `swarm/fit.py` (4 min)

- `match_faces` [fit.py:71](../swarm/fit.py:71): aligns two faces in 2D (72-angle coarse search, then ICP), with tie-breaks for symmetric faces (bugs 7 and 11).
- `score_from_match` [fit.py:119](../swarm/fit.py:119): score = exp(−rms/1 mm) × area ratio × exp(−colour diff/0.08). True pairs score ~0.95–1.0, false pairs mostly < 0.4.

Skip `geometry.py` unless you want the maths.

## 4. The game: `swarm/engine.py` (10 min, the most important file)

1. Module docstring (top): the rules in prose.
2. `EngineConfig` [engine.py:42](../swarm/engine.py:42): every knob (noise σ, tick costs, token budget, message cap).
3. `World.step` [engine.py:381](../swarm/engine.py:381): one tick. Messages resolve first, then actions in a seeded random order; the optional `timer` replaces fixed durations.
4. Actions: `_act_fit` [engine.py:475](../swarm/engine.py:475) (scope rules; noisy score), `_act_accept_compare` [engine.py:513](../swarm/engine.py:513) (joint compare, including the "second opinion" against a placed shard), `_act_give` [engine.py:554](../swarm/engine.py:554), `_act_snap` [engine.py:565](../swarm/engine.py:565) (the engine solves the pose; collisions are rejected).
5. Noise: `_noise` [engine.py:106](../swarm/engine.py:106). Deterministic per (seed, agent, face pair): asking again gives the same answer, while two agents give independent answers. This is what makes pooling meaningful.
6. Observations: `open_faces` [engine.py:268](../swarm/engine.py:268), `describe_shard` / `perceived_face_size` [engine.py:207](../swarm/engine.py:207) (sizes are noisy on purpose: exact sizes gave the solution away).
7. Messages: `submit_message` / `_send` [engine.py:344](../swarm/engine.py:344): neighbours only, token cap, shared budget.

You should be able to answer: what can an agent see, what can it do, what does each action cost, and where would an LLM plug in? (Answer: an object with `act(world, me)`, optional `before_tick` and `observe`.)

## 5. An agent: `swarm/pooling.py` (6 min)

- Module docstring: the evidence-pooling policy in 6 bullets.
- `PoolAgent.act` [pooling.py:226](../swarm/pooling.py:226): help → snap → ask for a second opinion → scan. The whole decision procedure.
- `lcb` [pooling.py:116](../swarm/pooling.py:116): the snap rule (pooled mean − z·σ/√n ≥ τ).
- `before_tick` [pooling.py:125](../swarm/pooling.py:125): reading messages, relaying, sending.

Compare with `GreedyAgent` [baselines.py:49](../swarm/baselines.py:49) (no communication) and `OracleAgent` [baselines.py:21](../swarm/baselines.py:21) (cheats; upper bound).

## 6. Physical time: `swarm/physics.py` + `swarm/physrun.py` (5 min)

- `physics.py` docstring: the timing model.
- `PhysicalTable.on_action` [physics.py:456](../swarm/physics.py:456): each action becomes a motion plan (fetch, carry, hold); returns how long the agent is busy.
- `minjerk_duration` [physics.py:74](../swarm/physics.py:74): duration from distance and speed limits (2× human by default).
- `advance` [physics.py:576](../swarm/physics.py:576): runs PyBullet for one tick (0.1 s) and drives the carried shards.
- `run_physical` [physrun.py:41](../swarm/physrun.py:41): results reach an agent only after the motion. Only shards physically on the vase count at the time limit (cap up to 10 min; runs end when solved).
- `Recorder` [physrun.py:95](../swarm/physrun.py:95): 60 fps video, frames taken between physics substeps; messages drawn as beads running along network edges.
- `_skin_uv_normals` [physics.py:229](../swarm/physics.py:229): renders shards with the original model's 2K texture and smooth normals (break faces in plain clay). Comparison: `docs/render_flat_vs_textured.png`.

## 6a. Refined rule agent, graphs, LLM harness

- `swarm/rules.py` (`RuleAgent`): the agreed rules, each switchable (`rules={...}`); messages `ev`, `req`, `offer`, `bid`, `stuck`, `bad`.
- `swarm/graphs.py`: all graph models (`make_graph(name, n, seed)`).
- `swarm/llm_agent.py` (`LLMAgent`): observation builder, tool schemas, one action + one message + one note per turn; `scripts/llm_run.py` runs one physical try with a local model.

## 6b. Local LLM (planned agents)

- [LIT_REVIEW.md](../LIT_REVIEW.md): related research, for the blog post.

- [docs/OLLAMA_GUIDE.md](OLLAMA_GUIDE.md): running agents on a local Qwen model with Ollama.
- `swarm/llm.py`: Ollama backend and the thinking accounting (time and tokens per decision, logged as `cognition` lines; game time is physical only).
- `scripts/ollama_check.py`: shows a model one real observation, runs its chosen action in the engine, reports validity and speed. The LLM agent harness itself is not built yet.

## 6c. Results pipeline

- `scripts/physical_sweep.py` → `runs/<sweep>/` logs + summary; `scripts/plot_results.py` → `docs/figures/<sweep>/` (time series with 95 % CIs, `stats.md` with Kruskal-Wallis, Holm-corrected Mann-Whitney, Cliff's δ, Spearman with bootstrap CI).
- `docs/PROTOCOL.md`: the planned 10-try LLM protocol (draft).

## 7. Evidence trail: logs, replay, scores (1 min skim)

- `RunLogger` [runlog.py:42](../swarm/runlog.py:42) and `replay` [runlog.py:106](../swarm/runlog.py:106): every action is logged; replay re-runs it and checks a state hash every tick.
- `score_state` [scoring.py:87](../swarm/scoring.py:87), `pose_ok` [scoring.py:23](../swarm/scoring.py:23): correct = within 1 mm and 2°.
- `timeline` [analysis.py:13](../swarm/analysis.py:13): metrics from a log alone.

## If you have time left: run something (5 min)

```bash
uv run pytest -q tests/test_pooling.py
```
```bash
uv run python scripts/physical_run.py --puzzle build/p30_h0_s1 --agents 6 --graph ring --seconds 20 --fps 10 --out runs/physical/mine
```
Then open `runs/physical/mine.mp4` and `runs/physical/mine.jsonl` side by side: every line in the log is one thing you saw happen.

## Questions to check your understanding

1. Why can't an agent average away noise by asking the same compare twice?
2. Why did the first topology sweep favour degree, not edge count? (WORKLOG, "First topology sweep")
3. In physical mode, why does a fit take 2.1 s sometimes and 6 s other times?
4. Where would truth leak to an agent if `describe_shard` returned exact face areas?
