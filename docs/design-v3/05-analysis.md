# 05 · Analysis plan and decision rules

## 1. Freeze the question before opening results

The primary population is the independent block distribution in Chapter 1. A single block supplies a vector of nine potential outcomes realized in nine fresh simulations. The primary policy, puzzle, horizon and channel are fixed. Estimate the expected differences across independent blocks. All paired outcomes include the particular execution variability of the qualified inference configuration. The analysis does not assume independent actors within a team or independent games within a block.

A score is reconstructed from the committed placement ledger and separately from the board at each boundary. Let A(r) be the cumulative number of distinct originally loose shards on the vase at the end of round r. A(0) is zero. Let P(r) = A(r) / 42. A transfer or bench join is zero progress. Placing a group of three adds 3/42. No attachment is undone. For a solved game, carry P = 1 through the remaining rounds. For a genuinely quiescent game, carry the last P through the remaining rounds. Do not add invented decisions to either game. An interrupted, unverified or unstarted game has no final point estimate.

**Primary endpoint Y = P(36).** The primary unit reported is percentage points, accompanied by the equivalent number of loose pieces out of 42. Calculations use unrounded counts. This endpoint answers how far the team gets under an equal opportunity budget. It is possible to improve this score without changing the chance of a completely assembled vase.

## 2. Three confirmatory effects

In each block denote the full-interaction values by L4, L6, R4 and R6. L means lattice and R means random regular. A degree suffix counts direct neighbours. Form all three effects inside each block before averaging.

| Effect | Block contrast | Positive values mean |
|---|---|---|
| T, topology | [(R4 − L4) + (R6 − L6)] / 2 | Random regular performs better when both degrees receive equal weight. |
| D, density | [(L6 − L4) + (R6 − R4)] / 2 | Six neighbours perform better when both families receive equal weight. |
| I, interaction | (R6 − R4) − (L6 − L4) | Adding two neighbours helps more, or hurts less, in random regular networks. |

T and D lie between −1 and 1. I lies between −2 and 2. I is the full difference of differences. Do not divide it by two. The random family draws new edges at the second degree. Interpret the intervention at the ensemble level. Never weight a block by its number of calls, tokens, active actors, solve status or number of eligible pairs.

**Worked block.** Suppose the full games attach 17, 25, 23 and 27 pieces in L4, L6, R4 and R6 order. Topology differences are six and two pieces, giving T = 4/42 or 9.52 points. Density gains are eight and four, giving D = 6/42 or 14.29 points. I = −4/42 or −9.52 points. The random graphs lead at both densities and gain less from increasing density. This example is arithmetic, without observations from any real controller.

### Estimation and multiplicity

For each contrast vector of length B use its ordinary mean, sample standard deviation s with divisor B − 1, and standard error s / √B. Use a two-sided one-sample t reference with B − 1 degrees of freedom for the null of zero mean block difference. The normal approximation is across independent block contrasts. No assumption that within-game placements are independent Bernoulli trials enters the calculation.

* Set family-wise alpha to 0.05 across the three primary tests. Report raw two-sided p and Bonferroni-adjusted p equal to the smaller of one and three times raw p. Reject at adjusted p at most 0.05.
* Report the estimate plus or minus the t quantile at 1 − 0.05/6 times the standard error. Each marginal interval has 98⅓% coverage under the reference model. Together they target at least 95% simultaneous coverage. Also show unadjusted 95% intervals, explicitly labelled.
* Show all four cell means, their empirical distributions, each simple paired difference at fixed degree and at fixed family, sign counts and the scatter of paired outcomes. A sizeable interaction calls for reading those simple differences even if a main effect averages near zero.
* If s is exactly zero, show the constant difference and the block count. Mark the t statistic, p and t interval undefined. Keep the family size three. No claim of perfect precision, guaranteed equivalence or a discovery from a degenerate interval.
* As a sensitivity check, draw 20,000 bootstrap samples of B whole blocks with replacement using the frozen analysis namespace. Recompute all reported paired quantities on each shared index vector. Report empirical 2.5% and 97.5% quantiles with linear interpolation at fractional rank (n − 1) times the probability, counting ranks from zero. Also show leave-one-block-out ranges. Keep the confirmatory decision method fixed even if these differ.

The smallest effects chosen to guide planning are **two loose pieces on average for T or D** and **four pieces for I**, equivalent to 4.76 and 9.52 percentage points. These are project judgements. Two pieces are most of one player's initial inventory. A four-piece interaction represents a materially different response to extra links. Show these bands beside the intervals. A significant but tiny difference may have little practical value. An interval spanning useful benefits and harms is inconclusive. A claim of practical similarity requires the entire simultaneous interval to lie inside the corresponding band and the paired sample SD to be positive. Always show the bounds.

