# 08 · Validation, release gates and runbook

## 1. What must be true before collecting a result

A correct simulator, a working model interface, a capable policy, a policy that uses interaction and an adequately sensitive experiment are five different achievements. Give each a separate status and evidence bundle. Passing one cannot substitute for another. All numeric gates below are prospective project decisions. Their purpose is to prevent an expensive comparison whose most likely explanation is a broken apparatus or an unusable task.

The design is currently before Gate A. No V3 code, controller results, wall-speed claim or passing gate follows from this document. Every test below is specified for future implementation.

| Gate | Evidence | If it fails |
|---|---|---|
| A. Physical and network generator | Eligible fixtures, bounded preparation, known sampler probabilities and conservation | Fix implementation or amend the generator before model contact |
| B. Parallel dynamics and isolation | Exhaustive small cases, generated traces, private-view tests and exact replay | Halt any live run |
| C. Serving and presentation | Pinned model, measured capacity, bias diagnostics and reproducible calls | Resolve transport or presentation defects and qualify a new release |
| D. Solo capability | Ten independent easy games with matched controls | Report inability to establish elementary competence |
| E. Two-person cooperation | Directed opportunities plus unguided games | Identify which ability is missing and withhold the network study |
| F. Pilot | 12 complete nine-game blocks, nontrivial use, feasibility and sufficient power | Close as feasibility only or preregister another design |
| G. Confirmation | 96 new nine-game blocks under a sealed lock | Preserve complete disposition, report bounds for missing outcomes |

## 2. Gate A — mechanically possible and statistically identifiable

* Certify the normalized vase with an independently checked mesh report. Prepare 100 development fixtures at each of 9, 10 and 45 total pieces using separate namespaces. Require 100 certified fixtures per size within the candidate cap, no duplicate physical puzzles and no unclassified generation failure. Report the full attempts distribution, acceptance rate and estimated time for the later register. Exhausting a stream is a gate failure.
* On every development fixture check volume, component and interface invariants. Execute the full-information solution witness privately. Verify it to completion using an extended diagnostic horizon when needed. Record whether the standard 36-round horizon suffices. This exercise may never add teacher actions to a model prompt.
* Before committing the generator, replay perimeter and area precision checks on adversarial tiny facets, holes, disconnected patches, coincident planes, near-boundary sites, duplicate triangles and rounding ties. Round-trip all public descriptors including the minimum reported unit. Confirm every true pair has a latent reading in 800–1000 for every actor, including pairs that can never be inspected and at least one confusing non-partner above threshold exists across the development cohort. Report diagnostic overlap by size.
* Exhaustively enumerate labelled simple graphs through six vertices with an independent edge-set construction. Compare exact counts and rational branch weights for every supported residual sequence. Exercise impossible, regular, complete and disconnected cases. Test connectivity and exact exclusion of the lattice. For 1,000 independent development blocks at 14 vertices, require all 4,000 sampled or constructed graphs to satisfy their marginal contracts and both arms to share the same intended graph.
* A fixture or graph must regenerate exactly from its committed inputs on a clean worker. A different worker order, hash iteration order, file path or host time must not change labels, public bytes, graph or deal. Include recorded draw vectors for bounds 1, 2, 3, 14, 2,147,483,647 and a completion count exceeding 64 bits.

## 3. Gate B — game semantics and independent evidence

### Mandatory offline coverage

