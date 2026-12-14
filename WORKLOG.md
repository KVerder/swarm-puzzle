# Work log

Chronological log of what was built, tested and decided. Newest at the bottom.

## 2026-12-09

- Repo initialised. Python 3.13 via `uv`; deps: numpy, scipy, trimesh, manifold3d, networkx, pillow, pytest.
- **Asset check.** The GLB in the folder is Poly Haven `antique_ceramic_vase_01` by James Ray Cock (blue floral transferware pattern, i.e. the vase the session summary means). License CC0, verified on [polyhaven.com/a/antique_ceramic_vase_01](https://polyhaven.com/a/antique_ceramic_vase_01) and [polyhaven.com/license](https://polyhaven.com/license), so committing it to a public repo is allowed. Mesh: 5024 verts / 9408 tris, one material, 2048² base-colour texture. Bounds 25.5 × 44.0 × 25.5 cm (Y up).
  - Not watertight as loaded, because UV seams split vertices. After merging vertices ignoring UV/normals: 4706 verts, watertight, consistent winding, Euler 2, one component → a valid closed volume. **No Blender repair or solidify needed.**
  - Hollow, open-top vessel. Wall thickness by ray cast from the axis: ~11 mm (y=5 cm), 15 mm (y=15, 25 cm), 13 mm (y=35 cm), 9 mm (rim). Floor ~27 mm thick.

### Built: asset pipeline [A] (`swarm/asset.py`)
- Load GLB, normalise (base at y=0, axis at x=z=0, metres), merge vertices for a watertight solid; keep the unmerged UV mesh + 2048² texture for colour lookups.
- **Seeds** on the wall mid-surface: sample the surface, ray-cast inward, move halfway through the wall. Reason: seeds spread through the wall's thickness would split it into inner/outer layers; mid-surface seeds give through-wall cuts, i.e. sherd-like shards. Heterogeneity `h` = fraction of seeds drawn from Gaussian clusters (σ = 2 cm); min seed spacing 2 mm.
- **Fracture**: Voronoi cell of seed *i* = vase trimmed by bisector half-spaces (`manifold3d.trim_by_plane`), for neighbours = Delaunay ∪ 24-NN (a superset is harmless: every bisector half-space contains the cell). Cells that come out disconnected are split into separate shards. Dust (< 5 % of median volume) is merged into the neighbour with the largest shared cut area.
- **Faces**: fracture faces are planar (Voronoi). Each triangle on a cut plane is classified to that plane; connected regions → faces. Per face: outward normal, area centroid, boundary segments, 64 boundary samples (geometry), 256 boundary samples with RGB from the texture (NaN where the point is inside the wall, not on the glazed surface).
- **Ground truth**: adjacency = faces on the same bisector with coincident centroids, equal area and opposed normals. True pose = world_from_local, local frame = shard centroid + **random rotation**; shard ids randomly permuted → neither ids nor local coordinates leak the solution.
- **Anchors**: 3 shards nearest (2 %, 45 %, 97 % of height) at azimuth 0°/120°/240°, preferring substantial pieces.
- Output: `build/p{n}_h{h}_s{seed}/puzzle.{npz,json}` + exploded preview PNG (`scripts/build_assets.py`).
- 30 shards: 2–3 s. 300 shards: ~17 s.
- Limitation [INFERENCE]: planar Voronoi cuts are cleaner than real ceramic fractures (rough, curved). Logged as v2 task.

### Built: renderer (`swarm/render.py`)
Numpy z-buffer rasteriser, orthographic, per-triangle colour + Lambert shading. Headless and deterministic. Colours are per triangle (texture sampled at the triangle centre), so the floral pattern shows as a coarse mosaic; good enough for scoring, not for pretty pictures.

### Built: fit (`swarm/fit.py`, `swarm/geometry.py`)
- `match_faces(A.face i, B.face j)`: put B's face against A's (normals opposed), then a 2D rigid alignment of the boundary curves: coarse search over 72 rotations about the area centroids, then symmetric point-to-polyline ICP. Returns the relative pose (used by `snap`), RMS residual, seam-colour difference, area ratio.
- Score = exp(−rms/1 mm) · exp(−tex/0.08), texture optional (knob).
- Measured on the 30-shard puzzle, 82 true pairs: residual ≤ 2.4 µm; recovered relative pose error ≤ 9 µm / 0.004°; true scores median 0.82 (with texture); random false pairs: max 0.31, 95th pct 0.06. ~10 ms per false pair, ~26 ms per true pair (cached in the engine).

### Built: engine [B] (`swarm/engine.py`)
Implements the rules from BUILD_PLAN. Synchronous ticks; actions: `fit`, `request_compare`/`accept_compare`/`decline_compare` (joint compare with a graph neighbour, both busy, each gets their own noisy score), `give` (neighbours only, ownership moves), `snap` (exact pose from geometry, collision check with manifold booleans, overlap > 1 % of the smaller volume rejects), `remove` (only the placer; never anchors), `wait`. Observations (free): `held`, `placed`, `open_faces` (geometric mates via KD-tree), `describe_shard` (volume, faces with area/perimeter, glazed area, mean glaze colour; no pose), inbox.
- **Noise**: per agent, deterministic: N(0,σ) keyed on SHA-256 of (seed, agent, the two faces). Re-querying the same pair returns the same number, so an agent can't average noise away; different agents disagree → the diversity Lazer & Friedman's effect needs.
- Simplifications [INFERENCE, revisit]: no movement time (snap includes moving); removing a shard leaves shards attached to it floating (no gravity); a decline costs no ticks.

### Built: scoring [F] (`swarm/scoring.py`), logs [G] (`swarm/runlog.py`), baselines (`swarm/baselines.py`)
- Scores: adjacency accuracy (true pairs with correct relative pose; anchor–anchor pairs excluded), placed correct/wrong (world pose within 1 mm / 2°; anchors fix the frame, so no alignment step is needed), silhouette IoU and SSIM over 5 fixed views vs the full vase.
- Logs: JSONL with header (puzzle params, engine config, graph, ownership), every action + result, per-tick state digest (SHA-256 of ownership/placement/poses), optional score snapshots, final. `replay()` re-runs a log and checks every action result and every digest.
- Baselines: Oracle (truth), Random (random snaps), Greedy (rule-based; fit held shards vs open faces one at a time; snap at once above 0.8, else best of scan above 0.5).

### Results: smoke runs, 30 shards, 4 agents, complete graph
| agent | noise σ | placed correct | wrong | adjacency acc. | sil. IoU | SSIM | ticks |
|---|---|---|---|---|---|---|---|
| oracle | 0 | 27/27 | 0 | 1.00 | 1.000 | 0.997 | 25 |
| random | 0 | 0/27 | 27 | 0.00 | 0.50 | 0.41 | 55 |
| greedy | 0 | 27/27 | 0 | 1.00 | – | – | 1524 |
| greedy | 0.1 | 27/27 | 0 | 1.00 | – | – | 1524 |
| greedy | 0.2 | 23/27 | 2 | 0.76 | – | – | 2028 |
All three logged runs replay exactly. Observation: silhouette IoU is a weak metric at the floor (random still covers ~50 % of the silhouette because shards are piled near the vase); adjacency accuracy is the primary metric, as planned.

### Bugs found by testing (and fixed)
1. **Greedy never snapped in time**: it only snapped after scanning all 400 queued candidates (800 ticks); it had found a 0.92 match at tick 1073 and ran out of ticks at 3000. Fix: snap immediately above an accept threshold (0.8).
2. **Dust merge dropped a real face**: when a dust fragment of cell 5 was merged into cell 13's shard, the (5,13) plane was deleted as "internal", but the big cell-5 shard still had a real face on that plane → that face had no partner. Fix: keep every plane (with both orientations); internal faces disappear geometrically anyway.
3. **ICP converged poorly**: true-pair pose error up to 155 µm (found by a test that changes a shard's local frame). Fix: symmetric ICP (both correspondence directions), 60 iterations max. Error now ≤ 9 µm.
4. **Score depended on argument order** by up to 0.007 (asymmetric seam-colour term). Fix: canonical face order in `true_score`; fit(A,B) == fit(B,A) exactly.
5. **Collision check counted a shard against itself** if it was already placed. Fix: skip self.
6. **Near-coplanar bisectors** (stress test, n=300, h=0.5, seed 0): a 0.09 mm² sliver went to face (51,234) on one side and (192,234) on the other → 4 unmatched faces. Fix: assign each triangle to the plane it fits best (smallest residual), and match partner faces with tolerance (centroid < 0.2 mm, area within 2 %).

### Tests (`uv run pytest`): 54 passed, ~70 s
Asset invariants (volume conserved to 1e-6, every face has exactly one partner, partners coincide in world, adjacency graph connected, anchors spread, local frames centred and randomly rotated, ids uncorrelated with height, deterministic, save/load roundtrip, heterogeneity widens size spread); fit (true pairs recover the pose, symmetry, AUC > 0.99, frame invariance, fit code never references truth); engine (every scope rule, tick costs, one action per tick, noise determinism/distribution/per-agent, snap/collision/remove/give/joint-compare rules, determinism, simultaneous-snap conflicts); scoring; baselines (oracle 100 % on complete, ring, empty and n=1 graphs; random < 10 %; greedy noise-free 100 %); replay (exact, and detects a tampered log).

### Fit score revision (after 100-shard measurements)
- Measured on 2500 random false pairs of the 100-shard puzzle: tiny faces scored high against any other small face (a 1.5 mm² face vs a 22 mm² one: 0.48), because the residual is absolute. Fix: score × area ratio, and faces whose areas differ by > 2× score 0 without alignment ("clearly different edge size, rejected at a glance"). The gate never rejects a true pair (true area ratios ≥ 0.99999).
- Same data: many false pairs are long wall strips of similar width that align to 0.5–0.8 mm rms. That is genuine ambiguity, not a bug.
- Seam colour: compare each sample with its 3 nearest on the other face and keep the best agreement. At sharp blue/white pattern edges the single nearest sample (~0.5 mm away) could land on the other colour; this had pulled true pairs down to 0.47.
- Result, noise-free:

| puzzle | texture | true min / median | false max / 99th pct | AUC |
|---|---|---|---|---|
| 30 shards | on | 0.88 / 0.97 | 0.34 / 0.15 | 1.0 |
| 30 shards | off | 0.998 / – | 0.73 / 0.36 | 1.0 |
| 100 shards | on | 0.51 / 0.99 | 0.38 / 0.25 | 1.0 |
| 100 shards | off | 0.991 / – | 0.73 / 0.49 | 1.0 |

  Texture off roughly doubles the best false scores, so as designed it is a strong ambiguity knob. Speed: ~4 ms per false comparison (57 % are rejected by the area gate), ~26 ms per true pair.

### Stress sweep (`scripts/stress_assets.py`)
- v1 (before fix 6): 48 builds, n ∈ {10, 30, 100, 300} × h ∈ {0, 0.5, 0.9} × 4 seeds: 2 failures, both n=300, h=0.5 (near-coplanar bisectors). Led to fix 6.
- 1000 shards, fixed code: ~56 s per build, 3,050 adjacent pairs; first 4 builds clean.

## 2026-12-10

### Bug 7 (found at 1000 shards): oracle placed a shard flipped by 180°
- Oracle at 1000 shards / 100 agents (Watts–Strogatz k=4, p=0.1): 995/997 correct, **1 wrong**. The oracle must be perfect, so this was an engine bug.
- Cause: 4 of 3,056 true pairs have near-symmetric faces (4–7 boundary segments, roughly rectangular wall strips). The coarse rotation search landed in the basin ~180° away; ICP converged there with 7–41 µm residual (true orientation: ~1 µm).
- Fix: refine up to 4 starting rotations (circular local minima of the coarse residual within 3× + 0.2 mm of the best), keep the lowest refined residual. Also fixed a related flaw: the ICP's starting residual was the half-resolution coarse value, which could stop refinement early.
- After: all 3,056 true pairs recover the true pose (max error 1 µm / 0.004°). Regression test with a chamfered rectangle at 7 angles; stress check now also asserts alignment correctness for every true pair.
- Oracle at 1000 shards / 100 agents: **997/997 correct in 42 ticks**, replay exact.

### Performance
- `held()`/`placed()` scanned all shards on every call (56 of 90 s in the 1000-shard oracle run). Now incremental sets; a randomized test checks them against a full recomputation after every tick (200 ticks of random snap/give/remove).
- Collision broad phase vectorised (bounding spheres), narrow phase unchanged (manifold intersection volume).
- 1000-shard oracle run: 90 s → 16.6 s, now dominated by the face alignment in `snap` (~15 ms each).

### Stress sweep v2 (fixed code): 72/72 builds clean (n ∈ {10,30,100,300} × h ∈ {0,0.5,0.9} × 6 seeds), 1000 shards 6/6 clean.

### Calibration, 30 shards, greedy agents, **no communication** (empty graph), 1500-tick limit, 2 seeds
| agents | texture | σ=0 | σ=0.1 | σ=0.2 | σ=0.3 |
|---|---|---|---|---|---|
| 1 | on | 0.22, 0.37 | 0.22, 0.37 | 0.22, 0.37 | 0.11, 0.30 (1 wrong) |
| 1 | off | 0.22, 0.37 | 0.22, 0.37 | 0.22, 0.37 | 0.07, 0.22 (2–3 wrong) |
| 10 | on | 1.0, 1.0 | 1.0, 1.0 | 1.0, 1.0 | 0.48, 0.78 (14, 4 wrong) |
| 10 | off | 1.0, 1.0 | 1.0, 1.0 | 1.0, 0.93 (1 wrong) | 0.48, 0.74 (12, 6 wrong) |
(placed-correct fraction per seed)
- A lone agent is **time-bound**: 1500 ticks = ~740 comparisons. Its few snaps are high-confidence ones, so noise up to 0.2 doesn't change them (checked in the logs: scores differ, decisions don't).
- 10 silent agents solve 30 shards completely up to σ = 0.2. At σ = 0.3 wrong placements cascade (greedy never removes a wrong shard, and later shards snap onto wrong ones).
- [INFERENCE] For 30 shards, the interesting regime for communication is σ ≈ 0.25–0.3, or bigger puzzles. A 100-shard calibration is next.

### Engine hardening (fuzz + malformed input)
- `tests/test_fuzz.py`: 4 settings (ring, star, complete, path; noise 0–0.3), 120 ticks each of random valid and invalid actions from every agent. After every tick it checks: anchors never move; every non-anchor shard has exactly one integer owner; placed ⇔ has pose; cached held/placed indices equal a full recomputation; **no two placed shards overlap**. Then the log must replay exactly. Passes.
- Bugs found by feeding malformed arguments (what an LLM tool call could send):
  8. `give(shard, 1.0)` was accepted, and the state would then hold `owner = 1.0` (a float), which breaks digests and replay.
  9. `fit(True, ...)` was accepted as shard 1.
  10. An empty action `()` crashed the engine (uncaught ValueError).
  Fix: every argument must be an integer (numpy ints accepted and converted; bools, floats and strings rejected with an error). A rejected action costs no ticks [INFERENCE: the LLM harness will charge tokens for it anyway; revisit if agents spam invalid calls].
- Logs now record the code version (git commit + whether `swarm/` had uncommitted changes). Replay of a log made by different code reports a note. Found because a calibration log written before the alignment fix no longer replayed: an expected divergence, now labelled as such instead of looking like nondeterminism.
- `scripts/render_run.py`: replays a log and renders the final state (correct = glaze colours, wrong = red, anchors = green) to PNG + GLB. A 30-shard run, 10 agents, σ = 0.3 (`docs/example_run_noise0.3.png`): the 12 wrong shards visibly stick out at wrong angles, which confirms the placement metric matches what you see.

### Calibration, 100 shards (98 free), greedy, no communication, 3000-tick limit, 2 seeds
Cells: correct/wrong placements per seed.
| agents | texture | σ=0.1 | σ=0.2 | σ=0.25 | σ=0.3 |
|---|---|---|---|---|---|
| 1 | on | 3/0, 0/0 | 2/3, 0/3 | 1/3, 0/3 | 2/7, 1/7 |
| 1 | off | 5/6, 1/3 | 5/7, 1/4 | 0/9, 1/5 | 0/12, 0/8 |
| 10 | on | 41/5, 21/6 | 21/16, 11/19 | 12/31, 11/22 | 2/57, 5/37 |
| 10 | off | 24/14, 11/15 | 9/35, 15/27 | 10/51, 8/44 | 2/74, 6/61 |
- 100 shards is already hard for silent rule-based agents, even at σ = 0.1: 10 agents place 21–41 shards correctly and 5–6 wrong in 3000 ticks.
- The wrong placements come from greedy's fallback rule (snap the best of a ~400-candidate scan if it is ≥ 0.5). The maximum of hundreds of noisy false scores regularly clears 0.5: a multiple-comparisons effect, not a fit defect (noise-free AUC = 1.0). Each wrong shard adds open faces that invite further wrong snaps, so errors cascade.
- Texture off: more wrong placements at every σ, as expected (false pairs score up to 0.73).
- [INFERENCE] For the study: rule-based silent agents leave plenty of room below ceiling at 100 shards with σ ≈ 0.1–0.2. That's the regime where sharing information (and removing wrong shards) can show an effect. The greedy agent's thresholds are a baseline design choice, not part of the environment.

### Leak found and fixed: face indices
- Face order came from the fracture order (nearest-neighbour cut first), so partner faces shared an index **twice as often as chance**: P(i = j) 0.29–0.32 vs 0.14–0.15 expected, at 30, 100 and 1000 shards. An agent could have exploited "try face 0 against face 0 first".
- Fix: per-shard random permutation of face order, plus triangle and vertex order (defence in depth). Regression test: P(i = j) within 3.5 SD of chance on a 100-shard build; face triangles still lie on their plane and are clay-coloured.
- Added a test that agent-facing outputs (`describe_shard`, inbox) contain no poses, cell ids or plane keys. The plane key is identical for partner faces, so exposing it would give the solution away. It stays internal to the puzzle file.
- Cached builds in `build/` were rebuilt. Calibration runs above used the pre-fix builds. The greedy agent shuffles its candidates, so face order did not affect it.

### Review pass of the engine
- Read through `engine.py`. Fixed: `submit()` with an unknown agent id crashed later inside `step()` (now a ValueError at submit time); a custom ownership map wasn't validated (a missing shard gave an unclear KeyError, and a float or out-of-range agent id was accepted). Both tested.
- Checked and left as is (deterministic, intended): joint-compare acceptance depends on the seeded within-tick order (if the requester's own action resolves first, it is busy and the accept fails); requests can be accepted in ticks t+1 … t+ttl; snapping onto an already-mated face is caught by the collision check (tested).
- **Cross-process determinism**: same build + 6-agent noisy greedy run under PYTHONHASHSEED 1, 2, 3 → identical puzzle hash, identical final state digest, identical score. Added as a test (subprocesses with different hash seeds).

### Load test of give / joint compare (`ShareAgent`, 100 shards, 10 agents, σ = 0.1, 1500 ticks)
- `ShareAgent` = greedy + accepts compare requests + occasionally requests one + gives away shards it failed to place in 2 full scans. It is a load test, not a research agent.
- **Protocol flaw found**: accepting required the requester to be idle in that same tick. Requesters keep working, so 253–269 of ~340 accepts failed with "requester busy" (~76 %). Fix: an accepted compare starts when the requester finishes its current action (the acceptor waits), then both are busy for the cost. Accept success went from 24 % to 98 % (298/303). Test added.
- With 400-candidate scans, a full scan takes ~800 ticks, so the "give after 2 failed scans" rule never fired in 1500 ticks. With 60-candidate scans, 8 gives happened on a ring. Gives are also covered by the fuzz test.
- Remaining "busy" errors (~1 %): an agent's own action is pre-empted in the same tick by a neighbour accepting its compare request. Deterministic and intended.
- All runs replay exactly.

### Design gap (needs a decision, not fixed)
Joint compare can establish that two **unplaced** shards fit, but `snap` needs a placed target, so they cannot be joined off the vase (no "glue two sherds into a sub-assembly"). Options: (a) keep as is; joint compare is then only information ("place Y right after X"); (b) add a pre-assembly action that fuses two held shards into one rigid group. (b) changes the puzzle (bottom-up assembly) and the scoring path. [INFERENCE] (a) is simpler and keeps the anchors meaningful; (b) is closer to how people actually reassemble pottery.

### More checks
- **P0 sanity check from BUILD_PLAN**: all shards at their true poses vs the unbroken vase, 5 views: silhouette IoU > 0.999 at each view. Test added.
- **UV orientation**: my texel lookup (glTF v flipped) agrees with trimesh's own UV→colour conversion to a mean of 0.4/255 per channel; the unflipped alternative differs by 31/255. Test added.
- **Oracle sweep** (`scripts/oracle_sweep.py`): 27 builds (n ∈ {30, 100, 300} × h ∈ {0, 0.5, 0.9} × 3 seeds), small-world graphs with 6–20 agents. Oracle 100 % on all 27, every log replays exactly. Ticks: 16–21 (n ≤ 100), 53 (n = 300).

### Heterogeneity was confounded with shard count (fixed)
- Found in the oracle sweep output: with h = 0.5, 30 seeds gave only 22–27 shards and 100 gave 92–93. Measured: at h = 0.5, 4–8 of 30 raw pieces fell under the dust cut (5 % of the *median* volume, which itself shrinks as h rises).
- Root cause: a fixed cluster width (σ = 2 cm) for every n. At 30 seeds it packed ~13 seeds into a few cm (crumbs that then got merged); at 1000 seeds it was wider than the normal seed spacing (barely any clustering).
- Fix: σ = 0.5 × uniform seed spacing, where spacing = √(mid-wall area / n). The dust cut is now 2 % of the *mean* shard volume (vase volume / n), a fixed reference.
- After (3 seeds each): shard count within ~1 % of n at every (n, h), one exception (27 of 30). Size spread (CV) increases with h at every n: about 0.55 / 0.9 / 1.4 for h = 0 / 0.5 / 0.9. h now means the same thing at every shard count. Regression test added.
- Cached builds rebuilt. Calibration results above were measured on h = 0 puzzles, so they are unaffected.

### Process metrics from logs (`swarm/analysis.py`)
- The logger now also writes analysis-only `eval` lines: every successful placement with whether it was correct, and every removal. These are ground truth, so they live only in the log; the engine's action results (what an agent could be shown) carry no correctness field (tested).
- `timeline(log)` builds the correct/wrong curve per tick from the log alone (no replay), plus t50 / t90 / t100, total wrong placements, removals, gives, joint compares, failed actions and actions per agent. Tested against final scores for oracle, random and noisy greedy runs, including a place-then-remove sequence.

### Re-sweeps on the new asset code
- Oracle sweep v2 (27 builds, n ≤ 300, h ∈ {0, 0.5, 0.9}): **27/27 perfect**, every log replays exactly.

### Scale: 1000 agents on 1000 shards (Barabási–Albert, m = 2)
- Oracle: all 997 free shards correct in 12 ticks (t50 = 6, t90 = 9), 14.6 s wall time; peak memory 267 MB.
- Greedy (σ = 0.1, 50-candidate scans): 2.3 s per tick, almost all of it fit computations (~500 new comparisons per tick at 4–10 ms each). Negligible next to LLM latency; for rule-based sweeps a fit cache shared across runs would help (task added).
- Geometry unit tests added (Haar-uniform rotations, pose inverse, right-handed plane bases, face frames put faces against each other, point–segment distance).

### Persistent fit cache (`swarm/fitcache.py`)
- SQLite per puzzle (WAL, safe for several processes). Keys are directional (a, fa, b, fb) exactly as the engine asks, so cached runs are **bit-identical** to uncached ones (test compares full action histories and state digests: none / cold / warm). It stamps itself with a fingerprint of the puzzle files and of `fit.py` + `geometry.py`, and wipes itself on mismatch (tested).
- Benchmark, 100 shards, 10 greedy agents, 800 ticks: no cache 31.4 s, cold cache 31.3 s, **warm 0.1 s**, same final digest. 4 concurrent processes with different seeds wrote one cache without errors; each already got ~60 % hits from the others' entries. Used by `scripts/calibrate.py`.

### Built: communication layer [C] (in `swarm/engine.py`)
- `submit_message(agent, to, text)`: `to` is a graph neighbour or `"all"` (every neighbour). Messages resolve in each tick before actions (seeded order), land in the recipients' inboxes, and are read next tick. They don't occupy the agent, so it can also take one physical action that tick.
- Limits: shared token budget for all agents (`token_budget`), per-message cap (`msg_cap_tokens`, default 150 as in BUILD_PLAN), `max_msgs_per_tick` per agent (default 1). Broadcast cost is charged once by default (the text is generated once); `broadcast_charges_per_recipient=True` charges per recipient.
- Tokenizer: placeholder `approx4` = ⌈UTF-8 bytes / 4⌉ [INFERENCE: rough for English BPE]. Must be swapped for the chosen model's tokenizer before real runs.
- Logged as `action` lines with a `message` field and its result (tokens, cost, recipients). Replay re-sends them and compares results. The state digest includes tokens used. `timeline()` reports messages sent/failed, message tokens, messages per directed edge.
- Tests (12): counter, neighbour-only delivery, broadcast cost both ways, cap, shared budget across agents (exact fit and overflow), rate limit, messages don't block actions, bad recipients (non-neighbour, "1", 1.0, None, True), bad text, replay + analysis with the budget running out. The fuzz test now mixes in random valid and invalid messages under a 3000-token budget (budget never exceeded, exact replay).
- Open (unchanged, now just config values): budget size, cap, tokenizer, broadcast charging, messages per tick.

### Bug 11 (stress, 1000 shards, h = 0.9, seed 1): exactly symmetric face flipped
- 1 of 3,070 true pairs was snapped rotated 180° (7 mm off). Its face is a 10 × 0.8 mm strip (4 edges, 7.8 mm²) cut straight through the wall, where the mesh's inner and outer facets are parallel. That makes it an exact parallelogram: both orientations fit with ~10 nm residual. Geometry cannot decide; the multi-start fix (bug 7) only helps when the residuals differ.
- First attempt: break ties (< 1 µm) by **surface continuity** (normal of the shard's own surface on both sides of the seam). That does not decide this case: flipping such a strip is the shard turned inside-out, and the local surface normals map onto each other exactly (both orientations score 1.0).
- Fix: on ties, surface continuity first, then **seam colour** (glaze vs inner wall, which is what you would see). This affects only which pose `snap` picks among geometrically equivalent ones. The score agents see still follows the texture knob.
- New per-sample data in faces: `snormals` (surface normal across each boundary sample). Builds were rebuilt; fit caches are invalidated automatically (fit code fingerprint).
- After: all 3,070 + 3,056 true pairs in two 1000-shard builds align correctly. Synthetic regression test (symmetric strip in 6 random frames); negative control: with colours removed, 2 of 6 come out flipped, so the test catches the bug.
- [INFERENCE] Residual risk: a symmetric strip whose two ends also have the same colour remains ambiguous, as it would be for a person. Collisions with already-placed neighbours often catch the wrong orientation; the stress sweep keeps checking every true pair.

### Built: replay viewer [H] (`scripts/export_viewer.py`, `scripts/viewer_template.html`)
- Replays a run log, records every placement/removal with its pose, and writes **one self-contained HTML file** (shard meshes and events embedded; three.js 0.160.0 from jsDelivr). Tick slider, play button, colour modes: glaze / correct–wrong (red wrong, green anchors) / placed-by-agent. Script errors are shown on the page. Example: `docs/viewer_example.html` (30 shards, 10 agents, σ = 0.3).
- Verification:
  - Headless Firefox: page and CDN imports load; no WebGL there, and the error is displayed as designed.
  - The Chrome extension couldn't reach this machine's localhost, and there is no X display, so **actual WebGL pixels are not verified**. Open the file in a normal browser to check.
  - Logic: `tests/viewer/harness.mjs` runs the page script under Node with the real three.js + jsdom (renderer stubbed) and checks, at **every one of 1,501 ticks**, that the correct/wrong counts and visible shards match `timeline()` from the log, and that every visible shard's matrix equals its logged pose.
  - Found on the way: the exporter stamped events one tick later than the log's convention, which could show a placement one tick late. Fixed; the all-tick check passes.
- End-to-end on the build that exposed bug 11 (1000 shards, h = 0.9, seed 1; 100 agents, small-world): oracle 997/997 correct in 41 ticks.

### Stress sweep v5 (after bug 11 fix; checks every true pair's alignment)
27 builds: n ∈ {100, 300, 1000} × h ∈ {0, 0.5, 0.9} × 3 seeds → **27/27 clean**. The 9 builds at 1000 shards hold 27,700+ true pairs, all aligned correctly (with the volume, partner, watertightness, connectivity and anchor checks).

## Session summary (2026-12-09 → 12-10)
- Built: asset pipeline [A], world engine [B], comms layer [C], scoring [F], logs + replay + process metrics [G], replay viewer [H], fit cache, baselines, calibration, stress/oracle sweeps.
- 123 tests. Every bug found has a regression test.
- **11 bugs found by testing and fixed**: greedy never snapping in time, dust merge dropping a real face, ICP under-converging, order-dependent score, self-collision, near-coplanar sliver mismatch, flipped near-symmetric faces, float/bool/empty actions, plus the exactly symmetric strip.
- **Also fixed**: a joint-compare protocol flaw (76 % of accepts failing), two leaks (face index order; plane keys kept out of observations), and heterogeneity changing the shard count.
- Not verified: the viewer's WebGL rendering in a real browser (its logic is verified tick by tick).
- Open decisions are listed at the top of `TASKS.md`.

## 2026-12-10: evidence-pooling agents and the first topology sweep

**Decision (user, 2026-12-10):** rule-based gossip agents share *evidence*: their noisy fit readings.

### Engine change: second-opinion compares
- Problem: only the holder of shard x can measure x against the vase, so no two agents could ever read the same held × placed pair. Pooling of independent readings was impossible.
- Change: `request_compare` may name a **placed** shard as the neighbour's side. The neighbour (graph edge required) helps hold the requester's shard against it; both are busy for `cost_joint_fit`; each gets its own noisy reading. The acceptor's action result now names the pair. If the placed shard is removed before acceptance, the accept fails. Tests: `test_second_opinion_on_placed_shard`, `test_second_opinion_target_removed`.
- [INFERENCE] Physically plausible ("come and look at this with me") and within the user's rule "agents that can communicate can jointly compare shards". Flagged as a decision I made; easy to switch off.

### Leak found and fixed: exact face sizes
- `describe_shard` reported each face's area (0.001 cm²) and perimeter (0.01 cm). A planar break gives both faces of a true pair the same polygon, so **the closest area identified the true partner in 400/400 checks** (100 shards, 590 faces). An agent could have solved the puzzle by sorting areas, with no fits.
- Rounding does not help: identical values land in the same bin. 25 % log bins still kept the partner in 100 % of cases while cutting candidates to 8 %.
- Fix: perceived sizes carry per-agent noise like fit scores: true value × exp(`size_noise` · N(0,1)), keyed on (seed, agent, face), 2 significant figures; `size_noise` = 0.15 by default (new `EngineConfig` field; a second ambiguity knob). `describe_shard(sid, viewer)` now needs the viewing agent; `perceived_face_size(viewer, sid, face)` is the direct call. Regression test: the nearest perceived area is the true partner in < 50 % of faces (was 100 %).

### Agent: `swarm/pooling.py` (`PoolAgent`)
- Scan held faces × open faces one fit at a time, **ordered by perceived size similarity** (area and perimeter); the queue is rebuilt when the open faces or held shards change.
- Report own readings ≥ 0.5 and every second-opinion reading to all neighbours as plain text (`ev 12.3>45.0 0.734 a7 h1`; several items per message up to the token cap). Relay received readings until they have travelled `hops` edges.
- Pool: mean of distinct agents' readings of a pair (an agent's repeated reading is identical, so it counts once).
- Snap when mean − z·σ̂/√n ≥ τ (σ̂ = true σ: rule-based agents know the noise level; τ = 0.6) and no known claim on the same open face or same held face has a higher pooled mean. Otherwise ask a neighbour not yet asked for a second opinion when mean ≥ 0.5 and n < 5. Accept every incoming request before own work.
- `talk=False` (or no neighbours) gives the silent control: snap iff reading − z·σ̂ ≥ τ. Test: on an empty graph, talk on and off end in the identical state.
- Runner: `run()` now calls an optional `before_tick(world, agent)` hook every tick for every agent (busy or not) to read the inbox and send messages.
- Bug found in the agent: when a neighbour accepted its compare request in the same tick, the agent's own fit failed ("busy"), and the pair was still marked as tried, so it was never measured. Fixed: failed fits go back to the queue.
- Tests (`tests/test_pooling.py`, 5): message round trip, pooling arithmetic, a 4-agent ring run (second opinions happen, some pair gets ≥ 2 readers, messages only on edges, ≥ 20 correct and ≤ 2 wrong on 30 shards, exact replay), silent mode sends nothing, empty graph = silent.

### Smoke results, 100 shards, 10 agents, 3000-tick limit, 1 seed
- Before size ordering, the search was the bottleneck: about 14,500 fits, nearly all false pairs, and only 31–36 correct after 3000 ticks. Pooling had little to act on.
- With size ordering (correct / wrong):

| σ | silent | ring | complete |
|---|---|---|---|
| 0.2 | 67 / 31 | 95 / 1 | 95 / 1 |
| 0.3 | 14 / 81 | 49 / 46 | 35 / 62 |

### First topology sweep (`scripts/topology_sweep.py`, report: `scripts/sweep_report.py`)
Setup: 100-shard build (98 free), 10 agents, `PoolAgent` (τ = 0.6, n_max = 5, hops = 1), texture on, size noise 0.15, 3000-tick limit. Graphs: empty (0 edges), ring (10), small world (ring rewired, p = 0.3, 10 edges), 4-regular lattice (20), star (9), complete (45). Summary: `runs/sweep1/summary.jsonl` (108 runs); every run's full log is in `runs/sweep1/` (not in git: `runs/` is ignored). Cells are mean ± SD over seeds.

**Permissive rule z = 1** (3 seeds): wrong placements everywhere (σ 0.2: 6–23 wrong per run on average; σ 0.3: 55–76). A single reading can clear the bound, and over thousands of comparisons false readings that high occur. The topology differences are within the seed spread. Not a usable rule; kept as a record.

**z = 2, σ = 0.2** (6 seeds):

| graph | edges | correct | wrong | t50 (ticks) | 2nd opinions | msg tokens |
|---|---|---|---|---|---|---|
| empty | 0 | 92 ± 4 | 0 ± 0 | 1278 ± 176 | 0 | 0 |
| ring | 10 | 98 ± 0 | 0 ± 0 | 691 ± 90 | 237 ± 12 | 2880 ± 146 |
| small world | 10 | 89 ± 17 | 8 ± 16 | 810 ± 201 | 246 ± 21 | 3047 ± 251 |
| lattice4 | 20 | 96 ± 6 | 2 ± 4 | 645 ± 62 | 245 ± 20 | 2868 ± 184 |
| star | 9 | 98 ± 1 | 0 ± 0 | 848 ± 44 | 198 ± 16 | 2899 ± 205 |
| complete | 45 | 98 ± 0 | 0 ± 0 | 654 ± 54 | 245 ± 28 | 2822 ± 246 |

**z = 2, σ = 0.3** (6 seeds):

| graph | edges | correct | wrong | t50 reached | 2nd opinions | msg tokens |
|---|---|---|---|---|---|---|
| empty | 0 | 0 ± 0 | 0 ± 0 | 0/6 | 0 | 0 |
| ring | 10 | 30 ± 11 | 0 ± 0 | 0/6 | 1184 ± 152 | 12695 ± 1515 |
| small world | 10 | 19 ± 10 | 0 ± 0 | 0/6 | 1088 ± 104 | 12002 ± 1065 |
| lattice4 | 20 | 90 ± 5 | 0 ± 0 | 6/6 (t50 1835 ± 256) | 1497 ± 79 | 14746 ± 823 |
| star | 9 | 2 ± 1 | 0 ± 0 | 0/6 | 573 ± 83 | 7516 ± 1133 |
| complete | 45 | 82 ± 16 | 2 ± 5 | 6/6 (t50 2161 ± 443) | 1480 ± 146 | 14597 ± 1419 |

Findings:
- Pooling helps strongly. At σ = 0.3 silent agents place nothing, because a single reading can never clear the bound. 4-regular and complete graphs place 82–90 of 98 with ~0 wrong. At σ = 0.2 any connected graph halves the time to 50 % (empty 1278 → 645–848 ticks).
- **Degree, not edge count, decides.** [INFERENCE from the rule's arithmetic, matching the data] At σ = 0.3 a snap needs mean − 0.6/√n ≥ 0.6. Clipped true readings average ≈ 0.85–0.9, so about 5 readers are needed: the agent plus 4 neighbours. Graphs where every agent has ≥ 4 neighbours (lattice4, complete) succeed. Degree-2 graphs (ring, small world) stall at 19–30. The star fails (2) because 9 of 10 agents have a single neighbour. Complete (45 edges) is no better than lattice4 (20 edges), and costs the same tokens, because `n_max` = 5 caps asking.
- **No sparse-beats-dense flip.** [INFERENCE] Pooling independent readings has no premature-convergence channel (nobody copies a solution), so more neighbours can only help, up to the `n_max` cap. A Lazer & Friedman-style flip would need a copying or conformity mechanism, or a real cost of being interrupted to help. Here helping costs 2 ticks and was cheap relative to the gain.
- **Remaining errors are cue ambiguity plus cascades.** Traced: small world, σ = 0.2, seed 1. Agent 4 pooled three readings (0.71, 1.00, 0.83; bound 0.617 ≥ 0.6) of a **false pair whose noise-free score is 0.64**, above τ, so pooling converged confidently on the wrong answer. That one wrong shard was followed by 38 more (55 correct / 39 wrong). Pooling cannot fix a pair whose true score is ambiguous; removing wrong shards could limit the cascade.
- Caveats: one puzzle, 10 agents, 3–6 seeds, one policy. The topology effect here is largely set by the policy parameters (z, τ, n_max), so it is a property of this rule as much as of the graphs.

## 2026-12-10 (later): physical time with a physics engine, 60 s limit

**Request (user):** render puzzles being solved with a physics engine (use one, don't build one); constrain total solve time to 1 minute; fit-check delays set by the physical movement of the pieces.

### Built
- **Engine: PyBullet 3.2.7** (`pybullet` on PyPI; headless `DIRECT` mode, CPU `TinyRenderer`, so no GPU or display needed).
- `swarm/physics.py` (`PhysicalTable`):
  - Round table; the vase at the centre (anchors fixed at their true pose; vase y-up → world z-up). Each agent has a station on a 0.58 m circle; its shards are dropped there and settle under gravity before t = 0. One hand per agent.
  - Each engine action is planned as a motion from the current physical positions:
    - fit = put down what is in the hand, fetch the shard, carry it to the other face, hold the faces together 0.8 s;
    - snap = carry to the solved pose and let go (the shard becomes static);
    - give = carry to the neighbour's station;
    - joint compare = the helper puts down what it holds and brings its hand over; both hold until the check is done.
  - Durations follow a minimum-jerk profile (Flash & Hogan 1985 [SOURCE](https://doi.org/10.1523/JNEUROSCI.05-07-01688.1985)): the shortest duration that keeps peak speed ≤ 0.6 m/s, acceleration ≤ 2.5 m/s² and rotation ≤ 6 rad/s. These limits are assumptions [INFERENCE], configurable in `PhysicsConfig`.
  - Carried shards are dragged by a force-limited constraint (60 N) and collide with the table. If a shard has not arrived when its time is up, the agent stays busy one more tick at a time, up to 2 s. These extensions are logged and replayed.
- Engine hooks: `World.timer` (durations come from the timer instead of fixed tick costs), `World.extend_busy`. A joint-compare result reaches the requester's inbox only when the physical check is over (`deliver_at`).
- Replay: logs record each action's busy period and extensions; `replay()` reuses them (`LoggedTimer`), so physical runs replay exactly. The viewer export now uses the same replay.
- `swarm/physrun.py`:
  - `run_physical`: 1 tick = 0.1 s; an agent gets an action's result only when the motion is over; the final score counts only shards physically on the vase at the time limit. Logs also get `eval` "landed" lines (physical placement time).
  - `Recorder`: two views (table with the communication graph, whose edges light up per message; vase close-up), text overlay, MP4 via ffmpeg.
- `scripts/physical_run.py`; `PoolAgent(batch=8)` option: test a shard's 8 best candidates before switching shards.

### Problems found while building
- First run: **pieces got stuck** (175 busy extensions, up to 69 mm off target). A carried shard pushed loose shards around, and in held × held checks the target face often pointed down, which put the test pose under the table. Fix: carried shards collide only with the table, and test poses are raised above the table top. After: 0 extensions; held shards are within 5 µm of target.
- **Fits took 5.9 s median**: the size ordering alternated between shards, so nearly every fit was put down → fetch → carry. Fix: `batch` ordering. After: 2.1 s median.

### Code review (high effort, 10 findings, all fixed, with regression tests)
- remove crashed the physics (the engine clears the pose at resolution);
- counting and scoring crashed in the window between an engine remove and the physical pickup;
- the viewer export replayed physical logs with fixed tick costs;
- the joint-compare reading reached the requester's inbox seconds before the physical check;
- after a put-down, plans used the shard's stale in-hand pose;
- a joint compare planned the requester before the helper had put its shard down;
- O(n²) batch ordering;
- engine-time vs physical placement counts;
- table spots never freed;
- unclear ffmpeg failures.

Tests: 142 pass (11 in `tests/test_physics.py`: min-jerk limits, scene setup, distance-dependent durations, results only after the motion, exact placement, give, determinism, exact replay, plus the review regressions).

### Results, 30 shards (27 free), 10 PoolAgents (z = 2, σ = 0.2, batch 8), 60 s physical time
Measured action durations (median): fit 2.1 s (p90 6.1 s, when switching shards), snap 1.0 s, second opinion 5–8 s.

Correct shards on the vase at 60 s, 6 seeds (wrong = 0 in every run):

| graph | correct (mean ± SD) | per seed |
|---|---|---|
| empty | 4.5 ± 2.3 | 5 6 3 3 8 2 |
| ring | 4.8 ± 1.3 | 5 7 3 5 4 5 |
| lattice4 | 4.5 ± 1.6 | 6 3 6 5 5 2 |
| complete | 5.2 ± 1.0 | 5 4 6 6 6 4 |

- A single seed (seed 0, rendered) showed empty 8 > ring 6 > complete 3. Over 6 seeds there is **no difference between graphs**; the single-seed ordering was noise.
- [INFERENCE] With 60 s, agents finish ~20 fits each, mostly on their own shards' first candidates. Few decisions reach the uncertain range where second opinions pay off, and each second opinion costs two agents 5–8 s. Time, not noise, binds here. Topology effects need either more time, fewer shards per agent, or rules that save time (see `docs/RULES_PLAN.md`).
- Video: `docs/physical_p30_a10_complete.mp4` (seed 0, complete graph).

## 2026-12-10 (later): 2x hand speed, 60 fps, beads, textured rendering
- **Hands 2× human** (user): `PhysicsConfig.speed_factor = 2.0`. Peak speed and rotation scale by 2 and acceleration by 4, so every motion takes half the human time. Test: durations are exactly half of `speed_factor = 1`.
- **Runs up to 10 minutes**: `physical_run.py --seconds` defaults to 600 (a cap; a run ends when every shard is on the vase).
- **60 fps rendering**: frames are taken inside the physics loop every 4 substeps (240 Hz / 60). Cost: a 12 s run took 300 s wall time with two 1600×720 views (~0.4 s per frame). A 10-minute run would take ~4 h to render, so render only the runs that matter, or reduce the size.
- **Messages as beads**: each message is a bead in the sender's colour running from sender to receiver along the network edge. A bead takes 0.6 s on screen; that is visual only, since messages arrive the next tick (0.1 s).
- **High-res vase** (user: "the original detailed model, not polygon stuff"):
  - The original GLB has 9,408 triangles plus 2048² colour and normal textures; the shards keep all of that geometry (15,200 triangles at 30 shards).
  - The faceted look came from rendering one quantised colour per triangle with flat shading.
  - Now: each skin triangle gets per-corner UVs and smooth normals interpolated from the original triangle that contains it, using the original 2K texture plus a clay strip for break faces. PyBullet's CPU renderer cannot use the normal map.
  - Render cost unchanged (0.19 s per 720² view); scene build 1.6 s instead of 0.4 s. Comparison image: `docs/render_flat_vs_textured.png`. Test: UVs inside the texture, break faces on the clay strip, colours sampled through the UVs match the puzzle's own triangle colours.
- **Files policy** (user): every deliverable lives in the project folder (`docs/` for videos, images and guides; `runs/` for raw logs and videos) and is kept current with the code.
- Demo `docs/physical_textured_60fps.mp4`: 15 s, 10 agents, complete graph, 901 frames at 60 fps, 375 s wall time (25× slower than real time).

## 2026-12-10 (later): local LLM with Ollama (user: open-source model, Qwen, home PC)
- Found: Ollama 0.40.14 running as a service (`/usr/local/bin`), plus a second install (Manjaro package 0.40.16, `/usr/bin`). GPU in use. No small Qwen pulled.
- Current small Qwen in Ollama: qwen3.5 (0.8b/2b/4b/9b fit 10 GB VRAM; tools + thinking) [SOURCE](https://ollama.com/library/qwen3.5). Ollama's default context under 24 GB VRAM is 4k tokens [SOURCE](https://docs.ollama.com/context-length); default parallel requests 1 [SOURCE](https://docs.ollama.com/faq).
- Built `scripts/ollama_check.py` (stdlib HTTP only): real observation → one tool call → engine. Tested with gemma4:12b (already installed): 8/8 valid actions; 1.2 s per decision alone, 3.3 s each with 4 concurrent agents (~1 decision/s total); prompt ~1,800 tokens; ~150 tokens/s.
- [INFERENCE] ~50,000 calls per agent group (10 agents × 10 rounds) → ~14 h at 1 decision/s, so the physics clock should pause while agents think, and trials should be small.
- Guide: `docs/OLLAMA_GUIDE.md`.

## 2026-12-10 (later): thinking accounted separately from game time
- **Decision (user):** thinking time and thinking-token spend are measured separately; the game clock is physical time only. The runners already wait for `act()`, so the simulation pauses while a model thinks.
- `swarm/llm.py`: `OllamaBackend.chat()` → (message, usage); `usage_from_ollama()` gives wall time, server/load time, prompt tokens (cached share), generated tokens and an estimated thinking share.
- Measured (Ollama 0.40.14, gemma4:12b, same prompt): 29 generated tokens without thinking, 394 with; the generated-token count includes thinking. No separate thinking count and no `/api/tokenize` (404), hence the character-share estimate, labelled `_est`.
- `World.record_cognition(agent, phase, **usage)` → `cognition` lines in the log; replay ignores them; `timeline()["cognition"]` sums per agent and phase. Test: identical game state with and without accounting, sums correct, replay exact.
- Check script with thinking on (gemma4:12b): 3/3 valid; 14 s median per decision; ~2,900 generated tokens per decision, ~95 % thinking (estimated). Without thinking: 1.2 s, ~30 tokens.
- Tests: 145 pass.

## 2026-12-10 (later): qwen3.5:4b check; literature review
- User installed `qwen3.5:4b`. `scripts/ollama_check.py`: 10/10 valid actions alone, 0.76 s per decision; 8/8 with 4 concurrent agents, 1.48 decisions/s overall; 3.4 GB fully on the GPU (server still at the default of one request at a time).
- `LIT_REVIEW.md` for the blog post: network structure in collective problem solving, wisdom of crowds, LLM multi-agent topology, 2025–2026 studies of LLM agent networks, learning across rounds with written memory, fragment reassembly. Every claim links to the page it was checked against; papers whose findings were not checked are listed as "related" only.

## 2026-12-10 (later): 10x video, rule-based target sweep, plots and statistics, protocol, Qwen checks

### Video (user: 10x speed, at most 1 min, 60 fps, frames rendered in parallel)
- `Recorder` rewritten: during a run it stores only snapshots (shard and hand poses, overlay counts) every speed/60 physical seconds (1/6 s at 10x), dropping the frames in between. After the run, worker processes (cores − 2), each with its own textured scene, render the snapshots in parallel; frames go to ffmpeg in order.
- Speed = max(10, cap / 60 s), so a video is never longer than 1 minute. Measured: a 600 s run became 60.0 s of video (3,601 frames at 60 fps), 286 s wall time for run plus render (the old inline renderer needed ~25× real time). Test: speed rule, frame count, 60 fps, frame size.
- Bug found: `physical_run.py` named outputs with `Path.with_suffix`, so a name with a dot (`complete_n0.3_600s`) lost everything after the dot. Fixed (names are appended).
- Videos: `docs/physical_10x_solved_95s.mp4` (solved in 95 s, 9.5 s of video), `docs/physical_600s_as_60s.mp4` (10 minutes as 1 minute).

### Rule-based target sweep (`scripts/physical_sweep.py`, `runs/physical_sweep/`)
120 runs: 30-shard puzzle (27 free), 10 PoolAgents (z = 2, τ = 0.6, n_max = 5, batch 8), hands 2× human, 10-minute cap; 6 graphs × σ ∈ {0.2, 0.3} × 10 seeds. Figures and full statistics: `docs/figures/physical_sweep/` (`stats.md`).
- σ = 0.2: every communicating graph places all or nearly all 27 shards (ring, lattice and complete solve 10/10 runs; small world 9/10; star 6/10). No communication: 24.9 ± 1.0 correct, 0/10 solved (Kruskal-Wallis p = 5e-8; each communicating graph except star vs none: Cliff's δ ≈ −1, Holm p < 0.002). Median time to solve 122 s (complete) to 174 s (star); star vs complete p_adj = 0.049. Message tokens do not differ by graph (p = 0.88).
- σ = 0.3: almost nothing is placed in 10 minutes. Complete 4.1 ± 2.8 correct, all others ≤ 0.6, none solved. Complete beats no communication, ring and small world (Holm p ≤ 0.023) and spends the most tokens (1,429 ± 240 vs ~900).
- [INFERENCE] At σ = 0.3 the rule needs ~5 readings per snap, and in physical time each second opinion costs two agents 5–8 s. Evidence is too slow to gather within the cap. In the tick-based sweep (fixed costs) the same rule placed 82–90 of 98. Physical time changes which graphs can work at all; reported as measured, agents not tuned.
- Communication rate vs success rate (per run): Spearman ρ = 0.48 [0.18, 0.69] at σ = 0.2 and 0.70 [0.50, 0.84] at σ = 0.3. [INFERENCE] Confounded by graph: complete both talks and places the most.

### Protocol draft
- `docs/PROTOCOL.md`: the 10-try LLM protocol, with every default marked for review.

### Qwen (`qwen3.5:4b`) checks
- `docs/figures/qwen_bench.md`: thinking off 11/12 valid [0.65, 0.99], 0.8 s per decision; thinking on 11/12, 6 s, ~790 thinking tokens per decision; context 8K = 16K; 4 concurrent agents give no throughput gain (service runs one request at a time: `OLLAMA_NUM_PARALLEL` unset).
- `docs/figures/prompt_sensitivity.md`: four same-content rewordings of the system prompt on the same 20 observations. All rewordings chose `fit` every time (valid 19–20/20, Cochran's Q p = 0.39), but two rewordings chose the identical action only 13 % of the time [0.07, 0.21]. Chosen pairs score 0.00–0.02 true fit on average (random pair: 0.013; rule-based first choice: 0.066); Friedman p = 0.017 across rewordings, all near random. [INFERENCE] The model's first moves are no better than random; prompt wording changes *which* random pair it picks.
- Tests: 146 pass.

## 2026-12-10 (later): refined rules, rule changes in the engine, graph models, LLM harness

### Decisions (user)
- **Seam check:** placed × placed comparison with very little noise (`check`; `check_noise` 0.02, with its own noise key, so a check by the same agent is new information). A failed check removes the shard.
- **Removal:** any agent may remove any placed shard (anchors excepted); it goes into the remover's hands, and the previous owner gets a `removed_by` note.
- **Visibility:** agents see which shards their neighbours hold (`neighbour_holdings`).
- **Bench groups:** pieces can be joined on an agent's own bench (`join` / `split`; same geometry and collision rules as snap) and snapped or given as one group. Joining uses the same evidence threshold as placing.
- **Requests:** a piece request is a plain message; ping-pong is allowed.
- **Rule 5:** offer your weakest piece; give it to the neighbour bidding the highest fit likelihood.
- **Rule 6:** wait for a new placement, ask for help when stuck, back to 1.
- **Numbers and priorities:** my choice, soft priorities.
- **Graph models (user):** Barabási-Albert, Watts-Strogatz, Erdős-Rényi, scale-free, small world, random.

### Engine
- New actions: `check`, `join`, `split`. `remove` by anyone. `request_compare` may name the requester's own second piece (kind "own").
- `snap` and `give` move whole bench groups. `open_requests(agent)`. The state digest includes groups (replay exact).
- Fuzz test now also joins, splits and checks, and verifies group invariants.
- Bug found by fuzzing: once anyone may remove anything, a shard can be placed and removed in the same tick, and the logger read a pose that was already gone. The engine now keeps each shard's placement pose for logging, and group snaps log one evaluation per member.

### Physics
- `check` = hand to the seam, 0.5 s look. `join` = bring one piece's face against the other's, 0.4 s glue; the joined piece then rides rigidly on its group root. `split` = 0.3 s.
- Carrying any member carries the group root; a group snap lands every member exactly at its engine pose; giving a group moves it to the receiver's station.
- Tests: joined pose equals the engine's relative pose (1e-4); a group lands exactly; give and split work.

### Refined rule agent (`swarm/rules.py`, `RuleAgent`)
- Rules help / vase + verify / bench / trade / offer / stuck, each switchable.
- Numbers (my choice):
  - evidence rule unchanged (z = 2, τ = 0.6);
  - seam check fails below 0.5;
  - help capped at 30 % of the last 60 s while I have a promising candidate;
  - trade size penalty 0.3, trades only at likelihood ≥ 0.55, one open trade request at a time;
  - a piece is weak after 6 readings all below 0.4;
  - bids at likelihood ≥ 0.55, 2 s bidding window;
  - "stuck" after 3 s of waiting.
- Tests: all rules run, communicate and replay; each rule switches off; verification removes a wrong placement (check → remove); an offer goes to the best bidder.
- Physical sanity sweep 1 (4 graphs × σ 0.2/0.3 × 5 seeds, `runs/rules_sweep`):
  - Correct shards equal to the pool agent at σ 0.2 (27/27 on every connected graph), but slower to solve (median 164–178 s vs 104–139 s); no better at σ 0.3.
  - Mechanism: about 78 seam checks per run at σ 0.2 (time spent on verification), and about 2,500 compare requests per run at σ 0.3 (the trade rule walking a long list of unlikely candidates; most requests expired).
  - Fix: trade only on well-matching sizes, one open request at a time. Re-run: `runs/rules_sweep_v2`, figures in `docs/figures/rules_sweep_v2/`.

### Graph models (`swarm/graphs.py`)
- empty, ring, lattice4, smallworld, watts_strogatz (k 4, p 0.1), barabasi_albert (m 2), scale_free (Bollobás et al., undirected, no self-loops), erdos_renyi (p = 4/(n−1)), random (4-regular), star, complete.
- All connected except empty (random models are resampled until connected); mean degree ≈ 4 for the random models. Tests: connectivity, determinism, mean degree.
- Plots take up to 8 graphs (the validated palette size) and refuse more.

### LLM harness (`swarm/llm_agent.py`, `scripts/llm_run.py`)
- `LLMAgent`: one observation per idle turn (hand, neighbours' shards, open faces, open compare requests, recent results, new messages, note, strategy log), a neutral mechanics-only system prompt, 13 tools.
- At most one action, one message and one note per turn; every call is logged as `cognition`. Tests with a scripted backend.
- Live smoke (qwen3.5:4b, 4 agents, ring, 30 s physical):
  - First run: 111 of 183 calls were failed `accept_compare` on requests that had already closed. The observation showed only new inbox items, never the current open requests.
  - Fixed by showing open requests (state, not advice). Second run: 2 failed accepts, 88 calls, 60 fits, 4 snaps, 1 check, 6 messages; result 0 correct, 2 wrong in 30 s.
  - 275k prompt tokens for 88 calls (~3.1k per call); Ollama prompt-cache hits 0.
- Re-run with the trade fix (`runs/rules_sweep_v2`, 40 runs; figures `docs/figures/rules_sweep_v2/`), compared with the pool agent on the same seeds:
  - σ 0.2: correct equal (26.8–27/27 on connected graphs) but slower: median 159–208 s vs 104–139 s;
  - σ 0.3: complete 5.0 vs 2.6 correct; other graphs equal within noise; 0 wrong placements everywhere;
  - per run at σ 0.3: 640 compare requests (down from ~2,500), 96 accepted, 4 checks, 1.2 gives.
  - [INFERENCE] The extra rules cost time at low noise; which rule costs what needs the planned on/off comparisons.
- Tests: 196 pass.

## 2026-12-13 · Complementary edges and experiment boundaries

The historical logical fit used four unsigned size summaries. The scored protocol now aligns the selected outlines with opposed outward normals and adds the bounded, per-agent reading error afterwards. An inexpensive three-valued handedness cue helps agents describe the shape without publishing a high-precision numerical fingerprint of every face. Helpers can nominate an open vase face. Digital messages are one-hop; a recipient can choose to forward one and mark its parent ID. Model-visible state, action lifecycle, private verification, censoring and offline playback are specified in the architecture review.

The historical 32-second practice window admitted actions from simulated time zero. Both scored Mistral finals were incomplete. Updated the gallery captions and exported all 400 original planning/reflection entries into 20 private-per-agent notebook views. In future runs the controller carries the individual notebook only for the strategy group. Direct messages have a 65-token transport limit; private natural-mode notes have no fixed game length cap.

The revised unscored scripted control on fracture 10 separated all 27 tested siblings from the 209 other inspected pairs at its 0.8 decision threshold. All 236 readings changed with noise. No threshold crossing occurred. This fracture and policy establish feasibility and motivate an ambiguity study before interpreting variation between networks. [Control audit](results/v2/complement-check/audit.json)

## 2026-12-13 · Inventory discovery and feasibility controls

Neighbour holdings now enter an agent's observations and action operands through delivered communication. Privately observed IDs carry provenance. The workbench previews actual graphs and launches isolated single attempts. Final 3D playback can reuse settled poses across frames. The model process has no mount for the checkout or the sibling map.

Twenty paired runs on the ten-agent ring finished in 23 min 22 s. Every opening report was empty. Neither final group moved a piece. The solo positive control solved the final fixture in 306 actions using public measurements. The solo Mistral made 350 separate completions with one repeated pair and zero snaps. Its after-run reflection claimed it had tried placement. Use the event log to establish behaviour and keep model self-reports separately. [Matched evidence](results/v2/communicated-ring/README.md) · [Solo diagnostic](results/v2/solo-mistral/README.md)

Two Mistrals on the same fixture sent 11 distinct comparison requests and 273 reminders. An incoming request was actionable in 284 prompts. The group made one physical comparison and no placements. Two-agent testing stopped here. Unscored one-step interventions on the original solo agent showed that higher temperature, explicit feedback and a synthetic high fit could all leave the choice unchanged. [Two-agent audit](results/v2/two-mistral/README.md) · [Solo counterfactuals](results/v2/solo-mistral/README.md)

The five-game solo protocol delivers a human-readable manual in every decision and in planning and reflection. Each game's reset uses a new Voronoi fracture; only the agent's own cumulative skill file enters the next planning phase. A short turn instruction follows the observation and asks for a command. Every operand remains model-selected. We freeze the protocol across the five games and audit the raw choices, replayed geometry, actual evidence carryover, and notebook claims.

Five fresh solo games with the player README finished in 26 min 35 s including the final render. All five ended with 0/27 pieces placed. Across 1,050 real model decisions, 1,022 of 1,028 inspections repeated a known pair, all 22 exact snap attempts failed, and 17 retries followed a known exact failure. The scored agent repeatedly inspected and snapped the same zero-reading pair. All five state replays verified. The in-game decision ledger contained face pairs, but the reflection received outcome records without operands, limiting its ability to diagnose repeated search. [Per-game results, notebook, audit and scored video](results/v2/solo-five-readme/README.md)

## Private action history and advance prices

The player now receives a chronological journal at each decision and reflection. Each row preserves the submitted operands, notes, feedback, rejection reasons and simulated duration. A catalog and consecutive repetition counts keep repeated commands compact. Timing exceptions preserve idle gaps. The agent skill folder retains the delivered manual and a separate per-game journal. Only the cumulative strategy notebook enters planning for a different fracture.

In the solo protocol a legal proposal receives an exact computed price before the player approves or cancels it. Fit readings and verifier queries happen only on execution. A placement quote always gives both possible charges. The hypothetical success pose is computed from shard-local contour frames and the visible target pose. This prevents quotes from exposing a loose shard’s hidden assembled pose. Historical replays retain the original planner. The timing manual gives the actual minimum-jerk formula in centimetres, the rotation and acceleration terms, and the fixed operations.

The five matched quoted-price games took 26 min 27 s including the render. Mistral approved all 778 quotes. Every charge matched. Of 777 inspections, 769 repeated an already measured pair in that game. The single snap failed and returned correctly. All five ended at 0/27. The audit reconstructed 60,216 prior-turn entries across proposal prompts, verified complete reflection journals and found no server-side truncations. Each valid proposal required another model call before movement, a change in decision opportunities under the matched real-time window. [Run report and evidence](results/v2/solo-five-quoted/README.md)


## Five fresh solo trials with pre-execution predictions and a closed JSON action contract

The solo series kept the updated manual and action interface fixed across five new fractures. The agent explored a wider set of target faces and kept reaching for the same source face within every game. Of 241 inspections, none measured a sibling. Both snaps repeated the same pair across two attempts in game one. Both returned the piece. All five games ended with 0/27 attached. All 243 predictions and the five planning and reflection pairs are retained in the [series report](results/v2/solo-five-inspect/README.md).

New full-interface games use one closed JSON object per command. The engine validates the same observation-specific schema as the decoder before any side effects. Public receipts identify the action, its measured similarity or exact verdict, and its committed change in attached-piece count. Connected agents can open and answer requests by ID without writing messages. A matched read-back on two recorded events succeeded with both receipt formats. The effect on autonomous exploration and snap choice remains open. [Contract and examples](docs/ACTION_CONTRACT.md)

## Solo face selection, exact tests and comparison time

The solo manual now states which locations allow an inspection, a loose-to-loose join and a loose-to-vase snap. A completed exact negative rules out the unordered face pair for the entire fracture. Historical sessions retain the manual version with which they began.

On five frozen Mistral openings, independently relabelling the faces and shuffling the menus exposed sensitivity to visible ordering. At turn 12 Mistral consistently kept the previously used source. In ten separate next-decision probes, supplying a 0.95 reading produced ten further inspection proposals. The effect of verb order and the effect of history on continuing an inspection remain unresolved. [Probe design, replies, search coverage and timing](results/v2/solo-face-identity/README.md)

## Ten-shard solo series with one model reply per action

Five fresh fractures use three anchors and seven loose shards. Each game admits decisions for eight real minutes. The agent’s operand selects a price from the public physical planner. Constrained decoding emits that price before the model approves and predicts in the same reply. The two conditional placement prices leak no sibling label. Pair coverage, reproducibility and recorded versus paid prices are checked. An earlier attempt placed the entire price table in the prompt and exceeded context. Its records are separate from the five-game series. [Protocol and launch measurements](results/v2/solo-ten-combined/README.md)

## 2026-12-14 · Verifiable strategy memory and optional comparison worksheet

A prediction about a future placement was previously able to survive reflection as a claim about the past. A private notebook now records proposed search settings separately from the agent's completed actions, chosen event citations and team result. The observer checks the actor, operands, admission, completion and exact outcome before rendering a historical statement. Closed journals retain rejections and cancellations. Invalid citations stay in the observer packet. Solo-series carryover verifies the saved Markdown against the agent's raw records before sending it into planning.

The first live interface change produced an honest diary but still allowed repeated failed bench joins. The next change grouped physical choices by evidence while seam checks used a different JSON key. On the same fracture, Mistral selected the seam check 48 times. The current interface uses one first key for both routes. A player can choose any legal action directly or consult a worksheet configured by its own plan. The worksheet sorts perceived dimensions and separates fresh comparisons, stable readings and permanent exact failures. It sees the player's public observation only. The model names the action and both edges on every physical attempt. The worksheet is experimental assistance and is recorded in the manifest.

The first two-player pilot reached a solved state but its post-game reflection failed validation after Ollama shortened one prompt. The raw gameplay ledger permits replay of the solve. New verified reflections request the full model context. A response with unusable strategy settings leaves the prior settings in place and marks this explicitly. Game outcomes are checkpointed before reflection.

The result directory records raw exchanges, audited outcomes, final replays, limitations and open experimental questions. [Receipt-backed Mistral runs](results/v2/receipt-search/README.md)

Five held-out ten-shard fractures all solved with the same solo interface. The diary and exact terminal time reproduced from each log. Of 56 solo snap attempts, 21 failed and six repeated an already recorded failure. On four archived retry observations, placing the actor's own negative event ID directly on the target yielded four inspections. Only one of four control reruns reproduced the original retry. Keep this intervention available as revision 5 until it has a closed-loop replication.

An empty-handed agent sent one collaboration proposal followed by 106 reminders on the final fracture. The immediate-decision pair reached 6/7 within the compute budget. The team interface now permits a sender with an empty bench to nominate its next decision after an inbox item or a vase placement. An immediate decision remains available. This changes the sender's decision schedule only when selected and never changes a movement or message duration. The observer records elections and wakeups. A lifecycle test covers continued work by a peer, a delivered message and the sender's next decision.

Making an already delivered request an explicit local object changed the observed team behavior. The empty-handed actor could choose follow_request on its own pending ID from either route. It kept the right to send a reminder or any other legal command. On the matched fifth fracture this yielded one proposal, no reminders, three local registrations and a correct seven-piece solve in 56.49 real compute seconds. A fresh pair repeated the behavior on previously unused seed 116003 and solved in 54.51 real seconds. Default team workbench runs and natural-summary paired runs use this interface. The rendered final comparison uses the matched fifth fracture for both one and two players. [Audited study and open questions](results/v2/receipt-search/README.md)

## Optional communication in the 45-piece ring series

The 23-piece game exposed an interface asymmetry. A player could follow its own pending invitation on the worksheet, while using an incoming invitation required switching to the direct route. Team harness revision 8 exposes the same messaging, response and handoff commands on both routes. Replaying the 11 archived prompts with pending invitations verified that each recipient could accept or decline on either route. A crossed-request regression test also exercises counterproposals and continuing an inspection.

The local subscription is called `wait_for_update`. The subsequent prompt gives the wake reason. Numeric collaboration durations use simulated seconds in (0, 600], and `until_ended` represents an open-ended agreement. Either partner can end an agreement. There is no reward for a message, a reply or an agreement. The five-game team protocol verifies each private notebook against the author's receipts before passing it to the next fracture. Only the fifth vase determines the series score.

## Review of team harness revision 8

Reviewed all 911 choices in the archived five-game ring series. An occupancy audit and counterfactual planner replay establish that every visible comparison request reached the recipient while the sender was busy at admission. The two recipients made no actual acceptance attempts. Across 874 inspection proposals, the worksheet showed zero bench rows. Future work should test an explicit, queueable agreement to inspect, scope-neutral search and a private strategy field, before comparing topology or density. [Review, external guidance and acceptance tests](docs/HARNESS_REVIEW_V2.md) · [Reproducible opportunity counts](results/v2/ten-agent-ring-45-five/opportunity-audit.json)
