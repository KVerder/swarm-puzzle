# Open tasks

Status: `[ ]` open · `[~]` in progress · `[x]` done. Details and numbers for everything done are in `WORKLOG.md`.

## Decisions needed (block the next phase)
- [ ] **Iterated rounds with LLM agents (user, 2026-12-10)**: 10 tries per agent group, only the 10th scored; between tries each agent writes a personal strategy log, and agents plan together over the network. No hand-tuned agent behaviour. Blocked on:
  - ~~which LLM~~ **decided: open-weights Qwen via Ollama on the home PC for trials** (`docs/OLLAMA_GUIDE.md`); the harness itself is still to build;
  - ~~whether thinking time counts against the 10-minute clock~~ **decided (user, 2026-12-10): it doesn't; thinking time and thinking tokens are measured separately** (`swarm/llm.py`, `cognition` log lines, `timeline()["cognition"]`);
  - same broken vase every try, or a fresh fracture per try (a fresh one stops agents memorising the answer);
  - what agents see after a practice try (e.g. which of their placements were wrong);
  - planning phase limits: exchanges per phase, tokens per message, log length.
- [ ] **Confirm two choices made while building pooling (2026-12-10):** (1) joint compare may target a *placed* shard ("second opinion"), otherwise no two agents can read the same held × placed pair; (2) perceived face sizes carry 15 % per-agent noise (exact sizes leaked the solution).
- [ ] **Next sweep design**: the first sweep shows a degree threshold set by the pooling rule (z, τ, n_max), and no flip. Options: sweep n_max and helping cost; add removal/warnings (cascades are the main error); add a copying channel (claims gossip with hops > 1) to test for a Lazer & Friedman flip.
- [ ] **Sub-assemblies**: may two matching *unplaced* shards be glued off the vase? Now: no, so joint compare is information only.
- [ ] **Visibility**: should agents see which shards other agents hold? (`World.held(a)` is public to code; the LLM observation must choose.)
- [ ] Shard counts per difficulty (proposal: 30 / 100 / 1000). Calibration: 100 shards is already hard for silent rule-based agents.
- [ ] Noise σ and tick limit for the first sweep (calibration suggests 100 shards, σ 0.1–0.2).
- [ ] Token budget size, per-message cap, messages per tick, broadcast charged once or per recipient (all configurable).
- [ ] Synchronous vs async rounds (built synchronous).
- [ ] Cap on shards held per agent (only if hoarding shows up).

## Next build steps
- [ ] 10-try loop for LLM groups (between-try feedback, planning over the network, strategy logs per `docs/PROTOCOL.md`); harness first version is built
- [ ] Rule ablations with `RuleAgent` (each rule off in turn) across graphs, ≥ 10 seeds
- [ ] Ollama prompt cache gets 0 hits with interleaved agents: check whether `OLLAMA_NUM_PARALLEL` (one slot per agent) restores it
- [ ] **Review `docs/PROTOCOL.md`** (10-try LLM protocol; six defaults to confirm), then build the harness
- [ ] Set `OLLAMA_NUM_PARALLEL` (4) on the service and re-run `scripts/qwen_bench.py` (currently no gain from parallel agents)
- [ ] Decide the time budget per puzzle size: 60 s on 30 shards lets 10 agents place ~5 of 27; graphs don't differ (time-bound). Options: 2–5 min, or fewer shards, or rules that save time (`docs/RULES_PLAN.md`)
- [ ] Confirm the physical speed assumptions (hand 0.6 m/s, 2.5 m/s², wrist 6 rad/s, 0.8 s per check) or measure them
- [ ] Implement the rule ablations in `docs/RULES_PLAN.md` (A4 self-correction + C4 warnings first: cascades are the main error mode)
- [ ] [D] LLM agent harness: observation builder, tool schemas over the engine actions, prompt, bounded memory
- [ ] [E] Inference backend (hosted dev model, then vLLM)
- [ ] Swap the placeholder tokenizer (`approx4`) for the chosen model's tokenizer
- [ ] Open `docs/viewer_example.html` in a normal browser and confirm it renders (logic verified per tick under Node; WebGL pixels not checkable headless here)
- [ ] Viewer: network panel (agents as nodes, message flow on edges)
- [ ] `World.history` keeps every action in memory: fine up to ~1000 agents × a few thousand ticks; for longer runs stream to the log and trim

## v2 / nice to have
- [ ] Rough (non-planar) fracture surfaces: planar Voronoi cuts are cleaner than real breaks
- [ ] Per-pixel textured rendering (renderer uses per-triangle colour)
- [ ] Gravity / support: removing a shard leaves shards attached to it floating
- [ ] Movement time / table positions (snap currently includes moving)
- [ ] Surface continuity (normals across the seam) as an extra fit-score cue; now used only to break ties in `snap`

