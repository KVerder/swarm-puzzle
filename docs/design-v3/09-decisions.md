# 09 · Decisions, sources and limits

## 1. Decision register

| Design concern | Chosen intervention | Consequence and follow-up |
|---|---|---|
| Is a win caused by shape or by additional links? | Compare two regular graph families at equal degree, then change degree in both. | Identifies two graph ensembles at two exact densities. Hubs, scale-free networks and nonlinear density effects remain outside this first comparison. |
| Does the puzzle require social exchange? | Keep a public vase and privately held loose pieces. A fully informed team can solve through individual placements. | A network can help or hinder discovery and allocation. No rule rewards sending packets or forces dependence. A later task can create explicit complementary expertise. |
| Can another player work while receiving help? | Separate the optional unicast packet and work slots. Only the sender spends work on a transfer. | Delivery and a recipient's different action can coincide. A packet can accompany placement. The cost model permits more simultaneous activity than a single-command interface. |
| Can players sort similar pieces? | Give a loose shard or connected group to a neighbour. Join only true mating faces. | Strategic pooling is possible without mistaking a visual pile for a physical connection. Voluntary teams can coordinate in text. |
| Should exclusive collaboration remain? | Omit leases and exclusive bilateral modes in the primary protocol. Preserve direct contact with every permitted neighbour. | No accepted agreement disables normal work. A study of commitment could add explicit start, expiry, release and symmetric notifications. |
| What does an empty bench imply? | Idle, event-driven standby and permitted contact remain possible. | A team can stop voluntarily. Choosing to wait is an observed outcome. It cannot be treated as a service failure. |
| Does additional degree grant more sending capacity? | Cap every sender at one peer packet per round. A separate transfer can address another neighbour. | The number of direct choices and possible incoming events changes. Per-player outgoing packet capacity is fixed. Broadcast is a separate intervention. |
| Could a heuristic solve on the model's behalf? | Supply raw measurements and exact personal evidence. Expose no recommended move, worksheet ranking or preselected target. | A strong scripted heuristic remains valuable as a control. This change requires fresh model qualification. |
| What is the meaning of speed? | One unit for every work action, a common horizon and separate host telemetry. | A placement and a delivery each cost one action. No inference speed advantage enters the scientific score. Motion-based robot performance requires a separate clock model. |
| How can learning be separated from topology? | Independent game contexts, exact reset and one optional private reminder within each game. | Measures fresh-fracture behaviour. No previous face ID or successful plan can leak into the next trial. |
| Can dense traffic remove important evidence? | Common input budget, immediate delivery bound, compact actor evidence, voluntary paging and lossless archives. | Current facts survive without hidden truncation. Agent effort to manage attention is still part of the task. |
| How can a null result be useful? | Verify opportunity, interaction, policy capability, precision and uncertainty separately. | A well-bounded small effect, weak policy, unused channel and an inconclusive study have different meanings. |

## 2. Interpretation checklist

**A positive topology contrast** supports better average round-36 progress for the tested random regular ensemble than for the tested lattice ensemble, at the two degrees and under this specified channel and controller. It does not establish that rewiring a particular graph improves it, or that an individual graph statistic is the mechanism.

**A positive density contrast** supports better average progress at six than at four neighbours in these two families with this outgoing capacity. Receiving more information, having a wider choice of helpers, changing the visible menu and incurring more conflicts are all possible parts of that effect. A laboratory extension could hold the number of visible recipients fixed with randomized routing. That would be a different intervention.

**A large interaction** makes both simple degree contrasts essential. Opposing effects can cancel in a main-effect average. Examine the paired distributions, degree-specific uncertainty and completion probability together.

**No credible difference** requires a report of how precisely effects were bounded, whether the task had a floor or ceiling, whether agents used the edges and whether the policy passed all earlier independent capability checks. A large p value alone cannot establish that teams work equally well.

**An invalid or underpowered experiment** should report the failed assumption, original denominator, last verified evidence and what comparison remains descriptive. Never infer poor collaboration from absent opportunities, rejected transport, a hidden prompt overflow or a non-qualifying model.

## 3. Sources consulted for this design

The sources support methods and tradeoffs. The numerical thresholds, geometry model, action prices and chosen treatment levels are project-specific hypotheses and engineering choices. They require prospective checks.

### Networks and experimental design

