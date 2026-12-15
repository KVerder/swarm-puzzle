# How large should the network study be?

[Analysis](../../swarm/v3/analysis.py) · [Power calculations](../../swarm/v3/power.py) · [Synthetic results](../../results/v3.1/power/synthetic.json) · [Tests](../../tests/test_v3_analysis.py)

**Use the robust profile if detecting all three effects is essential and the correlation of outcomes on the same vase is unknown.** It needs 9,984 new confirmation fractures. If that expense is prohibitive, the fine profile needs 2,688 and offers a weaker guarantee. Its 80% power floor is per contrast and depends on an explicit variance assumption. Both require a separate 32-fracture pilot. The existing 192–512-block rule addresses a coarser precision question.

These are prospective design options. Freeze one in the protocol before any confirmation games. The numerical examples are synthetic. No real games or model observations enter this calculation.

## What would count as evidence?

Use fourteen independent seats with one pinned controller in a fresh game on a 45-piece fracture, three anchors and three loose pieces per seat. In the primary logical task, a win requires all 42 loose pieces attached by round 24. Apply each of the four graph assignments to **the same fracture and starting conditions**, with independent contexts and randomized game order. One fresh block is one sampling unit. Four outcomes on that block are repeated measurements. Pilot and confirmation samples are independent. The physical deadline experiment, if run, must have its own frozen clock and register.

| Label | Family | Neighbours | Undirected edges | Density |
|---|---|---:|---:|---:|
| M4 | Two modules | 4 | 28 | 4/13 |
| M6 | Two modules | 6 | 42 | 6/13 |
| R4 | Connected random regular | 4 | 28 | 4/13 |
| R6 | Connected random regular | 6 | 42 | 6/13 |

For the four binary indicators in a block, define

* T = ((R4 − M4) + (R6 − M6)) / 2. Does topology change completion probability on average over the two degrees?
* D = ((M6 − M4) + (R6 − R4)) / 2. Does density change completion probability on average over the two graph families?
* I = (R6 − R4) − (M6 − M4). Does increasing degree have a different effect on the two families?

Test each zero-mean null in both directions. Use the three **simultaneous 95% intervals** defined below. Reject only when an interval excludes zero. Report all three estimates, intervals, four cell rates and simple differences so an interaction cannot hide behind a small average. Estimates are on the probability scale. Multiply by 100 to report percentage points. A narrow interval entirely inside a prespecified negligible region can support practical equivalence. An interval crossing zero alone leaves direction unresolved.

Choose 5 percentage points in either direction for T and D and 10 points for I as the smallest effects to power for. For example, 5 points is one additional completed vase per 20 attempts. These are design judgments. The power calculations concern detecting a nonzero effect when the truth is at least this far from zero. They give no guarantee that the lower limit will itself exceed the target magnitude.

The [graph generators](../../results/v3.1/networks/README.md) define the population being compared. The density contrast changes ensembles at fixed team size, with fixed packet capacity per seat. It can change the choice of recipients, incoming load and ability to transfer materials. The estimands apply to this controller, vase, clock and regime. Communication and transfer counts are outcomes. Adjusting the primary contrasts for them could remove part of the effect.

Secondary outcomes are descriptive. In a complete register the report applies the same within-fracture contrasts to progress, restricted time unsolved, action counts and available timing diagnostics. It gives the paired standard errors without testing additional hypotheses. Restricted time equals the solve time on success and the common deadline otherwise, including early quiescence. Elapsed time ends at the actual stop. The observed completion curve records each jump as [time, cumulative number of solves]. Divide by the cell's verified games, including failures. Completion at the deadline and failure contribute the same restricted time but different success indicators.

## Registration, stopping and cost

After [qualification](04-next-study.md), collect a separate 32-block pilot of 128 full games with the exact intended settings. Require all four verified outcomes per pilot block and a pooled solve fraction in [0.15, 0.85]. Also check controller competence, actual interaction, replay integrity, sustained throughput and funding. The statistical eligibility flag checks only the data-dependent sizing and solve-rate gates. No authorization to run a study follows from it alone.

| Profile | New confirmation blocks | Games including pilot | Maximum decision slots at 14 × 24 | Days at 1 decision/s |
|---|---:|---:|---:|---:|
| coarse | 192–512 | 896–2,176 | 301,056–731,136 | 3.48–8.46 |
| fine | 2,688 | 10,880 | 3,655,680 | 42.31 |
| robust | 9,984 | 40,064 | 13,461,504 | 155.80 |