## 3. Sample size and external pilot

Fix **96 independent confirmation blocks** in this revision, for 864 unique games including 384 full games. Before them, run 12 development-independent live pilot blocks, 108 games in total. Never combine pilot and confirmation. No sequential efficacy looks, early success stopping, unblinded sample extension or substitution of a different contrast.

At 96 blocks, the planning approximation for 80% marginal power uses a two-sided critical value near 2.44 and the 80th normal percentile near 0.842. Their sum divided by √96 is about 0.335. Thus the detectable difference is approximately 0.335 times the paired block SD. This refers to one test under the multiplicity correction. Joint power to find all three effects depends on their dependence.

| Paired SD in progress units | Approximate detectable difference | Equivalent piece count |
|---:|---:|---:|
| 0.05 | 1.68 percentage points | 0.70 |
| 0.10 | 3.35 percentage points | 1.41 |
| 0.15 | 5.03 percentage points | 2.11 |
| 0.20 | 6.70 percentage points | 2.81 |
| 0.30 | 10.05 percentage points | 4.22 |

These rows illustrate assumptions. No empirical V3 variance or power is presently known. The corresponding approximate maximum planning SDs are 0.142 for T and D and 0.284 for I.

**Binding decision after pilot.** An independent gate report provides the three sample SDs, floor and ceiling diagnostics, incident counts, opportunity use and throughput without contrast signs, cell labels attached to progress summaries or interim p values. For each of the three SDs compute a conservative planning value by multiplying it by √(11 / q), where q is the lower 10% chi-squared quantile with 11 degrees of freedom. The factor is about 1.40 and approximates a one-sided 90% upper SD limit for normally distributed contrasts. With 12 bounded observations it is an engineering margin. Inspect the distribution of absolute deviations and the number of ties. A zero pilot SD fails the sensitivity gate and requires investigation.

Use the precise noncentral-t calculation for the gate. For each target difference δ, evaluate both rejection tails at the family-adjusted critical values for 95 degrees of freedom, with noncentrality √96 × δ divided by that contrast's planning SD. Require at least 0.80 for every contrast as well as the operational and behavioural gates in Chapter 8. Archive inputs, quantiles, software version and all three power estimates. During validation, simulate bounded synthetic paired scores with known dependence and check false-positive behaviour and power, including point masses at zero and one. A mismatch beyond the thresholds in Chapter 8, section 8, triggers methods review before opening confirmation.

If the gate fails, report a feasibility study. Compute the first larger multiple of 12 attaining the planning target for all three contrasts as a costed proposal, if meaningful. A changed sample size, target, controller, geometry, clock, interface or primary endpoint requires an explicit new registered version before independent collection. A repair that affects play requires new qualification and pilot data. The original design never silently shrinks or expands.

## 4. Secondary outcomes and mechanism checks

Apply the same paired block structure to each secondary outcome. Label these analyses exploratory, show unadjusted paired intervals and give the number of contributing blocks. Do not turn a favourable secondary result into a primary conclusion.

| Outcome | Exact definition |
|---|---|
| Completion by H | One if A(36) = 42, otherwise zero in a valid game |
| Restricted time unsolved | First solve boundary if solved, otherwise 36. An end-of-round-36 solve and a failure both use 36, hence always show completion separately. |
| Progress over time | Mean of P(1) through P(36), including carried values after valid early stops |
| Milestones | Earliest round attaining at least 11, 21, 32 or 42 pieces. Report cumulative attainment by round. Missing milestones remain unreached. |
| Exposure | Awake decisions, sleeping opportunities and unspent opportunities after terminal stop, separately. Their sum is 504. |
| Parallel work | Completed material actions per committed round, maximum simultaneous completions and proportion of deliveries received during a valid non-idle material action |
| Work allocation | Number of distinct actors initiating successful snaps, per-actor piece credit at placement, Gini coefficient of those counts including zeros and maximum share. Mark concentration undefined if no pieces attach. |
| Search | Unique eligible actor-pair tests, exact success rate per admitted test, instrument exclusions, repeated tests by different actors and contention per valid snap claim |
| Topology use | Distinct directed sender-recipient pairs with at least one text or structured packet divided by twice the graph edge count. Report material transfers on their own directed support. |
| Model and operating cost | Tokens, wall time, model errors, invalid slots, peak occupied context and service latency. Divide totals for rate estimates only after declaring the denominator. |

All rates with no eligible opportunities are undefined, including edge-use fractions in S. For the parallel-work fraction, a receiver's admitted inspection, snap, join, split or give counts, including a valid exact negative result. Idle, waiting, browsing, invalid and conflicted work do not count. A material action count excludes packet sends. A two-piece snap is one operation and two pieces. For concentration with total credit C > 0, sum absolute differences over all ordered player pairs and divide by 2 × 14 × C.