* Allen Downey, [Think Complexity, second edition, chapter on small-world graphs](https://github.com/AllenDowney/ThinkComplexity2/blob/master/book/book.tex#L1970-L2066), explains the ring construction, clustering and path length. The present study uses exact degree matching, with no assumption that a random graph has a particular ordering of those statistics.
* OpenIntro, [Introduction to Modern Statistics, study design](https://github.com/OpenIntroStat/ims/blob/main/data-design.qmd#L608-L645) and [paired inference](https://github.com/OpenIntroStat/ims/blob/main/inference-paired-means.qmd), motivates shared nuisance conditions and inference on within-block differences. This study replays every treatment on the same independently generated starting block.
* The R statistical manuals on [multiple comparisons](https://github.com/wch/r-source/blob/trunk/src/library/stats/man/p.adjust.Rd), [power of t tests](https://github.com/wch/r-source/blob/trunk/src/library/stats/man/power.t.test.Rd) and [the noncentral t distribution](https://github.com/wch/r-source/blob/trunk/src/library/stats/man/TDist.Rd) inform the family-wise correction, two-tail calculation and sensitivity analysis. Bonferroni was chosen for matching easily described simultaneous intervals and three prespecified tests. It sacrifices some power.
* The [CGAL exact kernel manual](https://github.com/CGAL/cgal/blob/main/Kernel_23/doc/Kernel_23/CGAL/Exact_predicates_exact_constructions_kernel.h) describes the distinction between exact predicates and exact constructions. Its presence does not establish that a particular mesh or clipping pipeline passes the required certification.

### Agent evaluation and parallelism

* Farama Foundation, [PettingZoo parallel API](https://github.com/Farama-Foundation/PettingZoo/blob/master/docs/api/parallel.md), describes simultaneous actions and observations. The frozen-round barrier borrows this principle. Transfer, contention and wake semantics are explicitly specified here.
* Google, [ADK evaluation](https://github.com/google/adk-docs/blob/main/docs/evaluate/index.md), distinguishes evaluation of final outcomes and trajectories. The planned study measures placements and separately records whether useful choices were available and attempted.
* UK AI Security Institute, [Inspect scoring policy](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/docs/scoring-policy.qmd) and [metrics](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/docs/metrics.qmd), distinguishes policy failures from measurement failures and addresses dependent samples. Here the block is the independent sampling unit.
* Ollama, [structured outputs](https://github.com/ollama/ollama/blob/main/docs/capabilities/structured-outputs.mdx) and [context length](https://github.com/ollama/ollama/blob/main/docs/context-length.mdx), informs the common vocabulary, observation budget and server-side preflight. Test the actual pinned backend and tokenizer. A syntactically valid reply does not certify decision quality or complete input.
* Hugging Face, [Building good agents](https://github.com/huggingface/smolagents/blob/main/docs/source/en/tutorials/building_good_agents.md), supports minimizing unnecessary model calls and keeping action semantics legible. The one-call envelope is a deliberate compromise between independent communication and service cost.

### Reproducibility

* [The Turing Way, overview of reproducible research](https://github.com/alan-turing-institute/the-turing-way/blob/main/book/website/reproducible-research/overview.md), informs the separation of reproducible data processing, fresh model calls and independent replication.
* [JSON Canonicalization Scheme](https://github.com/cyberphone/json-canonicalization/blob/master/README.md), corresponding to RFC 8785, informs the commitment of structured values. Additionally keep raw presentation and request bytes. A canonical representation can erase distinctions a decoder sees.

These documentation links refer to living resources consulted for this design on 15 December 2026. Before collection, pin software, data and normative specification versions in the actual release manifest. The studies below provide additional research context. Direct publisher access was unavailable during drafting, so no reported effect size, direction or population claim from them enters the protocol.

* David Lazer and Allan Friedman, [The Network Structure of Exploration and Exploitation](https://doi.org/10.2189/asqu.52.4.667), Administrative Science Quarterly, 2007.
* Winter Mason and Duncan J. Watts, [Collaborative learning in networks](https://doi.org/10.1073/pnas.1110069108), Proceedings of the National Academy of Sciences, 2012.

## 4. Changes and publication

For every material change record a dated decision, prior and new specification digests, justification, data already seen, affected estimands, required retests and a new assignment version. The custodian records the release and a second reviewer verifies the evidence before confirmation. A publication should include the failed pilots and controller selection pathway in addition to a successful result. Redact secrets and respect model and asset licences.

**Before implementation** the artifact is this design. **Before live data** require verified engineering, a model release and locked evaluation sets. **Before confirmation** require the independent pilot, precision and operational checks, and a time-stamped lock. **Before a scientific claim** require auditable coverage of the original register, the registered analysis and the actual limitations. None of those later steps can be inferred from approval of the design.