The cost table excludes engineering, solo, controls, physical timing, warm-up, recovery and infrastructure. It assumes every seat acts on every round, with one decision per seat-round. An actual game can finish early or have sleeping players. For planning, divide the slots by measured end-to-end decisions per second across all workers, then add measured overheads. Do not infer speed from short station prompts. When the budget is inadequate, report a feasibility study or specify and justify a different scientific target before collecting data.

* **coarse** retains the [locked pilot rule](../../results/v3.1/precision/README.md). The largest empirical second moment of T, D and I/2 in 32 pilot blocks determines a fixed confirmation size and stake. Requests above 512 blocks stop. The precision targets are radii of 10, 10 and 20 points. There is no 80% guarantee for small effects.
* **fine** fixes N = 2,688 and λ = 0.10. The power floor is 80.34% **for each target contrast whose normalized block variance is at most 0.25**. Independent binary outcomes in the four cells satisfy that bound. So do some forms of shared difficulty. Arbitrary within-fracture dependence can violate it. A 32-block pilot cannot certify this assumption. Even when every contrast meets the variance bound, the analytical lower bound for detecting all three is only 41.04%.
* **robust** fixes N = 9,984 and λ = 0.03. The individual power floor is 81.47%. The joint floor for detecting every effect at or beyond its target is 81.02%, allowing arbitrary dependence within a fracture. This is a sufficient sample size under a conservative finite-sample bound. Smaller designs can perform well in particular populations.

Use fresh, independent blocks from a fixed distribution. Do not carry state between games. Never extend a study based on observed signs, incomplete significance or a disappointing width. Do not analyze the three profiles on the same data and publish the most favourable. A second primary clock, model, deadline or endpoint needs a new multiplicity plan. The fine and robust profiles also report whether observed interval radii met 5, 5 and 10 points. This descriptive width check is distinct from power.

A valid unsuccessful attempt is a zero. An unverified or lost game remains unknown in [0,1]. If any primary game is missing, preserve all scheduled identities, publish the sharp per-contrast sample bounds and withhold complete-data estimates and intervals. No replacements. Observed means of secondary metrics describe available records only. The statistical guarantees are prospective under complete observation. Outcome-dependent losses can invalidate inference even when considering only studies that survived. The runner must check provenance and registered assignments before calling the analysis module.

**Budget for reliable recovery.** In a simple independent-loss model with per-decision probability p of an irrecoverable response, the chance of a complete register over L calls is (1 − p)^L. At the robust maximum L = 13,461,504 including the pilot, even p = 10⁻⁷ leaves only a 26% chance of a complete register. Achieving 95% at this load requires p ≤ 3.81 × 10⁻⁹. This is a sensitivity calculation. Real outages may be correlated, and a clean pilot cannot establish reliability at this scale. Before funding the full run, demonstrate recovery after ambiguous dispatches with an idempotent service retaining responses by request ID, or explicitly accept the risk that only missing-outcome bounds can be reported.

## Why the guarantees hold

Normalize the three variables to X = T, D or I/2 in [−1,1]. For a candidate normalized mean m the two products over N independent confirmation blocks are

    K±(m) = ∏ [1 ± λ (Xᵢ − m)].

Keep m when both products are at most 120. At the true mean each factor is positive and has expectation one. Conditional on the independent pilot, λ and N are fixed. The product also has expectation one, so Markov's inequality bounds the probability of exceeding 120 by 1/120. The six tails together cost at most 6/120 = 0.05 by the union bound. Rescale I by two. This coverage proof applies even when a variance assumption used for **power** fails.

For power let Y be X with its sign oriented toward the true effect and μ = E[Y] ≥ δ = 0.05. Sign orientation is only for the proof. Both directions are always tested. The correct interval excludes zero if ∏(1 + λYᵢ) > 120. Take η = 0.6 and let

    c = (1 − λ)^(−η) − 1 − ηλ.
    q = E[Y²].
    F(q) = exp(η (log 120 + 0.0000001)) × (1 − ηλδ + c q)^N.

The numerical cushion allows for outward rounding during interval inversion. For every y in [−1,1],

    (1 + λy)^(−η) ≤ 1 − ηλy + c y².

Indeed, the second derivative of the left side is positive and decreasing. In Taylor's integral remainder at zero, the coefficient of y² is the integral of that derivative at ty weighted by (1 − t) from 0 to 1. The largest coefficient occurs at y = −1, giving c. Alternatively check the five possible normalized values directly. Apply Markov's inequality to the product raised to −η. By independence, the probability of missing the true direction is bounded by

    exp(η (log 120 + 0.0000001)) × (1 − ηλμ + c q)^N ≤ F(q).