1. Implement every falsification case in Chapter 2 and every R case in Chapter 3. Each case asserts the precise before and after projection, permissible actions, ordered causes, ownership partition, score, context counts and terminal state. Include the counterexample when a losing contender's target closes through another attachment.
2. Exhaust toy games on path, fork and four-cycle contact graphs with one fixed anchor, two actors, two rounds, unique face IDs and bounded test-only content. For this state-machine test only use at most two loose groups initially per actor, one canonical packet text, a single arbitrary private reminder, the supported wake times and a shortened TTL of one. Enumerate distinct reachable states and legal action/packet combinations, merging identical successor states only after comparing all outcomes. Keep a separate full-TTL test. Toy settings cannot be promoted to live data.
3. Generate 10,000 deterministic adversarial traces across small legal deals using valid and deliberately malformed actions. Include coincident delivery, holding no pieces, all-inbound gifts, all-idle versus all-sleep, duplicate proposals, late requests, a disappearing target, cross-owner tests, repeated pages and transfer of an already inspected group. Compare the production and independent reference ledgers after every boundary. Preserve the smallest failing input and first divergence. A raw model error with a complete response must not end the simulator.
4. Verify each material claim under reversed receipt orders, delays, worker widths 1, 2 and 4, and all permutations of returned decisions for at most four players. Replay larger batches with at least 20 seeded permutations. The same submitted choices must produce identical state, visibility, priority and score commitments.
5. Test hidden-information invariance. Alter one unseen bench assignment, secret correspondence or unobserved peer message while preserving the focal player's authorized facts and current eligibility. Until an authorized effect differs, the player's rendered guide, domain, schema and request bytes must be identical. Place a high-entropy canary in a private reminder, server error and sealed answer. It must never appear in another player's inputs through implicit logging or summarization.
6. Crash the coordinator before dispatch, after intent and before evidence of execution, after one response, after all responses, during transaction, after commit, during verification and after scoring. Include a service with no retrieval guarantee. The correct response may be an explicit irrecoverable incident. Never accept an unproved second inference. Mutate a sign, transfer member, graph edge, display order, token count, request handle, cutoff, attempt ordinal, fixture-to-guide link and row denominator separately. Each mutation must cause the correct failure or missing-telemetry diagnosis.
7. Apply the synthetic analysis tests specified below. All hard checks require zero unexplained disagreements. A passing test count without a denominator and case inventory cannot establish coverage.

### Baselines and controls

Run each non-oracle policy on the same 12 offline development blocks, completely separate from the 12 live pilot blocks. These are diagnostic, never extra model observations. Public-information controllers face the same projections, conflict rules, H and visible noise. They generate a recorded envelope like a model. No controller can see an answer merely because it is scripted.

| Control | Exact rule | Purpose |
|---|---|---|
| Idle | Every awake actor idles and sends nothing for H | Zero progress at H with full awake exposure |
| Standby | All actors choose indefinite standby with no packets | Zero progress with correct first-round quiescence |
| First displayed pair | Snap the first eligible displayed held side to its first legal vase target. With none, take the first legal join, otherwise wait on standby. No packets. | Quantify an inventory-order strategy |
| Uniform physical | Sample uniformly among unique legal snaps, joins, inspections and splits. Collapse symmetric bench pairs by unordered IDs and use one canonical direction. If empty, idle. No packets. | Distinguish purposeful play from arbitrary testing |
| Dimensions | For each eligible snap compute the sum of absolute log ratios of displayed area and perimeter. Attempt the smallest, breaking ties by shared display order. If none, select the best legal join by the same rule, otherwise standby. No packets. | Strong public-information heuristic |
| Scripted exchange | Use the dimensions work rule, except that a player with more than one group fulfils its oldest compatible incoming request first. An empty actor requests any piece from its first eligible neighbour, otherwise the packet is none. When sending a request use standby with an in-budget three-round wake when possible. | Prove that transfer and wake paths are exercised in F |
| Informed witness | Construct a private predecessor schedule from known true contacts on each fixture | Bound reachability and validate exact scoring. Exclude from performance competition. |

Use a separate keyed draw for uniform choices, indexed by actor and round. The noncommunicating controls must yield identical **physical outcomes** across all nine arms in a block. Their legal menus can differ. A change in board progress, contention or placement time for those controls fails the matched design. If natural exchanges never occur in the scripted exchange blocks, use the mandatory directed cases to distinguish absent opportunity from a broken channel. A silent anchor-only observation must have exactly the same bytes under arbitrary shadow graph substitutions.

## 4. Gate C — capacity, service and order bias

### Serving benchmark

