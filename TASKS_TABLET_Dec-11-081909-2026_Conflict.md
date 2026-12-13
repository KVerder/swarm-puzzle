# Open tasks

Status: `[ ]` open · `[~]` in progress · `[x]` done. Details and numbers for everything done are in `WORKLOG.md`.

## Decisions needed (block the next phase)
- [ ] **What do rule-based gossip agents share?** (P2 ABM and the first topology sweep). Candidates: (a) evidence pooling: noise is independent per agent, so joint compares plus messages give several estimates of one pair; (b) warnings about wrong placements (only the placer can remove); (c) shard routing with `give` ("who can use shard X?"). Each predicts a different topology effect.
- [ ] **Sub-assemblies**: may two matching *unplaced* shards be glued off the vase? Now: no, so joint compare is information only.
- [ ] **Visibility**: should agents see which shards other agents hold? (`World.held(a)` is public to code; the LLM observation must choose.)
- [ ] Shard counts per difficulty (proposal: 30 / 100 / 1000). Calibration: 100 shards is already hard for silent rule-based agents.
- [ ] Noise σ and tick limit for the first sweep (calibration suggests 100 shards, σ 0.1–0.2).
- [ ] Token budget size, per-message cap, messages per tick, broadcast charged once or per recipient (all configurable).
- [ ] Synchronous vs async rounds (built synchronous).
- [ ] Cap on shards held per agent (only if hoarding shows up).

## Next build steps
- [ ] [D] LLM agent harness: observation builder, tool schemas over the engine actions, prompt, bounded memory
- [ ] [E] Inference backend (hosted dev model, then vLLM)
- [ ] Swap the placeholder tokenizer (`approx4`) for the chosen model's tokenizer
- [ ] Rule-based gossip agent + first topology sweep (after the decision above)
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
- [x] [A] Asset pipeline: Voronoi fracture, true poses, faces, adjacency, anchors, leak-free ids/frames/face order
- [x] [B] World engine: ticks, fit (noisy, per-agent), joint compare, give, snap, remove, collisions, strict input validation
- [x] [C] Comms layer: neighbour-only messages, broadcast, shared token budget, per-message cap, rate limit
- [x] [F] Scoring: adjacency accuracy, placements, silhouette IoU, SSIM
- [x] [G] Logs: JSONL with code version, exact replay, analysis-only eval lines; process metrics (`analysis.py`)
- [x] [H] Replay viewer (one-file HTML)
- [x] Persistent per-puzzle fit cache (warm run 31 s → 0.1 s, bit-identical)
- [x] Baselines: oracle, random, greedy, sharing agent; calibration sweeps at 30 and 100 shards
- [x] Tests: 123 (unit, fuzz, cross-process determinism, regression for every bug found); stress sweeps up to 1000 shards (v5: 27/27 clean, all ~27,700 true pairs at n=1000 aligned) and oracle sweeps (27/27 perfect)
