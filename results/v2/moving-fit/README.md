# Ten-agent matched assembly study

**Neither group completed its final vase.** The strategy group made no physical move in iteration 10. The no-memory group lifted, turned and returned a piece for one visual inspection. Neither group attempted an exact snap. The 0.700 and 1.127 simulated seconds in their final logs are observation times at the compute cutoff. Both solve times are undefined.

| Ten matched iterations per group | Strategy memory | No previous memory |
| --- | ---: | ---: |
| Decisions | 429 | 444 |
| Completed numerical inspections | 1 | 1 |
| Comparison requests delivered | 148 | 142 |
| Unique requests later shown in a recipient prompt | 114 | 105 |
| Recipient decisions with a comparison request visible | 213 | 251 |
| Replies selecting acceptance / completed helper readings | 0 / 0 | 1 / 0 |
| Snap attempts / wrong snaps | 0 / 0 | 0 / 0 |
| Final loose pieces placed | 0 of 27 | 0 of 27 |
| Final-trial model tokens | 339,723 | 356,709 |
| Model tokens across all ten iterations | 1,025,228 | 1,031,597 |
| Final compute including strategy planning and reflection | 207.118 s | 214.499 s |

The full measured batch, including both original final renders, took **1,486.970 seconds (24 min 47 s)**. The live decision windows were 32 real seconds for each practice iteration and 180 for each final. In-flight decisions and accepted operations finished. There was no simulated-time cap and no cumulative token budget. All iterations stayed within ten minutes of compute. Only the tenth solve is ranked. The two groups ran in fixed order on the same ten distinct, previously generated Voronoi fractures, geometry, graph and reset seed. Every model saw the final-score rule and its iteration number. The 400 planning and reflection packets record precisely which text was carried forward.

[Final strategy video](strategy-trial-10.mp4) · [Final no-memory video](no-memory-trial-10.mp4) · [Video gallery](index.html) · [20 scores with per-phase and cumulative token counts](scores.csv) · [Strategy timing plot](strategy-times.png) · [No-memory timing plot](no-memory-times.png)

## What the checks establish

- Ten simultaneous 8,192-token contexts ran on a 10 GiB RTX 3080 with approximately 30 GiB system RAM. The Q8 attention-cache configuration offloaded 27/33 layers. The puzzle agents used a 7,248,023,552-parameter Mistral model with Q4_K_M weights. The ten-node ring has ten undirected edges and density 0.2222. The model service had isolated PID and mount namespaces, no tools and cloud disabled. Its model weights were readable; the project and a private answer file were invisible. [Capacity measurements](capacity.json) · [Model digest](model.json) · [Live isolation check](isolation.json)
- The visual inspection reaches the piece, lifts and tilts it at the bench toward the nominated target, takes the noisy reading and returns it. Across all **24,406** held-to-vase pairs at reset the inspection cost at most **35.22%** of the equivalent snap cost. The separate scripted controller solved the final fracture in **38.489 simulated seconds**. It made 248 inspections and 55 snaps. All 28 wrong attempts restored the starting pose, and every affected piece was subsequently placed. The scripted wrong-snap fraction was 28/55. The Mistral fraction has zero attempts as its denominator. [Reset cost test](reset-costs.json) · [Motion, recovery and accounting audit](assembly-audit.json) · [Scripted control video](scripted-motion-check.mp4)
- All 20 scored histories replayed to their recorded states, including the matched reset, actor-authored choices, recipients, locks and terminal poses. All 20 older three-agent histories also replayed during the migration. Verification includes reconstruction of solve time, logged work and tokens from the original packets. The raw archive includes all decisions, requests, results, messages and strategies. Private assets and the sibling files are excluded. [Replay audit](paired-replay.json) · [Model prompt audit](prompt-audit.json) · [Raw archive](trial-logs.tar.gz)
- The strategy group's final generated 92 duplicate-request errors. On no-memory fracture 6, a helper selected an existing incoming request number but supplied the identical shown face as its target. Subsequent code adds an outgoing request ledger, treats repeated sends as reminders, and limits each open request's target field to independently choosable faces on other available pieces. The original study also limited each strategy response to 65 generated tokens. Every one of the 400 summaries hit that limit. Future runs use natural-ending summaries. These follow-up changes were checked separately and did not alter the scored histories. [Unscored summary check](natural-summary-check.json.gz) · [Architecture review and migration plan](../../../docs/ARCHITECTURE_REVIEW.md)

Ten unscored reflections on archived final-trial feedback all ended naturally in the revised mode, generating 83–143 tokens each. Ten separate, simultaneous Mistral decisions on revised recipient observations (one from each no-memory fracture, including the original self-edge error) chose nine outgoing requests and one message. No helper accepted. These probes verify that invalid self-targets can be excluded and summaries can finish. They do not establish a behavioural improvement in joint assembly. [Revised recipient packets and replies](request-revision-probe.json.gz)

**Reading the historical replays.** The 32-second practice allowance starts when agents can submit their first decisions at puzzle time zero. Planning and reflection use real compute. The final no-memory inspection reaches for shard 0, lifts it 2.5 cm and returns it, with the lift starting about 20 seconds into the 30-second video. Both model groups placed zero loose pieces. All 20 individual skill files can now be read as Markdown transcriptions of the original logs. [Archived skills](archived-skills/README.md)
