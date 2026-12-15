# V3.1 · Does the network help a team finish the vase?

**Implementation update.** The [full harness](run.md) now runs both clocks. See [harness review and controls](../../results/v3.1/review/README.md), [model admission](model.md) and the [confirmation design](power.md). The feasibility study below and its PDF preserve the original reduced experiment.

**Decision, 15 December 2026.** Advance the virtual puzzle to full-harness development. Keep the model experiment on hold. A relay strategy substantially improved completion by the deadline on two fresh sets of fractures. The observed differences between network types were much smaller, and the local player failed basic tests of whether it uses measurements.

[Development plan](01-development.md) · [Frozen validation](02-validation.md) · [Further challenge](03-robustness.md) · [Next study and player brief](04-next-study.md) · [Reproduction and data](../../results/v3.1/README.md)

![Completion by round for the three content treatments and the numbers solving in each graph cell](validation.png)

## What changed after the first review

The earlier proposal used average progress at round 36. In the new development draw, the simple silent matcher with fine readings completed **48/48** vases by then. A team that stops one piece short also scores almost perfectly on progress. We changed the primary outcome to **every loose shard attached by round 24**. We retained progress, conflicts, time spent unsolved and the completion curve.

The deadline counts logical rounds. The [physical timing check](04-next-study.md#when-physical-movement-matters) uses elapsed simulated seconds and charges for actual movement.

The task still uses the repository's 3D vase. We generate 45 physical shards with approximate Voronoi clipping, fix three anchors, and deal three loose pieces to each of 14 seats. A true mating side can snap to its exposed counterpart. The script sees privately held sides, open public targets, measurements and personal failures. Other players can change the public frontier through simultaneous work. A silent game therefore still has indirect coordination.

To test the value of communicating, we gave each piece a fine survey record and filed it with another randomly chosen player. The owner starts with a coarse reading and can guess immediately. One authentic record may move one hop per sender per round, alongside work. A player with no pieces can relay. The scripts use local queues, visited labels and neighbours. They have no route oracle. They always send when they can. Whether a model would choose to do so is open.

Three design checks changed the protocol.

| Finding on development data | Consequence |
|---|---|
| The first coarse grid made silent solving effectively impossible. The basic policy attached only 3.92 pieces by round 24. | Reject that grid, preserve the negative result and require a viable silent strategy. |
| At the first finer setting an ambiguity-aware silent policy solved 25/48, close to the basic communicating policy's 103/192. | Use the same ambiguity-aware policy under both delivery conditions. Freeze a 0.15 natural-log grid for both measurements and never select on which graph wins. |
| A ring of 14 at degree six has very similar distances to a random regular graph. | Compare two regular modules linked by two edges with a uniform connected regular graph. Test degree four and six in both. The [3,072-graph audit](../../results/v3.1/networks/README.md) includes the ring and a larger team. |

## The held-out result

The validation card was committed at `afb6cf6` before the new simulations. **48 independent fractures** each had four matched graph cells. The treatment changes which packets reveal measurements. Identical routes continue through the earlier stop of each matched pair. The script's empty-payload control reproduced the silent work trace exactly. Those two controls are the same evidence.

| Record contents available to the owner | Solves by 18 | Solves by 24 | Solves by 36 | Mean pieces by 24 | Mean rounds unsolved up to 24 |
|---|---:|---:|---:|---:|---:|
| All deliveries | 39/192 | **142/192 (74.0%)** | 192/192 | 40.61 | 21.13 |
| Only records originating next door | 20/192 | 100/192 (52.1%) | 186/192 | 38.13 | 22.26 |
| No delivered measurements | 0/192 | **48/192 (25.0%)** | 172/192 | 34.48 | 23.60 |

The paired gain was **48.96 percentage points**. The predeclared one-sided 95% lower bound was **13.63 points** under the independent-block assumption. Of the 48 fracture-level differences, 31 were positive and 17 tied. An average 32.47 of 42 records arrived while their piece was still loose and before the last decision. All five feasibility gates passed. The gain fell to 10.42 points at round 36. The claim is about finishing within a budget.

The indirect-payload comparison added 21.88 points over direct-only access. This was a secondary mechanism check. The simpler matcher also benefited from intact delivery, with 69/192 solves versus 4/192 masked. Its silent performance was just 1/48. Strategy quality remains crucial. The first-displayed script solved 0/48. It lost 92.5% of claims to synchronized contention because all actors saw the same target order. This is a stress case and cannot stand in for uniform random play.

## Topology and density remain open questions

The four graphs hold team size, budget, pieces and sender capacity fixed. Degree four gives density 4/13 and degree six gives 6/13. Graph shape changes the joint distribution of routes and bottlenecks. No individual graph metric is isolated. At degree six the modular construction on 14 players has only one unlabelled shape.

| Graph with full records | Solves by 24 | Mean records delivered by 12 | Mean packet hops by 24 |
|---|---:|---:|---:|
| Modular, four neighbours | 33/48 | 28.81 | 177.60 |
| Modular, six neighbours | 35/48 | 30.44 | 164.44 |
| Random regular, four neighbours | 35/48 | 37.13 | 129.10 |
| Random regular, six neighbours | 39/48 | 41.69 | 86.58 |

Random minus modular and six minus four each averaged **+6.25 points**, with descriptive fracture-level standard errors of 4.85 and 4.37 points. The interaction was +4.17 points with a 7.85-point standard error. Ties occurred in 32, 33 and 34 of 48 blocks respectively. The graphs materially changed delivery. These data cannot establish a network ranking or a general law about density. Avoid treating the much larger content effect as a topology effect.

**Giving pieces has a cost.** In the complementary-tool stress test, a local script handed off 13.83 pieces per game on average. Recipients acted on every delivery round, including simultaneous giving. Moving and upgrading the readings solved 63/192, moving without upgrading solved 29/192, and keeping the original allocation solved 19/48. The tool helped conditional on moving, but blanket redistribution underperformed the stationary strategy by 6.77 points. Keep giving optional. Preserve passive receipt and parallel work.

## An independent attempt to break the result

Removing contacts smaller than 10 mm² in validation left just 4/48 silent solves, below the 15% screen. We froze a [separate challenge](03-robustness.md) at `519a871` and generated another 48 fresh fractures. We kept the matcher, graph construction, grid, deadline and thresholds unchanged. Each row shares these new 48 fractures.

| Challenge | Assisted solves | Silent solves | Paired gain | Screen |
|---|---:|---:|---:|---|
| Repeat the reference rules | 137/192 | 11/48 | +48.44 points | All gates passed |
| Randomly make half the send slots unavailable in expectation | 105/192 | 11/48 | +31.77 points | Lower bound −3.56 points crossed zero |
| Exclude contacts below 1 mm² | 125/192 | 7/48 | +50.52 points | Silent rate 14.6% |
| Exclude contacts below 10 mm² | 110/192 | 6/48 | +44.79 points | Silent rate 12.5% |

The reference result replicated. Lower participation weakened it. Both area cuts missed the silent gate, narrowly for 1 mm². Removing contacts changes opportunities, distractors and the public frontier as well as measurement precision. We cannot attribute the change to one shortcut. Keep all eligible contacts in the virtual study. A different minimum contact size or a physical robot study needs fresh calibration. None of these secondary checks replaces the original validation.

**Exploratory graph check.** In the fresh reference run the random-minus-modular difference was +5.2 points and the degree difference +11.5. The former fell to −1.0 and −2.1 points under the two area cuts. With half the send slots, increasing degree changed modular solves from 25 to 23 and random solves from 21 to 36, all out of 48. That 35.4-point interaction merits a separate test of bandwidth. We examined multiple scenarios after collection. It is a hypothesis for new data.

## Why the LLM trial is on hold

We ran **96 local, isolated model calls**, separate from the scripted games. The [first 80](../../results/v3.1/model/README.md) crossed evidence, row order and menu order in simplified stations, including repeats. With separate work and packet fields the small Qwen3 model got simultaneous snap and forward right on 8/8 presentations. It followed the first work option on every fit trial and the last packet option on every request trial. Neither station had a single evidence pair correct on both sides. All 16 identical-input repeats agreed.

In a [16-call follow-up](../../results/v3.1/interface/README.md) we removed the printed menu and used real development measurements in deliberately easy shortlists. The model forwarded to the named neighbour 16/16 times, matched the right face 5/16 times and tracked **0/8** evidence swaps correctly on both versions. All four concentrated inventory cases overflowed the 2,048-token context even with record handles. The draft opening observations fit. No full-game Mistral or Qwen network comparison was run.

Keep separate work and communication fields. Require evidence swaps, position reversals, unrehearsed solo solves and full-board context checks before model admission. The [proposed study](04-next-study.md) also requires a fresh external pilot. Under the [simulated precision plan](../../results/v3.1/precision/README.md), only 11% of approved synthetic confirmations detected an independent five-point topology effect. A ten-point effect reached 83.9% conditional detection in that scenario. Real-world discordance and cost are unknown. The previous 96-block proposal is retired.

## Scope and reproducibility

These are logical puzzle trajectories on approximate geometry and a reduced menu. No exact geometric certificate, unrestricted agent play, production crash-recovery guarantee, human coordination claim or calibrated robot motion is implied. All 144 fixture tables are now public diagnostics. Keep them outside future qualification, pilot and confirmation sets.

The [reproduction guide](../../results/v3.1/README.md) links all 6,336 audited rows, the separate exploratory screen, the local model replies, tests and the operational commands. The development, validation and challenge commits document the order of decisions within this repository. No external preregistration was performed.
