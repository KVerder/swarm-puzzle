# Matched Mistral trials with wall-clock stopping

Three agents used the local Ollama build of Mistral 7B on a three-node ring. Each condition ran on the same ten different fractures as the preceding pilot. Each trial started from its paired initial state with three anchors and 27 loose shards. Every agent wrote a strategy before and after every trial. Only the strategy group could read its own preceding post-trial summary. [Model identity and digest](../model.json) · [Experimental design and review](../../../docs/EXPERIMENT_REVIEW.md)

The 20 trials, planning, reflections and both original final renders took **1,529.04 wall seconds (25 min 29 s)**. Each trial admitted new decisions for 68 wall seconds and finished work already underway. The maximum turn count for an individual agent was 42. There was no simulated time limit. The annotated re-encodes, prompt probes and software feasibility controls are separate post-processing or diagnostic work.

| Across ten trials per condition | Strategy | No memory |
| --- | ---: | ---: |
| Model decisions | 822 | 805 |
| Completed individual fits | 264 | 312 |
| Distinct agent/pair readings, summed within trials | 42 | 38 |
| Measurements on true siblings | 0 | 0 |
| Comparison requests delivered / shown to recipient | 306 / 293 | 301 / 285 |
| Replies selecting accept / completed second opinions | 1 / 1 | 7 / 0 |
| Invalid or conflicting action calls | 251 | 192 |
| Snap attempts / placed shards | 0 / 0 | 0 / 0 |
| Solved trials | 0 | 0 |
| Median simulated seconds at stop | 2.75 | 2.975 |

The strategy helper returned 0.5729 on fracture 1. The requester then compared another target. All seven failed control acceptances were for request 9 on fracture 3. That ID was absent from the agent's list of incoming requests each time. Zero placement attempts leaves the Mistral snap error rate undefined. There is no measured solve time and no observed improvement in placements. The timing plots mark each wall-censored observation with a cross. [20 scores](scores.csv) · [Strategy timing](strategy-times.png) · [No-memory timing](no-memory-times.png) · [Summary](summary.json)

## What recipients saw and what changed their choices

In the previous 12-turn experiment, the agent that measured 0.955 requested a second opinion eleven times. The recipient saw the pair, request IDs and its own unrelated 0.154. The sender’s reading was absent. The recipient tried the outgoing verb with a nonexistent ID and no source or target operands. All 275 recipient prompts allowed acceptance in both the instructions and the response schema. [Original request and response packets](fracture-09-wire-prompts.json) · [720-prompt audit](capped-prompt-audit.json)

For one archived recipient prompt, four interleaved calls per condition tested the original packet, adding the sender’s reading, clarifying the reply syntax, or doing both. None of the 16 replies accepted. The original packet produced four fits and did not reproduce the archived outgoing request. This probe identifies no single wording fix. In a separate paired opening-decision probe across ten fractures, shuffling the same available inventory changed the chosen source on nine fractures. Two shuffled replies used an invalid source. This demonstrates sensitivity to presentation in this probe. It does not establish a better policy or an effect on whole trials. [Probe summary](probe-summary.json) · [Incoming-request packets](incoming-probes.jsonl.gz) · [Inventory-order packets](order-probes.jsonl.gz)

## Replays and verification

Each 3D video shows fracture 10. Face highlights identify numerical comparisons. Shard motion requires a trajectory in the event log. The Mistral trials contain no such motion. Their clips expand 2.80 and 2.85 simulated seconds to 30 seconds at 60 fps for inspection. The separate scripted feasibility controller solved all ten fractures using agent-visible observations and chose every attempted pair itself. Its final 79.072 simulated seconds play in 30 seconds. Across all ten trials, all 426 wrong attempts returned the shard to its preceding position and orientation. [Strategy replay](strategy-trial-10.mp4) · [No-memory replay](no-memory-trial-10.mp4) · [Scripted successful replay](scripted-control-trial-10.mp4) · [Recovery audit](scripted-recovery-audit.json)

All 20 scored logs replayed to the recorded state from the same matched initial poses, ownership and fracture. The archive includes the raw inference packets, 120 before/after summaries, fracture seeds, observation descriptors, scores, replay checksums and full event logs. Private sibling files are excluded. The complete test suite passed 208 tests. [Log archive](trial-logs.tar.gz) · [Replay checks](replay-audit.json) · [Rerun prompt audit](rerun-prompt-audit.json) · [Gallery](index.html)
