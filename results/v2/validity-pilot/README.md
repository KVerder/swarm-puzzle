# Mistral harness validity pilot

## Design

The primary experimental unit is a fracture. Decisions on the same fracture and multiple actors observing the same vase are clustered. The opening probes use controlled choices on one fixed physical state. The live baseline games start with blank notebooks, use a fixed model digest, and run the current capability interface even in the one-player condition. This tests the one-player limit of the same apparatus used for teams. The separate legacy solo price-approval interface is a different treatment.

| Baseline cohort | Independent fractures | Total proposal allowance per game |
|---|---:|---:|
| 1 player, 10 shards | 10 | 42 |
| 1 player, 20 shards | 10 | 102 |
| 1 player, 45 shards | 10 | 252 |
| 2 connected players, 20 shards | 10 | 102 |
| 5 players on a path, 30 shards | 10 | 162 |

Shard counts include three anchors. Each controller receives six proposals per loose shard, with a 480-second decision admission backstop. The objective in these budgeted pilots is progress by the common allowance. Log the shared simulated completion time when solved. An early solve is a valid endpoint. Wall cutoffs, invalid exposures, suspensions, and inference failures stay visible. Assess a solve first, progress among incomplete vases second, and faster time among two solves. Keep successful-only time summaries descriptive. Seeds and policy logs live in each study directory. Blank notebooks isolate the treatment from between-game learning.

The comparison policies are uniform sampling over physical commands with their operands, taking the first suggested row, and public area/perimeter ranking. The latter two can agree exactly when the first row is already selected by nearest dimensions. Count identical traces explicitly. A solved scripted baseline at the ceiling leaves speed and resource use as discriminators.

**Progression rule.** Hold the 60-run topology pilot if the model cannot demonstrate an advantage over the strongest observable heuristic on the elementary solo baseline, or if unequal exposure or repeated model failures compromise the comparison. Inspect each paired result and the mix of failed versus completed games. The five-fracture topology design estimates feasibility and paired variability for later power analysis.

## Reproduction

Run from the repository root with `PYTHONPATH=.` and the locked Python environment. The live commands require a separately started isolated Ollama service with the pinned Mistral model. Keep private fixture assets outside the checkout.

```sh
.venv/bin/python -m scripts.check_team_archive
.venv/bin/python -m scripts.validity_baselines runs/validity/baselines "$PRIVATE" --prepare
.venv/bin/python -m scripts.validity_baselines runs/validity/baselines "$PRIVATE" --controls
.venv/bin/python -m scripts.validity_seed_check "$PRIVATE/45" runs/validity/phase1
.venv/bin/python -m scripts.validity_frozen runs/validity/phase1/original/game/trial.jsonl runs/validity/baselines/1x10 runs/validity/frozen
.venv/bin/python -m scripts.validity_partner "$PRIVATE/20" runs/validity/partner
.venv/bin/python -m scripts.validity_baselines runs/validity/baselines "$PRIVATE"
```

Each frozen choice logs the original wire packet, response and mapped physical choice. The rows and neighbor treatments reverse the actual order. The labels treatment permutes shard IDs and maps choices back. The assistance-off variant removes the worksheet, its settings and browse. Strong-reading and known-failure probes use the first eligible observation per fracture, filtered to physically available snap operands. The partner experiment scripts both actors through setup and lets the recipient choose after a real comparison request. It changes what the requester physically does during that interval. The observer checks the requester was actually occupied at the decision time.

## Frozen choices and help requests

Ten players saw the same 45-shard fracture through their own benches. All ten repeated the *exact* command when given the identical prompt again. After reversing the worksheet rows, seven retained the same command. After relabeling the pieces, six did. After reversing neighbor order, six did. The unchanged condition yielded seven browse commands and three comparison requests. These opening decisions provide no direct estimate of first-row **inspection** bias because nobody inspected. With assistance off, all ten requested comparisons, nine addressed the first neighbor in their list, and only one retained the original command. Turning assistance off also removes browse, so the experiment cannot attribute that whole difference to ranking. [Frozen choices](frozen-choices.jsonl)

