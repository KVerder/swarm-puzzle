# Registration draft for a matched network study

**Status — draft for review.** No confirmation block has been drawn. [Qualification evidence](../../results/v3.1/gemma12b-qualification/README.md) · [Protocol](run.md) · [Power and analysis](power.md) · [Recovery](recovery.md)

## Question and interpretation

Does changing the allowed links for messages, record forwarding and transfers change the probability that a team finishes the vase? Test topology, density and their interaction in either direction. The intervention changes recipient choice, incoming traffic, routing and access to evidence together. It can also change the length and content of a player's view. Estimate the total effect of the assigned graph with this controller. Communication, latency, attention, feasible transfers and placement choices are downstream variables. Do not adjust for them or for observed success in an earlier game.

The study population consists of new eligible fractures of the fixed 300 mm vase with independently randomized deals, seats, measurements and graph assignments. Generalization to other tasks, models or human players requires new evidence. Information exchange can happen through survey cards. A transfer effect or open-ended strategic dialogue would need separate evidence. The game provides arithmetic assistance and exact fit feedback on the chosen pair. It measures a fixed agent system.

## Intervention and experimental unit

* Draw one new fracture block. Fix the geometry, three anchors, 42 loose pieces, 14 players, three pieces per player, cards, initial custody, measurement noise, seating and addressed randomness across four games. Use the registered generator and its logged rejection rule. Include every accepted block.
* Use a modular regular graph with groups of seven and two cross-links, and a connected uniformly drawn random regular graph. Cross each family with degrees 4 and 6. This gives 28 or 42 links out of a possible 91. Use a common partition across the two modular assignments. Draw new assignments in each block. Keep chance overlaps in the graph distributions.
* Randomize game order within a block. Isolate contexts, clear private memory between games and begin every decision from the current authenticated view. In a round every available player can choose work and one packet, including silence. Accept replies at a barrier before resolving competing claims. Apply the full channel and normal delivery. Keep all admitted actions voluntary.
* Use the [frozen deployment](../../results/v3.1/gemma12b-qualification/deployment.json) at `fe6576ad00a5c6b9d93c8f49ebefc90bfcf9ab65`. Gemma 4 12B Q4_K_M uses the pinned server, weights, tokenizer, guide, schema, measurement display and generation settings, one inference slot, 32,768 tokens of context. No strategy learning across games or alternate model. No changes to wording or execution settings after registration.
* Each game is a success if and only if all 42 initially loose pieces are attached by the end of simultaneous round 24. A completed unsuccessful game, including quiescence, scores zero. A missing or unverifiable game stays unknown. Runtime, token usage and the exploratory physical clock have no bearing on the score.

## Primary analysis and stopping

Use **9,984 new blocks** (39,936 games), the robust profile with fixed stake 0.03. Each block is one independent observation. Exclude all development, admission and external pilot games. Do not extend, replace or trim the sample based on outcomes or observed precision. Stop for operational faults as specified below. Do not review contrasts during collection.

Let M and R denote modular and random regular. The suffix is degree. Compute these contrasts in each block and average equally over blocks.

| Contrast | Formula | Target magnitude |
|---|---|---:|
| Topology | ((R4 − M4) + (R6 − M6)) / 2 | 5 percentage points |
| Density | ((M6 − M4) + (R6 − R4)) / 2 | 5 percentage points |
| Interaction | (R6 − R4) − (M6 − M4) | 10 percentage points |

Report all four cell rates, simple differences, all three contrasts and simultaneous 95% intervals from the [locked implementation](../../swarm/v3/analysis.py) and [interval calculation](../../feasibility/precision.py). Use the fixed two-sided tests of zero described in the [power note](power.md). Reject a null only when the corresponding interval excludes zero. The design targets are magnitudes for power planning. An interval containing zero does not establish equivalence. Do not switch profiles, endpoints or clocks after inspecting confirmation outcomes.

Summarize fraction attached, elapsed rounds, restricted time unsolved, token usage, invalid choices, contention, inspections, packets, parallel work, distinct forwarders, deliveries, usable records and gifts descriptively. Report the number of verified games behind each summary. Use the registered within-block differences and paired standard errors where available. No secondary significance claims.

## Integrity, recovery and release

* Verify the private admission chain and its independent commitments. Confirm storage capacity including worker records and backup copies. Save a dated external protocol, record the release and worker hashes, and publish the independent digest of the new assignment register before dispatch. Never expose the answer key, deployment credentials or unreleased assignments to a player.
* Use one writer per journal, the [independent worker](../../scripts/v31_durable.py), durable local storage and separate immutable backups. Preserve all claims, worker envelopes, logs, errors and seals. Work in disjoint whole-block ranges. Validate every prompted view, response, game outcome and geometry offline against the independent register.
* Pause on integrity, hardware or transport faults. Establish continuity of the deployment before resuming. Resume only from durable evidence. Never generate twice for a possible dispatch. Never replace a failed block. Document all incidents and protocol deviations. If any primary outcome remains unknown, report sharp bounds over the unknown binary outcomes and withhold complete-data estimates and intervals.
* Archive all scheduled identities, analytical code, version hashes, decisions and verification reports. Release the study assignments and de-identified evidence after the study closes. Report all results irrespective of signs. The external pilot and its descriptive diagnostics stay separate.

## Evidence available before registration

* [Verified release chain](../../results/v3.1/gemma12b-qualification/chain.json) covers the 512 instruction presentations, ten solo puzzles and paired controls, eight engineering blocks and 32 external pilot blocks. The pilot commitment is `80ddb185936680a66b10c23f9b3811c3588848be4cf8b092fa1b48ec4b8ae6a2`. No pilot game enters the primary estimates.
* [Recovery worker](../../scripts/v31_durable.py) SHA-256 `37be56744ab072f5a41591d56c671eeba915c6d08d56bb7d02198b521429d33f`. The [disconnect rehearsal](../../results/v3.1/gemma12b-qualification/disconnect.json) used two real completions for two decisions. The worker recovered the first after a dropped connection. A lost backend response remains an operational risk.
* The [forecast](../../results/v3.1/gemma12b-qualification/budget.json) is 268.68 real days of uninterrupted computation at the measured load for this robust plan. Reserve 407.7 GiB for the main journals and at least 104.9 GiB for compressed worker payloads, plus overhead, spare capacity and an independent backup. The forecast excludes preparation, downtime and verification. For a smaller budget, decide on a revised target and register a different plan **before** drawing confirmation blocks. Never run multiple profiles on one confirmation dataset.
* Before dispatch, record resource authorization, independent backup and monitoring arrangements, responsibility for operational incidents, acceptance of the chance that only missing-data bounds can be reported, and the external registration identifier. Lock the approved text, software revision and execution environment. Record the resulting new assignment commitment externally. The [execution instructions](run.md) describe the two steps. No registration identifier or assignment commitment has been issued for this draft.
