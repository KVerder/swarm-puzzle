# The vase network experiment

> **Historical proposal.** [V3.1](../design-v3.1/README.md) supersedes the proposed primary outcome, graph treatments, information design, deadline, pilot and precision plan. Consult the [revised study](../design-v3.1/04-next-study.md) before using the remaining mechanics.

**V3 design, revision 1 • 15 December 2026 • Pre-implementation specification**

**Question.** Give a team the same broken vase, the same evidence and the same number of chances to work. How much does it assemble when we change who can cooperate with whom? Does increasing the number of neighbours help more in some networks than others?

**Decision.** Compare two graph families at two exact densities in a randomized, paired experiment. In the main condition every edge permits both information exchange and transfer of physical work. Each agent can work and communicate in the same round. The vase is a public workspace, so even silent agents can coordinate indirectly. The outcome is the fraction of loose pieces correctly attached by round 36.

This document specifies a future protocol. It makes no claim that it is implemented, preregistered externally, qualified, powered on measured variances or already producing results. No V2 file is a normative dependency. The earlier observations motivated the design, including cases of apparently forced seam checks, premature sleep, sensitivity to inventory order and growth of old messages. They supply no estimates for this experiment.

## Reading map

| Chapter | Decision it settles |
|---|---|
| [1. Study protocol](01-study.md) | Intervention, graph sampling, blocking, concealment, randomness and threats to interpretation |
| [2. Puzzle and evidence](02-puzzle.md) | What constitutes a piece, correct fit, valid group and solvable game |
| [3. Simultaneous play](03-rounds.md) | Legal actions, simultaneous decisions, requests, collisions, wake-ups and end conditions |
| [4. Agent interface](04-agent.md) | Exact instructions, observations, order controls, memory, output validation and inference |
| [5. Analysis plan](05-analysis.md) | Estimands, power, intervals, missing outcomes, diagnostics and worked examples |
| [6. Evidence and replay](06-evidence.md) | Identities, persistence, crash recovery, verification, provenance and operational measurements |
| [7. Software design](07-software.md) | Component boundaries, input and output types, execution paths, interfaces and migration |
| [8. Validation and operations](08-validation.md) | Qualification games, adversarial tests, pilot, stop rules, resource budget and launch sequence |
| [9. Decisions and sources](09-decisions.md) | Rationale, alternatives, literature, limitations and change control |

## Design at a glance

| Dimension | Locked choice |
|---|---|
| Team | 14 independent instances of the same pinned policy, private state, no cross-game memory |
| Task | One vase fractured into 45 shards, 3 fixed anchors, 3 loose pieces per agent |
| Network | Static, simple, undirected, connected, degree 4 or 6 everywhere |
| Shape | Circular lattice or a sampled regular graph outside that lattice's isomorphism class |
| Access | Full cooperation, text messages only, or a single blinded silent baseline |
| Opportunity | 36 simultaneous rounds, at most one action and one outgoing packet per player per round |
| Primary outcome | Number of distinct initially loose pieces attached through round 36 divided by 42 |
| Independent replicate | One fresh fracture and all its paired starting conditions, played in 9 games |
| Plan | 12 disjoint pilot blocks, then 96 new confirmation blocks if all gates pass |
| Inference | Three prespecified two-sided contrasts in the full condition with family-wise error control |
| Operational limit | 504 logical decisions per game, no score dependence on wall time, token speed or rendering |
| Main model candidate | A frozen local Mistral 7B Instruct build, admitted only after qualification |

## Why the mechanics matter

A player who has just placed its last piece may ask a neighbour for another, relay a clue, idle for a turn or sleep. If a neighbour transfers a group, the recipient can finish any independent work already chosen in that round. Two actors attaching at different faces can both score. A text packet can accompany either action. Voluntary grouping, redistribution and division of labour are available without a global plan, a prescribed role or an exclusive partnership.

There are two prices for this control. All actions have unit duration, so results describe **progress per parallel opportunity**. They do not estimate robotic motion times. Each player has one outgoing communication slot, so density changes reach and choice, while per-player sending capacity stays fixed. Replication with motion costs or broadcast capacity belongs to a separate study.

### One possible sequence

Consider three players in a 14-person game. A and C can each contact B. A has already placed its last group. B holds two compatible pieces in separate groups and a third loose piece. C has a different piece ready for placement. Assume no other player scores in these rounds. The numbers illustrate the rules, without predicting a typical strategy.

| Round | A | B | C | Newly scored |
|---|---|---|---|---:|
| 7 | Requests any piece from B and chooses standby | Joins the two pieces | Places a separate piece | 1 |
| 8 | Sleeps | Gives the joined group to A and sends a clue to C | Inspects a new pair | 0 |
| 9 | Wakes and attaches the two-piece group | Tests another piece unsuccessfully | Attaches a piece on a different target | 3 |

After three rounds, four new loose pieces count toward the shared goal. B's help has value even though none of these four pieces was placed by B. The experiment never assigns extra points for that help. Whether the same team would progress faster with different links is measured across matched games.

## Authority and handoff

The nine chapters form one specification. Chapters 1 and 5 govern assignment and inference, 2 and 3 govern state transitions, 4 governs the policy boundary, 6 governs evidence, 7 governs delivery interfaces, and 8 governs release. Any inconsistency that can change a decision or outcome blocks data collection until resolved in a versioned amendment. Examples illustrate rules and never override them.

The next engineering milestone is an offline reference engine with independently checked tiny games. A live model enters only after the engine, observation boundaries and replay agree. The final release record must include the frozen study manifest, evidence of every gate and a precommitted analysis. A valid conclusion can be that this policy does not use its network, that the comparison is underpowered, or that the experiment could not complete.