### Channel contrasts

For each matched graph compute F minus M, M minus S and F minus S. Average each over all four graph conditions **within each block** for a channel-wide estimate. Subtract S only once from the corresponding four-game mean. Compare T, D and I in the messages arm with their full-arm counterparts using paired within-block differences. Report family-specific opportunity funnels even if effects are small. A silent game cannot identify a topology contrast.

### Cooperation and transfer accounting

Count request attempts, legal sends, delivered notices, opportunities with a visible active request, opportunities where at least one compatible gift was possible, explicit response attempts, successful transfers, unreferenced matches, coincident independent deliveries, declines, withdrawals, obsolescence, expiries and terminal closures. Count each request once at each applicable stage. Map the number of eligible response turns separately. A request with no chance to be answered stays in the send totals and is excluded from response-given-opportunity rates. Show numerators and denominators. A zero denominator is undefined.

Track the first subsequent placement of each transferred shard, original owner, transfer path length, last giver, receiving actor's concurrent work, and rounds between receipt and placement. A handoff and later placement are observable events. They do not prove that the handoff caused the score. A transmitted claim is an observed packet. Never label it “used” merely because the recipient later tested the named pair. If qualitative coding is added, freeze a blinded double-coding rubric and assess agreement before coding study data.

To describe voluntary specialization, record how loose inventory and correct contacts internal to each bench change, from sealed geometry after the game. For each post-round boundary, count true contacts between still-loose pieces. Divide the number with a common owner by this total when positive. Report a size-adjusted reference using the sum over owners of nᵢ(nᵢ − 1) divided by n(n − 1), where nᵢ is loose inventory count and n its total. This is a hypothetical uniform reassignment with bench sizes held fixed and existing group constraints relaxed. Intact groups mechanically induce same-owner contacts. Report observed minus reference, the number of joined groups and effective active workers. No identity of an untested contact can enter future player prompts.

### Avoid conditioning away the treatment

Display diagnostics by arm and degree. Do not adjust the primary contrasts for messages, computation, elapsed inference time, realized clustering, contacts made accessible, transfer count, valid turns, solve status or amount of idle time. These may be consequences of the intervention. Survivor-only solve times and progress per active agent select different subpopulations. If shown, label them descriptive and accompany them with full-cohort metrics.

## 5. Failures, missingness and certification

Distinguish a policy choosing badly from an unavailable measurement. All observed legal outcomes, unsuccessful proposals, genuine quiescence, malformed model decisions with intact transport and policies that rarely communicate remain in their assigned conditions. A changed prompt, missing response with uncertain execution, hidden truncation, tampered fixture, unauthorized write, impossible transition or replay disagreement is an incident. Record the last good boundary. Preserve the original assignment under the recovery rules of Chapter 6.

Certification requires 96 complete, valid, replayed nine-game blocks and the precommitted controller and analysis identity. A missing M or S cell also prevents certification of this complete design. Do not replace a hard graph, switch to complete cases, treat service failures as puzzle losses or extend a deadline in just one arm.

If any outcomes remain missing, publish the complete disposition table, including unstarted games, and partial-identification bounds. A verified absorbing solve or terminal state has its exact value. For a genuinely missing game with trusted history the lower endpoint is its latest verified P and the upper endpoint is 1. Use [0, 1] if the earlier history is compromised. For each contrast coefficient use the lower endpoint for a positive weight and the upper endpoint for a negative weight to form the minimum. Reverse the endpoints for the maximum. Sum within block and average bounds over **all planned blocks**. These bounds express uncertainty about missing outcomes only. Sampling uncertainty remains separate. Never label this a completed confirmation.

## 6. Report specification

Deliver one immutable analysis table with one row per scheduled game, plus per-round, per-actor, per-attempt and per-request linked tables. Publish the full cell key, assigned and observed graph metrics, fixture and study identity, controller digest, stop category, incident state, progress, completion, opportunity, use and cost denominators. Include the 96-row paired-contrast table with the raw cell values. Export identifiers without private answer files in the public dashboard.

The report opens with a cohort-flow table, gate results and all three primary estimates with simultaneous intervals on a common percentage-point axis. Show the two family means against the two exact degrees, the paired distributions across fractures, nine cumulative progress curves with proper uncertainty, completion and time unsolved, traffic and allocation, and cost including failed attempts. Curves show pointwise uncertainty and support no per-round confirmatory tests. Label every figure with the actual policy, horizon, agents, pieces, phase, completed blocks and unit. Deliver a plain-language conclusion that names the model and the actual graph ensembles and distinguishes completion from progress.