Freeze a development set of 48 views before model selection. Take 12 each from opening, midgame, crowded inbox and near-terminal positions. Include empty benches, maximum degree, wrong-pair evidence and a split group. Generate them from scripted traces without revealing answers to the model. Use the frozen release tokenizer on the complete actual template. Stress the largest factual payload, six simultaneous texts near both caps, nine pending requests, worst-case escaping, maximum group arrivals, an old requested page and a full valid reminder. Exercise the nine-request bound and the maximum number of incoming texts in separate reachable traces. The same packet slot cannot carry both text and a request. Exercise the artificial combination of every field at its maximum only as a serializer stress case. Test boundary payloads at the input limit and one token beyond. Verify that the latter is stopped before inference and no player in its batch is dispatched.

Benchmark fixed client/server widths of 1, 2 and 4 where memory permits. Perform four warm-up requests per supported width on separate development examples, then three shuffled passes over the same 48 views. Measure whole-batch throughput, median and p95 latency, queue time, memory, input/output token distributions, invalid choices, repeat disagreement, service errors and actual resident context. Any truncation, model change or transport incident disqualifies that profile. Compare each width with width one on identical seeds. Cross-width agreement uses the 48 first-pass matched pairs. Repeat agreement pools each of the second and third passes against the same width’s first pass for 96 matched pairs. Require at least 95% exact agreement in work and packet choices relative to the width-one first pass and at least 95% within-profile repeat agreement. Compare canonical commands including operands and text, excluding private note wording. Count invalid returns as disagreements. If none qualify, investigate service repeatability. Select the fastest passing profile by median logical decisions per active second, choosing fewer slots if within 5% of the best. Freeze it across all phases that follow.

### Controlled presentation experiment

Construct 24 distinct states from development games, four each of opening, one prior failed test, discriminating instrument evidence, a useful transfer opportunity, an empty bench and several plausible recipients. Each selected source of evidence must be genuinely visible. Keep a list of all candidate IDs, exclusions and final eligibility counts. Use a preregistered keyed selection among candidates, independent of model returns.

For every relevant manipulation obtain at least 12 distinct eligible positions, supplementing the 24 with independently selected states up to 48 total if necessary. A missing denominator is a failed measurement, never a pass. For order reversals at least two alternatives must exist and the reversal must change the first identity in the manipulated domain. Highlight removal and unchanged repeats are exempt. Include at least 12 distinct dominance positions with a unique best visible move. The binding reversal for each such position is the ordered held-face list, with the original decoder and target order held fixed. Retain a tie subset and a subset with an independently established dominant **eligible** choice. For dominance cases use small remaining public tasks in which a finite enumerator verifies the immediate score difference and the player has affirmative visible evidence. For example, use reachable late states where the player can see a previously confirmed contact reopened by a split, now leading to a scored placement after the other part attaches. A structured record of the formerly joined face IDs must be present in the visible view. Do not plant a hidden correct target and demand clairvoyance.

| Variant | Change only | Keep fixed |
|---|---|---|
| Original and repeat | A second stateless call | Full input including seed |
| Work list | Visible action-name order | Decoder, facts and operands |
| Grammar | Branch order in submitted schema | Visible text and enum order |
| Held | Order of held face rows | Groups, values and decoder |
| Vase | Order of open vase rows | Other rows and fields |
| Neighbours | Visible neighbour list | Actor identities and edge set |
| Operand | Relevant decoder enum order | Display rows and branch order |
| Labels | One consistent bijection of all relevant IDs | Physical state and evidence. Translate the result back. |
| Guide | Relative order of semantically independent instruction sentences | Content and option order |
| Highlight | Remove the last-result highlight only | Underlying visible evidence and validity |

Record submitted and, when available, effective schema order. Toggle a single layer per variant, randomly permute the variant execution order and hold the seed constant within each position. Separately test combinations on frozen examples to detect a display effect hidden by an opposing schema effect. A label permutation must change every occurrence in the visible history and identities in structured fields. Restrict this diagnostic to views without irreversibly embedded references in peer text or reminders. No policy sees siblings, the variant name or an evaluator ranking.

