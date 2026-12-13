====# Swarm puzzle — session summary (9 Dec 2026)

Pick-up doc. Full design in `BUILD_PLAN.md` (same folder).

> **Update 2026-12-10:** asset pipeline, world engine, scoring and logs are built and tested. See `WORKLOG.md` (what was done, measured, fixed) and `TASKS.md` (open work). Repo: https://github.com/KVerder/swarm-puzzle

## Where we landed
**Project:** LLM agent swarms on static communication networks reassemble a broken 3D vase. Measure how network structure affects speed, cost and quality of collective problem-solving.

**Research question (b):** does sparse vs dense topology trade early speed for final quality, and does the winner flip as the puzzle gets more ambiguous? Sniff test: Lazer & Friedman 2007 (sparse preserves diversity, wins on rugged problems long-run) and Mason & Watts 2012 (humans; partly contradicts).

## Decisions made
- **Asset:** Poly Haven "Blue transferware vase", CC0, PBR textures, ~26×26×44 cm. (Backup: Sketchfab "Royal Delft Blue Floral Vase" by iMAGing, CC BY 4.0, but only 512 px texture.)
- Break vase into shards; agents reassemble.
- **3 anchor shards** (spread: base, belly, rim) given free and pre-placed; fix orientation and make runs comparable.
- Agents **don't know the final shape**.
- **Difficulty knobs:** shard count, shard-shape heterogeneity; texture on/off is a strong ambiguity knob (vase is near rotationally symmetric; the pattern breaks symmetry).
- **Ownership:** shards divided equally among agents. Agents act (move / place / remove) only on own shards. Neighbours on the graph can **give** shards to each other and **jointly compare** shards (added 2026-12-09); fit_score is one comparison at a time, costs ticks, scope = held, placed, or neighbour-held shards.
- **Perception:** everyone sees the shared physical scene; **communication only along graph edges**.
- **Comms:** free text, **shared token budget**, static network. Add a per-message cap so one agent can't drain the budget.
- Fixed token budget; **efficiency is a success metric** (accuracy vs tokens frontier).
- **Scoring:** primary = correct-adjacency % (exact, from known true poses); visual = pixel similarity over fixed views (silhouette IoU + SSIM) after anchor alignment.
- **LLM agents are the focus**; rule-based agents as cheap baseline / sanity sweep first.
- **One model to start** (topology is the variable), mixed models later.
- **Own harness** (~300–500 lines), not AutoGen/CrewAI/LangGraph: synchronous rounds, exact token accounting, network-restricted messages, replay logs.

## Still open (decide on PC)
1. **Perception interface — DECIDED: tools** (constraints in BUILD_PLAN §open questions). Engine does geometry (`fit_score`, `snap` solves exact pose), LLM does strategy + coordination.
2. Shard counts per difficulty (e.g. 30 / 100 / 1000).
3. Synchronous rounds (recommended) vs async.
4. Budget size, per-message cap.
5. Which 3 anchor shards; do they count in the score.
6. Model shortlist (Qwen3-4B / Qwen3-1.7B / Phi-4-mini) → quick tool-calling reliability test.
7. Optional noise knob later: chipped edges, missing shards, noisy fit_score.

## Compute
- Local PC: 8 GB GPU, 32 GB RAM. Not "one model per agent": one served model, agents are concurrent requests.
- Qwen3-4B 4-bit: ~12–15 agents decoded concurrently; ~1–2 min/round at n=100 (~1 h/run); n=1000 ≈ 10+ h/run (rough estimates, benchmark in P3).
- Windows: use **WSL2 + vLLM** or **llama.cpp server `--parallel N`**. Use prefix caching (shared system prompt first).
- n=1000 full grid → Azure GPU later. Full grid at n ≤ 100, slice at 1000.
- Tell Claude the exact GPU model; speed estimates shift ~2×.

## Build phases (from BUILD_PLAN)
P0 asset pipeline (repair/solidify mesh, Voronoi fracture, anchors, ground truth) → P1 world engine + fit_score + scoring (oracle = 100%, random ≈ 0) → P2 comms + rule-based agents + sweep → P3 LLM harness, n=10 → P4 vLLM, scale to 100/1000 → P5 pre-registered grid → P6 extensions.
**Biggest early risk:** fracturing the mesh (non-watertight / thin shell). First step on PC: download vase, check watertightness and wall thickness.

## Other threads from this session
- **S&P 500 swarm forecasting idea: parked.** Holes: LLMs memorise pre-cutoff prices; open data tools leak future; realistic return R² (~0.5%/month) needs ~1000+ independent forecasts to detect; same-model agents' errors correlate (r ≈ 0.77). Volatility forecasting is the viable variant. Report: `Box/Vibecode/reports/LLM swarm SP500 forecasting design.md`.
- **Concepts covered:** in-sample vs out-of-sample, OOS R² vs historical mean (Welch & Goyal); NK landscapes (N bits, K interdependence = ruggedness); Lazer & Friedman is a simulation of rule-following agents, not humans.
- **Reading list (⭐ first):** Lazer & Friedman 2007 ⭐, Becker/Brackbill/Centola 2017 ⭐, Hong & Page 2004 ⭐, Lorenz 2011, Battiston 2020 (hypergraphs); Du 2023 debate, Li 2024 sparse topology ⭐, MacNet/Qian 2024 ⭐, GPTSwarm, AgentPrune, G-Designer, MetaGPT; Kim 2025 correlated errors ⭐, Schoenegger 2024 silicon crowd ⭐, Timmermann 2006; Welch & Goyal 2008 ⭐, Campbell & Thompson 2008, Gu/Kelly/Xiu 2020, Hsieh 1991 ⭐, Andersen & Bollerslev 1998; Clark & West 2007, White 2000, Hansen 2005; Sarkar & Vafa 2024 ⭐, Glasserman & Lin 2023, Lopez-Lira & Tang 2023, ForecastBench ⭐, Halawi 2024.
- Other verifiable collective tasks considered: fog-of-war maze, distributed graph colouring/Sudoku, hidden-profile mystery, Lemmings-style roles.

## Working agreement
Design jointly before building; Claude guides and codes on explicit go-ahead. Learning mode: Claude leaves key logic (e.g. agent decision rules) as TODO(human) for you.
Old throwaway cube sketch: `Box/Vibecode/swarm-jigsaw/sim.py`, `viewer.html` (can delete).
