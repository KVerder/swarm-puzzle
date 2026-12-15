# Can we estimate changes in the chance of solving?

**This is a coarse-effect design.** In synthetic independent games with a true five percentage point topology effect, only 1,737 of 15,760 confirmations that fit the budget excluded zero. A narrow scientific question about such effects deserves a different budget or design. A screening pass does not authorize a live experiment.

[Code](../../../feasibility/precision.py) · [Synthetic counts](synthetic.json) · [Tests](../../../tests/test_v31_precision.py)

## Scope and estimands

Freeze one controller, puzzle distribution, communication and transfer rules, network size, horizon and full-interaction task before the external pilot. Each independent fracture block generates **one** paired vector of four indicators in order M4, M6, R4, R6. M denotes the modular ensemble, R the random regular ensemble. A verified complete assembly by the horizon scores one, every other valid terminal outcome scores zero. Pair seats, physical deal, measurements and other nuisance draws within the block as specified by the protocol. All four indicators may be dependent. No replication credit accrues for multiple agents, rounds or repeated deals of the same fracture.

| Reported effect | Per-block value |
|---|---|
| Topology T | ((R4 − M4) + (R6 − M6)) / 2 |
| Density D | ((M6 − M4) + (R6 − R4)) / 2 |
| Interaction I | (R6 − R4) − (M6 − M4) |

Estimate each population contrast by the unweighted average across the scheduled blocks. The primary family comprises these three contrasts only. Report simple differences and four cell solve rates to interpret cancellation. Changing model, horizon or task after seeing the pilot requires a fresh independent qualification and pilot. Multiple primary tasks or controllers require a new multiplicity plan.

## Locked sizing rule

The inputs are 32 complete independent **external pilot** blocks, excluded from confirmation. Use the three normalized scores X = (T, D, I/2), each in [−1, 1]. A separate analyst computes only the largest of their three empirical **second moments** q for sizing. Sign flips leave this statistic unchanged. Squaring before averaging captures disagreement even if opposing effects cancel.

1. Set v = min(1, q + 2/32). The margin budgets the equivalent of two extra maximal disagreements in a small pilot. This is a planning judgment with no confidence-level interpretation.
2. Target maximum distance from the estimate to either confidence limit of 10 percentage points for T and D, 20 points for I. Set w = 0.10, a = v + w², λ = w / (a + 2w) and g = w/2 − (a/4) log(1 + 2w/a), using natural logs.
3. Request N = 32 × ceil(log(120) / (32g)) new blocks. Publish the pilot statistic, λ and N before confirmation. Stop at feasibility if N exceeds 512, the cost cap is infeasible, or any independent task, controller or data-integrity gate fails. A zero q alone establishes neither precision nor meaningful network use.
4. If qualified, collect exactly N new independent complete blocks with no interim efficacy checks or extensions. Report the intervals even when realized widths exceed the targets, flag the missed precision and keep the registered sample size. A confidence interval crossing zero is inconclusive about direction. Neither exclusion of zero nor achievement of target width guarantees practical importance.

| Pilot q | Requested N | Full games including pilot | Sizing decision |
|---:|---:|---:|---|
| 0 | 192 | 896 | Within cap |
| 0.125 | 320 | 1,408 | Within cap |
| 0.25 | 448 | 1,920 | Within cap |
| 0.50 | 704 | 2,944 | Stop |
| 1 | 1,120 | 4,608 | Stop |

The 512-block confirmation ceiling limits the pilot and confirmation together to 2,176 full games. With 14 actors and a hypothetical 24 rounds at one decision per actor-round, that is up to 731,136 decision slots. At one decision per second aggregate, using every slot takes 8.46 days before retries, additional arms or setup. Measure sustained inference throughput and per-game cost on the qualified configuration first. The ceiling is a project budget choice. For comparison, changing the design to target ±5 points for T and D, ±10 for I, gives 1,472 confirmation blocks at q = 0.25 by the same rule.

## Finite-sample inference

For each normalized contrast and candidate mean m in [−1, 1], form both products over the N confirmation blocks.

    K+(m) = product of [1 + λ(Xᵢ − m)]
    K−(m) = product of [1 − λ(Xᵢ − m)]

Retain m if both products are at most 120. The endpoints are monotone inversions in log space, rounded outwards. Multiply the interaction estimate and both its limits by two. Report all results in percentage points.

**Coverage.** Assume independent identically distributed blocks from a frozen population, with the entire pilot independent of confirmation. In particular, an adaptive controller with memory across blocks or a changing model backend compromises this design. Conditional on the pilot, λ and N are fixed and 0 < λ < 1/2. At the true mean, each factor is nonnegative with mean one. Independence gives each product expectation one. Markov's inequality bounds the probability of a product exceeding 120 by 1/120. A union bound over two directions and three contrasts gives at least 95% simultaneous coverage even with perfectly correlated contrasts or tied data. This argument applies to complete planned data. Selective loss of games can compromise coverage conditional on successful collection.