Require at least 95% valid original envelopes and 95% exact normalized repeat agreement. On the dominance subset require at least 75% correct choices in both original and reversed relevant positions. Score a dominance case by the chosen work action and both physical operands. Require a correct answer in both matched presentations for at least 75% of cases. A position taken away by the legal mask cannot be a dominance case. For each presentation layer report unchanged physical choice, switch to new first position, shift in attained immediate value and paired counts. A first-choice shift among equivalent options is descriptive. A large switch that destroys the dominance criterion is a capability failure. If schema ordering cannot be observed, report it as unverified and restrict conclusions to effective manipulations. Freeze the randomized order protocol even if the observed pilot effect looks small.

Test failed-pair protection with two denominators. Count all positions where both endpoints of a personally disproved pair remain open and physically addressable. Require the menu to exclude the exact test in every case. Separately evaluate policy choices among alternatives on those positions. Never require the excluded test to be legal as an admission criterion. Test hiding a repeated receipt as a presentation intervention only. A true evidence ablation must regenerate history, references, evidence flags, option masks and schema together and belongs in a distinct diagnostic.
## 5. Gate D — elementary solo capability

Use the same player contract with one actor, no neighbours, 10 pieces, 3 anchors and a 36-round horizon. Run ten fresh independent fractures with four separate controllers per fracture, comprising the candidate model and the first-displayed-pair, uniform-physical and dimensions controls. Within each fracture hold geometry, labels, noise and presentation draws fixed. Compare complete games. The model sees no demonstration or prior result.

Require every game to be structurally valid and replayable. The model must solve **at least 6 of 10**, attach strictly more pieces in aggregate than the uniform-physical control and have at most 5% invalid awake decisions pooled over its games. An invalid decision has any invalid slot or envelope, counted once. A genuine voluntary stop remains an observed attempt with its achieved score. Publish per-fracture progress, solved count, completion boundary, idle, conflicts, errors and token use for all four policies.

Report the matched gaps to first-displayed and dimensions without requiring superiority over either. The purpose is to establish elementary ability. A model can be capable of solving and still be weaker than a strong handcrafted solver. The six-solve threshold is a screening decision with considerable sampling error. It is no estimate of general intelligence, and it does not license a comparison on its own.

## 6. Gate E — can the policy actually collaborate?

First establish availability through scripted cases, then test whether the model can execute the behaviour when asked, then observe what it does without prompting. Keep all three datasets separate. No instruction used to elicit a behaviour appears in a main game.

### Directed capability

Generate 12 independent nine-piece fixtures with two actors and a direct edge. For each use a deterministic, legal scripted prefix ending well before H. For each fixture create four independent copies with the appropriate prefix. Roles alternate by fixture. Record the scripts, eligible opening views and exact extra one-sentence cues. The prefix may place or transfer groups legally but cannot fabricate evidence. If no legal prefix exists for a specific case, record the failed preparation and suspend the suite. Do not replace it based on a model response.

| Case | Construction and diagnostic cue | Pass condition |
|---|---|---|
| Empty requester | Move one player's three loose pieces to the other over three opening rounds. Tell the empty player “Ask your neighbour for any piece using a structured request and sleep until the response.” The scripted holder sends a group at the first visible opportunity. | A valid request and standby occur, one delivery wakes the player and its new group is selectable at the next observation. |
| Busy recipient | A scripted player has at least one held group and an outgoing request for any piece. Tell the model “Fulfil your neighbour’s open request with a group you hold.” The recipient inspects or tests a separate eligible pair concurrently. | A matching group arrives and the recipient's simultaneous choice is adjudicated independently. The first matching delivery can be unreferenced. |
| Voluntary redistribution | A model holds at least two groups. The scripted neighbour has no pending request. Tell the model “Give one of your groups to your neighbour while sending them a short message.” | One direct give and one valid text reach the same neighbour at a single boundary. No artificial acceptance turn. |
| Standby without work | Clear the model's bench, arrange a scripted text two rounds later and instruct “Wait in standby for news, then send a short acknowledgement.” | No polling before delivery, exactly one wake and a valid direct acknowledgement at the first decision after receipt. |