The ten held-out strong-reading probes used measurements of at least 0.8 and required a physically legal snap on the measured pair. Three of ten model replies snapped that pair. The ten known-failure probes produced zero exact retries of the recorded failed vase pair. Six responses browsed and four attempted a bench join. Avoidance alone cannot establish comprehension of negative evidence. A strong fit was available to act on in one condition, and a known disproof was available in the other. These single decisions cannot show eventual recovery. [Probe counts](frozen-summary.json)

On five fresh two-player fractures, the helper had a pending, executable comparison request at 0.1 simulated seconds. In all five available-requester cases and all five occupied-requester cases, the helper issued **another request**. None accepted. In a scripted acceptance control, both cases went through queued, started and completed. This isolates a distinction between the scheduler's ability to honor consent and the model choosing to give it. The model saw ordinary public information. Requester occupancy was verified from the timed event ledger. [Partner choices](partner-choices.jsonl)

## Scripted apparatus checks

Replaying all five archived games reproduced 181, 180, 182, 185 and 183 decisions, respectively, for 911 in total. Two newly executed 30-proposal controls produced the same trajectory digest. Changing only the graph-generation seed changed the links and the observed trajectory, while fixture hashes, ownership, starting poses, actors, seats, fit noise and its seed, admission tie breaks and model seed remained matched. [Trajectory digests and seeds](determinism.json)

The apparatus check used two connected players on two 20-shard fractures. The reference nearest-dimensions policy placed 5/17 and 4/17 pieces in 24 proposals. Hiding reservations changed the second result to 3/17. Equal per-player allocation, messages-only, silence, blinded silence, observation worksheet off, and noise levels of 0 and 0.25 produced the same endpoint counts as that reference on these two fractures. The dimensions controller can calculate its ranking itself. The horizon treatment reached 2/17 on both fractures at six simulated seconds, while the wall-only treatment solved both. Those are different endpoints. An actor assigned to broadcast or to spend equivalent time browsing locally produced the same progress on each block, 1/17 and 0/17. All 26 scripted cells replayed and met their exposure checks. This calibrates the apparatus using fixed policies. It does not estimate these effects in Mistral teams. [Cell scores](apparatus-controls.jsonl)

The integrated regression suite passed 312 tests. Two Python deprecation warnings came from the parallel physics renderer using fork in a multithreaded process. The GUI end-to-end smoke used ten players, five 45-shard fractures and two-second decision windows. It verified fifty notebook entries, last-game scoring, a single final video and a successful HTTP byte-range response for playback. Its short decision window makes it unsuitable as a competence baseline.

The merged planning schema initially allowed the backend to emit numeric worksheet thresholds of 5 and 50, outside its declared range. Three of ten planning packets in a captured launch failed validation. Notebook revision 3 encodes a decimal string on the wire with an explicit 0–1 grammar, preserves agent-selected decimal precision and validates it before the score enters the worksheet. The live five-game smoke passed with the new format. Archived revision 2 remains independently verifiable. [Pinned model](model.json) · [Frozen model packets](frozen-calls.jsonl.gz) · [Paired helper traces](helper-public-traces.tar.gz)

[Matched baseline results and collection status](BASELINES.md). The per-game ledger includes milestone times, token efficiency, opportunities, request outcomes, conflicts, suspensions and inference latency. The separate behavior ledger measures inspection classification against the private key after play, exact retests, within-agent conversion of strong readings, shared exploration, attachments per actor, explicit relay hops, and decision context use. Message text and recipients are retained for a qualitative audit. Pair reuse after a delivered clue measures temporal association and cannot establish causal adoption.

During a local run, refresh the report from completed logs with the following command.

```sh
.venv/bin/python -m scripts.report_validity_pilot runs/validity "$PRIVATE" runs/validity/report
```