**Why this sizing rule works.** At distance w from the sample mean, the relevant product uses factors 1 + t where t = λ(w ± (Xᵢ − mean X)). Their average t is λw, and their average t² is λ² times the sum of w² and the empirical variance with divisor N. Since t ≥ −2λ,

    log(1+t) = t − t² ∫₀¹ u/(1+ut) du
             ≥ t − t² [−log(1−2λ) − 2λ] / (4λ²).

If each confirmation variance is at most v, average log growth is at least λw − a[−log(1−2λ) − 2λ]/4. The chosen λ maximizes this lower bound, giving g. N therefore suffices for the target radii under that variance condition, with the support boundary shortening intervals when applicable. The coverage argument still holds if v is underestimated. The precision target can then fail.

The statistical basis is Waudby-Smith and Ramdas, [*Estimating means of bounded random variables by betting*](https://arxiv.org/abs/2010.09686). The authors' [reference implementation](https://github.com/wannabesmith/confseq/blob/main/src/confseq/betting.py) gives the two nonnegative products. Here the bet is a constant fixed by an external pilot. The specific precision bound, thresholds, cap and costs above are project choices or derivations.

## Missingness and incident handling

Preserve all scheduled rows and cell identities, including unstarted assignments. A valid policy failure remains part of the score. A missing primary score after recovery is unknown in [0, 1]. Use each contrast's coefficient signs to minimize and maximize its mean over every scheduled row. These are sharp marginal sample bounds without any assumption about why measurements are missing. They exclude sampling uncertainty. Do not recode losses as failures or replace blocks. Do not certify the three primary contrasts as a complete family if a primary score remains missing. An isolated secondary loss affects only analyses requiring it after an incident audit confirms no shared defect. A systemic defect invalidates all affected arms.

The interface accepts arrays of four outcomes per registered row. Supply `None` for missing values only to `missing_bounds(rows, planned_blocks=N)`. For complete inputs, call `design = plan(pilot)` then, if the cap and other gates pass, `analyze(confirmation, design)`. The caller must verify row identity, uniqueness, pilot separation, replay and completeness against a locked register. The functions check values and lengths, and cannot infer identities from four binary numbers.

## Synthetic feasibility test

Each of 20,000 trials per scenario draws a new pilot and, when within cap, an independent confirmation from the same known joint distribution over all 16 possible block outcomes. These simulation tests isolate the statistical rule. No vase or LLM outcomes enter them. The approved counts below ignore all additional behavioral, cost and integrity gates.

| Joint distribution | Approved / 20,000 | Median requested N | Missed simultaneous coverage | Missed precision | Nonzero effect excluded zero |
|---|---:|---:|---:|---:|---:|
| All four tied | 20,000 | 192 | 0 | 0 | — |
| 2% opposition, otherwise tied | 20,000 | 192 | 0 | 0 | — |
| 60% tied, otherwise independent fair | 20,000 | 320 | 2 | 0 | — |
| Independent fair | 15,733 | 480 | 26 | 0 | — |
| 30% opposition, otherwise tied | 12,844 | 512 | 17 | 153 | — |
| Always opposite families | 0 | 1,120 | — | — | — |
| Independent, T = +5 points | 15,760 | 480 | 32 | 0 | 1,737 (11.0%) |
| Independent, T = +10 points | 15,552 | 512 | 33 | 0 | 13,044 (83.9%) |
| Independent, T = +15 points | 15,222 | 512 | 18 | 0 | 15,209 (99.9%) |
| Independent, I = +20 points | 15,591 | 480 | 30 | 0 | 13,001 (83.4%) |

“Tied” draws 0000 or 1111 equally. “Opposition” draws 0011 or 1100 equally. Each null scenario has identical 50% marginal solve probability in all four cells. The independent effect scenarios move each cell probability symmetrically away from 50%, with values in [synthetic.json](synthetic.json). Column counts of missed coverage, missed precision and detections refer to approved studies. Missed coverage means at least one true effect outside its interval. Missed precision means at least one estimate-to-limit distance exceeding its target. The JSON also records false exclusions among truly zero effects and the median largest radius on the normalized scale.

The same marginal rates can generate very different costs. The 30% opposition case missed precision in 153 of 12,844 approved studies. The +10 point topology case detected the effect in only 65.2% of all attempts including stops. Monte Carlo standard errors for conditional rates in this table are under 0.45 percentage points. Conservative intervals trade efficiency for distribution-free coverage. No scenario estimates the variance or attainable effect of a real controller.

From the repository root with the locked environment active, reproduce via

```sh
python -m feasibility.precision > /tmp/v31-synthetic.json
diff -u results/v3.1/precision/synthetic.json /tmp/v31-synthetic.json
python -m pytest -q tests/test_v31_precision.py
```