For **fine** use q ≤ 0.25 + μ² in the expression **before** replacing μ by δ. The quantity 1 − ηλμ + c (0.25 + μ²) is decreasing up to μ = 1 because 2c < ηλ. Its maximum is at δ, giving miss probability at most F(0.25 + δ²) = 0.19651 rounded up. Three times that bound controls the joint miss probability when the variance assumption holds for all three.

For **robust** each q ≤ 1. Moreover, if s is the number of solved cells in a fracture, orthogonality of the three coefficient vectors gives

    T² + D² + (I/2)² = s − s²/4 ≤ 1.

Thus the three second moments sum to at most one. F is convex and increasing on [0,1], so F(q) ≤ (1 − q) F(0) + q F(1). A union bound then gives joint miss probability at most F(1) + 2 F(0) < 0.18971. This argument only uses independence **between** blocks. All guarantees assume an unchanged sampling distribution and the declared complete primary family.

## Synthetic checks

The [simulation](../../swarm/v3/power.py) samples entire four-cell outcome patterns. Each scenario has 20,000 synthetic pilot draws. Each eligible profile then draws a fresh independent confirmation. The table counts the fraction of eligible confirmations excluding zero in the true direction on **all nonzero contrasts**. Single-effect scenarios have one nonzero contrast. No actual puzzle, controller decisions or outcomes enter the calculation.

| Scenario | Coarse | Fine | Robust |
|---|---:|---:|---:|
| Independent T = +5 points | 1,798 / 15,754 | 19,608 / 20,000 | 20,000 / 20,000 |
| Independent D = +5 points | 1,781 / 15,781 | 19,589 / 20,000 | 20,000 / 20,000 |
| Independent I = +10 points | 1,695 / 15,672 | 19,582 / 20,000 | 20,000 / 20,000 |
| Independent +5, +5, +10 points | 19 / 15,629 | 18,804 / 20,000 | 20,000 / 20,000 |
| Same three effects with 50% tied blocks | 36 / 19,998 | 19,999 / 20,000 | 20,000 / 20,000 |
| T = +5 with 40% opposite families | 330 / 4,015 | 16,816 / 20,000 | 20,000 / 20,000 |
| T = +5 with 100% opposite families | No eligible pilot | 3,514 / 20,000 | 19,461 / 20,000 |

Independent single-effect scenarios move probabilities symmetrically around 0.5. In the joint independent case the probabilities are (0.475, 0.475, 0.475, 0.575). The shared case mixes equally weighted all-win and all-loss blocks with independent games of twice those deviations from 0.5. Opposite-family blocks have pattern 0011 or 1100. The balance favours 0011 by five points of overall probability. Remaining blocks are all tied. The two opposition scenarios therefore have exactly the same four marginal probabilities as independent T = +5, yet the power of fine changes dramatically.

Under the independent global null, any false exclusion occurred in 30/15,637 eligible coarse, 96/20,000 fine and 6/20,000 robust studies. Zero of 20,000 observed misses in some runs does not imply perfect power. The largest Monte Carlo standard error in the displayed power rates is below 0.8 percentage points. The [full counts](../../results/v3.1/power/synthetic.json) include miss rates for simultaneous interval coverage, true-null false positives, pilot approvals and individual detections. Simulated rates condition only on statistical admissibility. The design cannot predict the probability that a real controller qualifies.

Reproduce in the locked environment from the project root.

```sh
python -m swarm.v3.power > /tmp/swarm-v3-synthetic.json
cmp /tmp/swarm-v3-synthetic.json results/v3.1/power/synthetic.json
python -m pytest -q tests/test_v3_analysis.py
```

## Method references

[OpenIntro's paired-data chapter](https://github.com/OpenIntroStat/ims/blob/main/inference-paired-means.qmd) describes why the paired difference is the unit of analysis. [Waudby-Smith and Ramdas](https://arxiv.org/abs/2010.09686) and the authors' [reference implementation](https://github.com/wannabesmith/confseq/blob/main/src/confseq/betting.py) describe two-sided betting for bounded means. The [R multiple-testing manual](https://github.com/wch/r-source/blob/trunk/src/library/stats/man/p.adjust.Rd) discusses family-wise control and the cost of Bonferroni relative to stepwise adjustments. We use a simple union bound for matching simultaneous intervals. The stakes, sample sizes and power derivation above are specific to this experiment.