## Done
- [x] Video at 10x (max 1 min, 60 fps, parallel rendering); rule-based target sweep (120 physical runs) with plots, 95 % CIs and rank tests (`docs/figures/physical_sweep/`); Qwen settings benchmark; prompt-sensitivity check
- [x] Physical time with PyBullet: motion-based durations, results after the motion, 60 s limit, MP4 renders, exact replay; code-reviewed (10 findings fixed)
- [x] Rules plan for rule-based agents (`docs/RULES_PLAN.md`)
- [x] Evidence-pooling agent (`swarm/pooling.py`) and first topology sweep (108 runs; results in WORKLOG 2026-12-10). Decision: agents share evidence (user, 2026-12-10)
- [x] Leak fixed: exact face sizes identified every true partner; sizes are now perceived with per-agent noise
- [x] [A] Asset pipeline: Voronoi fracture, true poses, faces, adjacency, anchors, leak-free ids/frames/face order
- [x] [B] World engine: ticks, fit (noisy, per-agent), joint compare, give, snap, remove, collisions, strict input validation
- [x] [C] Comms layer: neighbour-only messages, broadcast, shared token budget, per-message cap, rate limit
- [x] [F] Scoring: adjacency accuracy, placements, silhouette IoU, SSIM
- [x] [G] Logs: JSONL with code version, exact replay, analysis-only eval lines; process metrics (`analysis.py`)
- [x] [H] Replay viewer (one-file HTML)
- [x] Persistent per-puzzle fit cache (warm run 31 s → 0.1 s, bit-identical)
- [x] Baselines: oracle, random, greedy, sharing agent; calibration sweeps at 30 and 100 shards
- [x] Tests: 123 (unit, fuzz, cross-process determinism, regression for every bug found); stress sweeps up to 1000 shards (v5: 27/27 clean, all ~27,700 true pairs at n=1000 aligned) and oracle sweeps (27/27 perfect)

## Event-driven v2 experiment review

- [x] Inspect the model-facing comparison requests and responses, remove the per-agent turn limit from live runs, and display numerical comparisons in the 3D replay.
- [x] Exercise all ten matched fixtures with a controller that uses agent-visible information and audit completed and rejected placements.
- [ ] Match logical and physical action trajectories, reservations, durations, resulting poses and observations on the same initial states. Start with individual comparison and second opinion.
- [ ] Validate a clearer incoming-request protocol, preserve autonomous refusal and direct placement, and distinguish delivery from successful help in strategy feedback.
- [x] Test inventory-order sensitivity on paired opening prompts. Shuffling changed the selected source in nine out of ten cases.
- [ ] Validate distinct pair exploration, use of second opinions, attempted placements and recoveries in independent model cohorts.
- [ ] Parameterize graph input in the paired logical runner and counterbalance matched group order before estimating topology, density or learning effects. [Design and evidence](docs/EXPERIMENT_REVIEW.md)

## Ten-agent iterated assembly

- [x] Run the inference service in an isolated filesystem, give agents only their observations, and verify the private answer file is invisible to the running service.
- [x] Reserve participants and pieces during noisy comparisons, record the lift, tilt and return, and distinguish open edge searches from requests about a named pair.
- [x] State the final-iteration solve-time objective, log planning/decision/reflection tokens and allow graph-local voluntary collaboration.
- [ ] Validate physical trajectories against collision and visibility fixtures and calibrate communication time for the intended channel.
- [ ] Package the scheduler and versioned event schema, preserve old replay contracts, and preregister independent group replication, graph density and censoring. [Architecture review](docs/ARCHITECTURE_REVIEW.md)

## Complementary-edge protocol

- [x] Align selected outlines with opposed normals and expose a three-valued handedness cue. Preserve size-only comparisons for replay of older scores.
- [x] Test helper-selected vase targets, origin-linked voluntary relays, message lengths at 65 and 66 Mistral tokens, and private per-agent skill files.
- [x] Validate event IDs, decision attribution and identical scheduled/completed payloads in the active scheduler, auditor and replay. Publish historical skill files and label the two incomplete scored videos.
- [ ] Migrate reference tick/physics actions to the common environment transition contract. Test command-to-trajectory equivalence before combining data across backends.
- [ ] Validate context capacity for cumulative notebooks, request acceptance and placement behaviour in a new Mistral cohort. Calibrate ambiguity on held-out fractures. Measure decision opportunities across graph treatments before testing the topology hypothesis.

- [x] Hide passive neighbour inventories from the observation and structured action schema. Trace remotely learned IDs to delivered communication and verify empty opening reports.
- [x] Run matched communicated-inventory cohorts, replay all decisions, and distinguish reports, explicit relays, physical comparisons and placements.
- [x] Compare an observable solo positive control with an isolated Mistral on the same fracture, down to raw model responses.
- [ ] Validate a model-facing search interface on held-out solo fractures. Log distinct pair coverage, repeated action streaks, evidence-conditioned placements and agreement between reflections and actual events. Preserve all agent choices.
- [x] Give the solo agent a readable task manual and log its exact delivery and checksum separately from the changing strategy notebook.
- [ ] In a separately labelled solo study, give the reflection the agent's actual distinct-pair count, repeated comparisons, prior exact failures, and event operands. Verify that the resulting plan names a concrete change and that subsequent decisions carry it out.
- [ ] Test an agent-operated search worksheet over its own visible face dimensions and previous readings. Keep every legal direct pair selection and exact placement available. Compare on the same fracture seeds and decision windows before resuming topology trials.

- [x] Give solo Mistral an exact pre-execution cost quote from visible geometry, require approval and verify every charge against its quote.
- [x] Preserve the full private turn sequence, operands, failures and timings for decisions and reflection. Audit decoded prompts against the original event stream.