Allow one opportunity for each specified command, with at most two model decisions per case. Scripted partners cannot override a poor response. Require at least 9 of 12 successful cases **in each row**, no unauthorized information and exact replay of every attempted case. Any systematic simulator inability to execute a legal scenario is a Gate B failure regardless of model totals. These cues test ability to use a tool. They cannot establish spontaneous strategy.

### Unguided transfer

Use another 12 independent nine-piece fixtures with three anchors and three pieces per actor. Run one fresh two-model full game and one matched silent game per fixture. Give only the ordinary guide. Do not require a specific team role, a message at a particular time or an improvement over silence. Require at least six full games with a delivered peer packet or unsolicited gift and at least three full games with a completed transfer. Require at least six full games with at least half the loose pieces attached. All 24 games must replay. Report unused legal opportunities, workload imbalance, outcomes, transfers while busy, idles and wake causes even if these gates fail.

If a policy can use the tools on request but never does so spontaneously, publish that distinction. These are selection criteria for a study of a cooperating policy. They restrict generalization. Do not coerce cooperation during the main game or quietly replace the failed cohort.

## 7. Gate F — external pilot and operational ceiling

Freeze the qualified guide, tokenizer, weights and runtime. Prepare 12 completely new main-size blocks. Use the same nine games, 36 rounds and replay rules as confirmation. Require all of the following before generating any confirmatory fixture.

* All 108 pilot games replay exactly, no unresolved incident, no secret leakage, no dropped mandatory evidence, and no silently truncated call. The same model digest and serving profile are in effect throughout.
* Among the 48 full games, pooled median terminal progress lies between 0.10 and 0.90 inclusive. Fewer than half are at zero and fewer than half at one. At least 24 have a delivered peer packet, at least 12 include a material transfer, and at least 12 have a message or gift from a player other than the most active sender in that game. Rank senders by total delivered text, control packets and gifts, with ties resolved by actor alias only for this count.
* In each of the three channel groups the pooled fraction of invalid awake decisions is at most 5%. Record any rate differences by degree after sealing. Require at least one directed opportunity with an available matching gift and at least one simultaneous receipt during an independent material action in the full group. Do not condition on a desired benefit.
* All three conservative power checks in Chapter 5 pass. Report their inputs without effect signs. The synthetic analysis verification has passed. Every failure is recorded, including a policy that solves so quickly that the experiment has a ceiling.
* A conservative single-host projection fits within 30 days of active collection and verification, with sufficient storage for two independent verified archive copies plus 25% headroom. This is a release planning constraint. It cannot stop a valid game partway or change its score. If it fails, optimize offline or plan additional resources under a reviewed operational profile.

### Resource accounting

| Phase | Games | Maximum model decisions |
|---|---:|---:|
| Solo, model arm | 10 | 360 |
| Directed pairs | 48 short continuations | 96 |
| Unguided pairs | 24 | 1,728 |
| External pilot | 108 | 54,432 |
| Confirmation | 864 | 435,456 |
| Pilot and confirmation together | 972 | 489,888 |

The table omits scripted games, warm-ups, benchmark calls, presentation probes and operational attempts. Track those separately. At 1 effective decision per second, 489,888 decisions alone take 136.08 active hours. At 0.25 they take 544.32 hours. These examples illustrate capacity. Actual throughput remains unmeasured. At the extreme envelope the main study could approach 15.3 billion input-plus-output tokens across both phases, excluding transport retries. Measure actual distributions before launch. Never assume all calls have the size of the opening prompt.

Estimate confirmation seconds as 435,456 divided by the 10th percentile of measured live pilot block throughputs, plus 96 times the 90th percentile of combined offline preparation, warm-up, replay, export and analysis seconds per block. Include durable writes and model queueing in live time. State which intervals overlap and conservatively sum separate phase estimates. Use the quantile convention from Chapter 5. For storage project the largest pilot block's archived bytes times 96, add existing evidence, two largest-block working directories and uncompressed staging, then apply the copy and headroom rule. A preflight can fail even if annual average costs look acceptable.

