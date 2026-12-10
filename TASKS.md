# Open tasks

Status: `[ ]` open · `[~]` in progress · `[x]` done

## Build (this session)
- [x] [A] Asset pipeline: load, normalise, Voronoi fracture, true poses, adjacency, anchors
- [x] [B] World engine: state, ticks, fit_score (noisy, per-agent), snap, remove, give, joint compare
- [x] [F] Scoring: adjacency %, pose error, silhouette IoU / SSIM
- [x] [G] Logging: append-only JSONL event log + replay
- [x] Tests: oracle = 100 %, random ≈ 0, no truth leakage, scope rules, tick accounting (54 tests)
- [x] Stress sweep of the asset pipeline (72 builds n≤300 + 6 at n=1000, all clean)
- [ ] Rerun stress with the new alignment-correctness invariant (n up to 1000)
- [x] Performance at n = 1000 shards / 100 agents (oracle: 42 ticks, 16.6 s)
- [x] Calibrate noise σ (30 and 100 shards, greedy, no comms; see WORKLOG). 100 shards with σ 0.1–0.2 leaves room below ceiling
- [ ] Decide noise σ and tick limit for the first topology sweep (needs comms layer)

- [x] Process metrics from logs: accuracy over time, t50/t90, removals, gives (`swarm/analysis.py`)

- [x] Persistent fit cache per puzzle, shared across runs/processes (warm run 31 s → 0.1 s, bit-identical)

- [ ] `World.history` keeps every action in memory (fine for 30–1000 shards × a few thousand ticks; for 1000 agents × 10k ticks stream to the log and trim)

## Later (not this session)
- [x] [C] Comms layer: neighbour-only messages, broadcast, shared token budget, per-message cap, rate limit, logged + replayed
- [ ] Swap the placeholder tokenizer (`approx4`) for the chosen model's tokenizer
- [ ] Rule-based gossip agent (P2 ABM) and a first topology sweep. **Needs a design decision first**: what is worth sharing under these physics? Candidates: (a) evidence pooling: each agent's noise is independent, so a joint compare plus messages gives several estimates of one pair (wisdom-of-crowds averaging); (b) warnings about wrong placements (only the placer can remove); (c) shard routing with `give` ("who can use shard X?"). Each predicts a different topology effect
- [ ] [D] LLM agent harness, prompts, tool schemas
- [x] [H] Viewer: self-contained HTML replay (logic verified per tick; WebGL pixels not yet checked in a real browser)
- [ ] Open `docs/viewer_example.html` in a browser and confirm it renders (couldn't be done headless)
- [ ] Viewer: network panel (agents as nodes, message flow on edges)
- [ ] Rough (non-planar) fracture surfaces (v2): planar Voronoi cuts are cleaner than real breaks
- [ ] Per-pixel textured rendering (current renderer uses per-triangle colour)
- [ ] Gravity / support: removing a shard leaves attached shards floating

## Design decisions still open
- [ ] Sub-assemblies: may two matching *unplaced* shards be glued off the vase? (now: no; joint compare is information only; see WORKLOG)
- [ ] Should held (unplaced) shards of other agents be visible to everyone? `World.held(a)` is public to code; decide what the LLM observation shows
- [ ] Shard counts per difficulty (proposal: 30 / 100 / 1000)
- [ ] Synchronous vs async rounds (built synchronous)
- [ ] Token budget size, per-message cap, messages per tick, broadcast charged once or per recipient (all configurable now)
- [ ] Cap on shards held per agent (only if hoarding shows up)
