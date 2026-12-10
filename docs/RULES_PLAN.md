# Rule-based agents: plan

Purpose: a family of rule-based agents for the topology study. Each rule can be switched on or off on its own, so that (1) we know which mechanism produces a topology effect, and (2) the LLM agents have a baseline for every behaviour they might discover.

Status (2026-12-10): the agreed rule set is built as `RuleAgent` in `swarm/rules.py` (help, vase + verify, bench, trade, offer, stuck; each switchable). This file is the original proposal and rationale; `WORKLOG.md` records the decisions and first results. Measured numbers come from `WORKLOG.md` (2026-12-10). Everything marked [INFERENCE] is a prediction, not a result.

## What limits convergence (measured)

| limit | evidence | what fixes it |
|---|---|---|
| Search: most fits are false pairs | Blind order: ~14,500 fits in 3000 ticks, 31–36 of 98 correct. Size-ordered: 95 correct in ~1150 ticks | ordering rules (A1) |
| Noise: one reading is not enough | σ = 0.3, z = 2: silent agents place 0; degree ≥ 4 places 82–90 | pooling (C1, A2) |
| Many comparisons: rare high false readings | z = 1: 6–76 wrong per run | stricter bound (A2) |
| Ambiguous pairs plus cascades | one false pair with true score 0.64 > τ led to 39 wrong | error correction (A4, C4) |
| Physical time | fit 2.1 s median (6.1 s when switching shards), snap 1.1 s, second opinion 6.6 s; 60 s budget | fewer pick-ups (A1 batching), short carries (A8), cheap help (A6) |

## Action rules

| id | rule | how it helps convergence | cost / risk |
|---|---|---|---|
| A1 | **Candidate order** (built: perceived size; batch per shard). Add: glaze colour similarity (`mean_glaze_rgb`); faces next to recent placements first (the growth front) | fewer fits per correct placement; batching avoids put-down and fetch (~2 s each) | perceived sizes are noisy (15 %), so a strict filter loses true pairs; order, don't filter |
| A2 | **Snap on a pooled bound** (built): mean − z·σ/√n ≥ τ. Add: z grows with the number of candidates already tested (multiple-comparisons control) | fewer false snaps, the main source of cascades | slower: true pairs need more readings |
| A3 | **One partner per face** (built): defer if a known rival claim on the same face has a higher pooled mean | prevents two agents racing for one face | a high false claim blocks the true one (herding) |
| A4 | **Self-correction**: remove my placed shard when the evidence turns against it (a later pooled claim on the same face beats mine by a margin, or ≥ k snaps collide next to it) | stops cascades: one wrong shard produced 38 more | remove costs ~2–3 s physically; a loop of remove and re-snap is possible, so cap removals per shard |
| A5 | **Routing with `give`**: after a full scan without a candidate ≥ ask, give the shard to the neighbour with the fewest held shards (load balance), or to the one whose claims are near its likely place | keeps all hands busy; moves shards to where evidence is | travel time across the table; shards can wander, so cap hops per shard |
| A6 | **Help policy** (built: always help first). Variants: help only if my best open candidate < ask; refuse in the last T s | second opinions are what makes pooling work at high noise | a helper loses ~6.6 s; dense graphs get more interruptions |
| A7 | **Deadline awareness**: in the last ~10 s, skip second opinions that cannot finish (6.6 s), snap only above the solo bound | turns pending evidence into placements before time runs out | more wrong snaps late |
| A8 | **Territory**: test target faces on the side of the vase facing my station first | shorter carries, less overlap between agents | uneven work if one side fills first |

## Communication rules

| id | rule | how it helps convergence | cost / risk |
|---|---|---|---|
| C1 | **Evidence pooling** (built): send own readings ≥ 0.5 and every second-opinion reading; relay to `hops` | variance reduction: SE σ/√n with n readers; needs degree ≥ readers − 1 | tokens; the readers available are capped by degree (ring: n ≤ 3) |
| C2 | **Claims**: "about to snap x.f onto y.g (mean m, n readers)", relayed `hops` edges | avoids duplicate work and races; this is the channel that can **copy** a belief across the graph | herding on a wrong claim; the Lazer & Friedman mechanism |
| C3 | **Negative evidence**: "x.f vs y.g read low" | others skip second opinions on dead pairs | low value: only the holder tests its own shard |
| C4 | **Warnings**: "shard s looks misplaced (reading r, collisions k)", sent to its placer by relay | triggers A4 in the agent that is allowed to remove | false alarms cause churn |
| C5 | **Wanted ads**: "need a face ~A cm², glaze colour c" for an open face with no candidate | lets the holder of the missing shard find it (pairs with A5) | broadcast cost grows with degree |
| C6 | **Budget discipline**: batch items per message up to the cap; at most 1 message per tick; drop items older than 50 ticks (built) | keeps token cost linear in useful evidence | stale or dropped evidence |

## How the rules interact with topology [INFERENCE]

- **Pooling (C1) favours degree.** Each decision needs about (z·σ / (m − τ))² readers. At σ = 0.3 that is ~5, so graphs with degree ≥ 4 win; this matches the sweep. Density beyond n_max adds nothing.
- **Claims (C2) favour short paths but invite conformity.** With hops > 1, a high false claim spreads; in dense graphs everyone defers to it (A3). Sparse graphs keep independent claims alive longer. This is the condition under which a sparse-beats-dense flip can appear, so it is the next sweep.
- **Error correction (A4 + C4) favours paths to the placer.** A warning must reach the one agent that may remove the shard. A star routes everything through the hub; a ring needs up to n/2 hops.
- **Physical time adds an interruption cost to density.** Every accepted second opinion takes the helper away for ~6.6 s. Under a 60 s budget, a complete graph with always-help (A6) may lose to a sparse one; that is a second candidate flip.

## Experiment plan

1. **Ablations at fixed topology** (complete, 10 agents, 30 and 100 shards, 60 s physical): baseline A1+A2+A3+C1, then add one rule at a time. Metric: correct on the vase at 60 s, wrong, fits per correct placement, tokens, helper time. Purpose: confirm each rule helps alone before testing topology.
2. **Topology × rule set**: empty, ring, small world, 4-lattice, star, complete × {C1 only, C1+C2 (hops 1 and 3), C1+C4+A4}. ≥ 10 seeds, since σ across seeds was up to ±27 correct.
3. **Ambiguity axis**: σ ∈ {0.1, 0.2, 0.3}, texture on/off, size noise 0.15/0.3. Prediction: a flip, if any, appears at high ambiguity with C2 on.
4. **Stop rule**: the rule set that a given topology prefers becomes the reference the LLM agents are compared against (same tools, same 60 s).

Defaults to decide (currently placeholders): τ = 0.6, z = 2, n_max = 5, report ≥ 0.5, hops = 1, removal cap 1 per shard, give cap 3 hops per shard.