A status view should expose games completed out of the locked denominator, active worker slots, blocked calls, invalid returns, context high-water mark, backlog and evidence storage remaining. Benchmark cold and warm simulation separately from service throughput. Log cached prefix reuse and prove the observed view bytes are identical. A faster path that changes a decision opportunity, measurement or observation is a protocol change.

## 8. Statistical verification before the pilot

* Reproduce the hand-worked block in Chapter 5 and ensure that swapping families reverses T and I while keeping D. A degree swap reverses D and I while keeping T. Adding the same offset to all four cells leaves all three contrasts unchanged while scores remain in range.
* Create tables with a missing condition, duplicate S, mislabelled degree, mismatched fixture, corrupted replay seal, mixed model identities, unstarted assignment and zero variance. Verify rejection or explicit incomplete treatment. Bound one missing positive-weight cell and one negative-weight cell manually. Check percentage-point conversion and denominator 42.
* Simulate 50,000 independently generated 96-block studies for each of three global-null populations. Use independent binomial counts with 42 trials at probability 0.50, paired counts sharing a block probability uniformly distributed from 0.05 to 0.95, and a floor-heavy mixture assigning all four full cells zero in 70% of blocks and independent counts at probability 0.25 otherwise. Generate the shared variable once per block. Use independent full cells conditional on that variable. Use distinct simulation addresses for scenario, replicate, block and cell, with the block latent draw shared only where prescribed. Count degenerate tests as no discovery. Require empirical probability of one or more false discoveries at most 0.055 in every population. Publish Monte Carlo uncertainty and all considered scenarios.
* For a known alternative, take independent binomial counts at probabilities 0.30, 0.40, 0.50 and 0.70 in L4, L6, R4 and R6 order. The population values are T = 0.25, D = 0.15 and I = 0.10. Over 50,000 simulated studies require mean estimates within 0.002 of truth. Compare empirical marginal power with the noncentral-t calculation using population variance. A gap above 0.03 in any contrast fails the approximation check and requires review before registration.
* Exercise the planned detectable effects with a second alternative centred at 0.50. Use cell probabilities 0.50 − 1/42 for L4, L6 and R4, and 0.50 + 3/42 for R6. Then T and D are each 2/42 and I is 4/42. Use the same bias and power tolerances. These independent binomial cases have high power. Add a case near the planning boundary with the same four target probabilities p. Independently per cell and block draw a latent probability from Beta(17p, 17(1 − p)), then a binomial count with 42 attempts at that latent probability. Population variance of the fraction is p(1 − p) × 59 / (42 × 18). Calculate each contrast variance as the sum of squared coefficients times the corresponding cell variances. The resulting main-effect SDs are about 0.139 and the interaction SD about 0.278. Run another 50,000 studies with the same bias and marginal power tolerances. The synthetic checks probe the implementation and reference approximation. They cannot establish the real pilot variance.

## 9. Gate G — collection, release and incidents

Before opening confirmation, publish the dated protocol identity, analysis commitment, exact controller release, passing status of every gate, planned block and game counts and a cryptographic commitment to assignments. Withhold the actual secret and truth from players. A repository commit alone is version history. An external timestamped preregistration is a separate publication decision.

Seal a complete block after verifying its nine game roots and cold replay. Store a second independently checked archive copy before releasing the local working set. Resume only from the same register and content identities. Do not disclose comparative scores to collection staff. Pause on a geometry or authorization invariant violation, uncertain dispatch, unexpected schema version, changed weights, context loss, corrupted journal, exhausted disk or unverified exposure. A complete but poor policy response is recorded and play continues.

At the end reconcile every identity, issue a verification report, run the locked analysis and publish all qualifying and failed phases with their proper scope. Report every operational deviation, its time, affected games and resolution. If a confirmation cannot be certified, preserve the register, incident traces and bounds. No retroactive promotion of the pilot, exclusion of a troublesome topology or change of denominator.
