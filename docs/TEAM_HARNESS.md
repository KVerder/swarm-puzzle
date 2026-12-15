# V2 team harness and matched network experiments

This update follows the [review of the original five games](HARNESS_REVIEW_V2.md) and the [source review](HARNESS_SOURCES.md). New team diagnostics, the team workbench and the natural-summary paired team experiment use the revised protocol. Historical records select their old interface through their manifests. The separate solo experiment uses its existing price and approval protocol.

## Team player guide

New team manifests select `brief_revision=1`. Edit [the Markdown source](../agents/team/README.md) to change what players read. Its level-two headings identify sections in [the renderer](../swarm/team_brief.py). It combines one objective, the clock and memory conditions, local actions and the applicable channel and worksheet sections. A player with no links gets the local section. The same sections apply across graph families given the same capabilities. The harness supplies a separate legal command schema each turn. The guide gives no preferred opening move, role, threshold or message quota.

| Experiment | What players try to achieve |
| --- | --- |
| Matched study with a shared or individual cap | Maximize the fraction attached within the stated decision allowance, including rejected attempts. The real-time window also applies. |
| Matched study with only a real-time window | Maximize the fraction attached after admitted work finishes. |
| Matched study with a simulated horizon | Maximize the fraction attached by the cutoff. Late placements can appear in the final physical state. |
| Workbench single attempt or series and paired memory study | Finish the entire vase as fast as possible in shared simulated time. Only the last game of a series is scored. An unfinished vase has no solve time. |

`team_progress` counts attached, total and remaining loose pieces. It excludes anchors and includes every member of a snapped group. `latest_result` starts as null and tracks the player's most recent completion in event order. The full private history retains errors and earlier receipts. Players get the configured time window, simulated clock and any remaining decision allowance. A live wall-clock countdown would introduce an extra timing signal into replay and blinded comparisons.

Planning asks for the evidence behind a first move and a reason to change course. Reflection asks which decision to keep or change on a fresh fracture. The notebook schema offers only the player's own completed event IDs for citations. Plans are unverified advice. The next planning call receives prior verified entries only when memory is enabled. Matched trials start fresh.

### What the simulated clock charges

Choosing an action adds no simulated seconds. The real-time window can still close admission. A decision cap counts either an inspection or a placement as one proposal.

In the current team workbench, [the motion planner](../swarm/motion.py) prices a local inspection as reaching, lifting and tilting the piece briefly, looking for 0.12 seconds and putting it back. A placement includes reaching, pickup, carrying and turning toward the target, testing the fit and releasing the piece. A failed fit adds the reverse trip. Paths and starting poses determine the difference. There is no fixed price ratio. Other actors can work concurrently. The team clock follows event completions rather than summing everyone's effort.

[The matched timing test](../tests/test_team_scheduler.py) runs the same actor and face pair from the same starting pose. On its 16-shard fixture, inspection took 0.723 simulated seconds and successful placement took 2.023. With a deadline halfway between, the reading arrived and the placement earned no credit. The test also checks the return path on a different, incompatible target. These are simulator examples, not measurements of a human or robot.

### Inspect a run

- Look in `scores.jsonl` for `policy`, `brief_revision`, `search_assistance` and `initial_worksheet_orders` in player order. With assistance off, that list is empty. A dimensions control can still calculate its own ranking. During play `observation.page` gives the active sort when enabled.
- `skills/agent-NN/README.md` holds the latest delivered guide. `history/game-NN.md` preserves each game's copy. The separate `vase-repair-skill.md` records private plans and reflections in series runs. Edit the source guide for future experiments and preserve saved evidence for replay.
- Open `before-NN.json` (or `plans.json` for a matched cell) and `strategy-NN.json` for the actual planning and reflection packets where applicable. The system message asks for a notebook entry. The user message includes `mechanics`, the same guide that becomes the system prompt during play.
- Each successful model decision stores the rendered prompt, exact observation, output schema and reply together. This command shows them in a local terminal. Keep the private plan and history out of other players' contexts.

```sh
jq 'select(.type == "decision") | {decision_id, agent, prompt: .reply._audit.request.messages, schema: .reply._audit.request.format, choice: (.reply | del(._audit))}' trial.jsonl
```

`study.json` fingerprints the Markdown. Replay checks the saved game guide against the planning request and reconstructs the model packets. Older manifests keep their original instruction path. For a future wording change, preserve this revision's source, add a new revision and start a fresh study directory.

### Test order sensitivity

The [local Qwen probe](../results/v2/team-brief-probe/README.md) includes five example inputs and 29 recorded choices. Use a decision ID from a revision 1 team log and a local Ollama server. The probe reads one observation, makes stateless requests and saves each response without running its chosen command.

```sh
python -m scripts.probe_team_brief trial.jsonl 0.0.1 probe.jsonl
```

The previous and current rules receive the same scoring string, observation, plan and legal choices. This isolates system wording from the scoring correction. With at least two held faces the probe also reverses their display order under each wording. The worksheet, including its ranking, stays fixed. Separate variants reverse schema branches, omit the latest-result field when present, and repeat the original current request. Compare choices and legality within each player and position. Repeat on assistance-off logs. The diagnostic uses the named local model and does not qualify it for a study.

For outcome claims, compare fresh fracture blocks with the same model, budget, assistance, graph families and densities. Track exact failures, repeat measurements, checks, requests, transfers and concurrent work alongside progress, completion, calls and elapsed time. A changed opening move alone cannot establish improved performance. See the [source review](HARNESS_SOURCES.md#writing-and-testing-the-player-guide).

## Solo qualification for network comparisons

New live runs of `scripts/network_study.py --policy model` automatically test one player on the same decision interface before collecting any network cell. Scripted controls, one-off workbench games and diagnostic probes remain available independently. The default CLI policy is the scripted `first` control.

The screen follows the [elementary pilot design](../results/v2/validity-pilot/README.md). Ten fixed fractures use seed base 630000, ten shards, three anchors, 42 attempts per game and a 480-second wall limit. Each starts with a blank notebook. The model build, noise and worksheet availability match the requested study. Network fixtures must be disjoint from these ten. Keep the qualification set for screening and use fresh seeds for inference about topology.

The [qualification rule](../swarm/qualification.py) requires all of the following.

- All ten games for each policy must have valid exposure. Model errors, suspensions, missing games, unmatched fixtures and premature wall cutoffs prevent comparison. Voluntary standby can end an attempt early as an unsolved game.
- The model must solve at least six of ten. This majority threshold is a design choice. A single lucky solve cannot qualify a model.
- It must outperform each eligible control. Compare solve count first, total loose pieces attached second and summed simulated solve time on mutually solved fractures third. An exact tie fails. Controls use public dimensions, uniform physical actions and the first inventory-ordered worksheet candidate. The last requires worksheet access and is omitted with `--assistance off`.

Allow for 10 live solo trials and 30 control trials (20 with assistance off) in addition to the network runs. Results live under `solo/`. Each trial undergoes replay before scoring. `qualification.json` records the decision, control totals and evidence digest. A failed screen stops collection and leaves `failure.json`. A passing screen is pinned in `study.json`. Offline verification rechecks the grade and digest before comparing cells. Earlier studies replay under their original protocols. A pass permits the comparison and makes no claim about a topology effect.

## Decision revision 2

New team manifests pin `decision_revision=2`. Players cannot select a snap or join that they already disproved by a completed exact test, even if source and target reverse or a bench piece later moves to the vase. A rejected or cancelled proposal creates no verdict. Team quotes follow the same restrictions. A seam remains visible after checking, and checking that seam again in either direction is unavailable to that player. Other players retain their own independent evidence. These rules also apply to the direct and priced routes of new workbench solo diagnostics.

A team browse must change the ordered list of visible unmeasured pairs. The schema omits equivalent combinations of source, priority, sort and offset. A player may still return to a page after navigating elsewhere. Comparisons and direct tests remain the player's choice.

New team decision and reflection packets use `record_runs` when it saves space. Each run gives a template index followed by an ordered list of receipt ID lists, one list per turn. Expanding the representation restores every original record and its order. Timing exceptions are preserved. Observer logs keep the complete history.

## Parallel handoffs and standby

New team trials pin `handoff_revision=1`. Historical manifests without this flag retain the old action menu, booking rules and prompts. Keep experiments from different revisions separate.

| Action | Who chooses the piece | Who is occupied while it moves |
| --- | --- | --- |
| `give(source,neighbour)` | The sender, without a handshake | The sender |
| `request_piece(neighbour)` | The holder on acceptance, using `accept_transfer(request,source)` | The holder |
| `request_receive(source,neighbour)` | The requester names a disclosed piece, then the holder consents | The holder |
| `request_give(source,neighbour)` | The holder offers a specific piece, then the recipient consents | The holder |
| `snap(source,target)` and `join(source,target)` | The player chooses two faces for a physical test | The player carrying out the test |

A handoff uses a graph edge and a shard ID. It places the piece, including joined followers, on the receiving bench at the end of the carry. A fit test would make no sense for sorting pieces onto different benches. Players can discuss a grouping strategy by message, then redistribute loose pieces with `give`. Two players can send pieces to each other simultaneously. There is no mandatory sorting phase.

A transfer acceptance takes 0.05 seconds to register. A receiver can make another decision after registration even if the carrier is finishing an earlier task. Each transfer reserves the moving group and a landing spot. No action can use a piece in transit. A transfer cut short at the physical horizon leaves ownership unchanged. Joint comparisons and starting an exclusive collaboration still require both people. Only one outgoing collaboration request per neighbour may be pending, regardless of its proposed duration.

In the full condition, messages and transfers remain available to all direct neighbours during a collaboration. An empty player can request work without naming a piece. The menu discloses no private inventory. In the messages-only condition players can ask for help in text and cannot move pieces between benches. In the silent control players cannot contact each other. All three conditions expose `standby`, with or without pieces or requests.

Standby costs one decision and 0.05 simulated seconds. It suppresses additional calls until an inbox event, including a delivery or request expiry, or a new vase placement. The scheduler continues processing other players and outstanding events. If the remaining players are all standing by and no update is scheduled, the trial ends as `all_idle` with the current score. This voluntary stop is a valid exposure and does not count as a solve. Errors and suspensions still fail exposure checks.

## Interface revision 3 and admission revision 2

New matched trials pin the resolved team protocol in study.json. The messaging revision
controls request threading. The interface revision separately controls task wording,
navigation and prompt ordering. Earlier matched logs retain their original manifest shape.
Before explicit protocol pins, the recorded source inventory distinguishes studies made
before and after the threaded messaging module appeared. Retain study.json with the logs.

- A player without links gets a local plan and local commands. Silent players can still
  observe neighbour identities unless the study enables `--blind-silent`.
- Each player sees the same remaining shared proposal allowance at the beginning of an
  epoch, including that epoch. The scheduler retains the seeded partial last batch.
- The worksheet opens at the selected plan. Its source counts bound valid zero-based
  offsets for each candidate source. Before decision revision 2, changing a setting or offset
  could still produce the same visible rows. The harness never executes a
  measurement or placement on a player's behalf.
- Timed collaboration durations are whole seconds from 1 to 600. An open-ended agreement
  remains available. This changes the allowed actions compared with fractional durations
  in older contracts. The [grammar converter](https://github.com/ollama/ollama/blob/v0.11.10/llama/llama.cpp/common/json-schema-to-grammar.cpp#L906-L934)
  illustrates why integer intervals are safer to constrain. Python validates every reply.
- Stable content comes first in each user message. Dynamic time, history and remaining
  budget come last. History templates remain reversible and incoming evidence remains
  available across turns. The full observer log stays separate. Long games can still fill
  a context window. Keep checking maximum prompt size and failed calls.
- A batch must return before the real deadline. At equality or later, none of its
  proposals count. Queued workers skip expired calls. Wire attempts already issued are
  recorded, metered and replay-checked against the frozen observation. This rule governs
  admission. Draining admitted physical events and closing the server may take longer.
- The workbench checks the full fixture set once and rebinds the active fixture against
  pinned hashes on subsequent games. Its two-clock mode starts the wall window just before
  planning. With no shared physical limit, the decision window follows planning.
  Preflight, planning, gameplay and reflection times are reported separately.

## What is a regression case?

A regression case preserves a specific failure as a repeatable test. For example, two players exchange comparison requests. One accepts and the other sends a message at the same simulated moment. If a message is rejected, the recipient must never receive it. The test exercises different resolution orders without needing a GPU. It accepts any valid outcome that respects that invariant.

The [scheduler tests](../tests/test_team_scheduler.py) use simulated actors with actual puzzles and the production scheduler. The [archive test](../tests/test_team_archive.py) checks the original 22 busy-requester observations, validates raw decisions and tries enrolling a willing recipient in a fresh queue at each observation. The historical agents never submitted those accepts. The test measures capability. The [integration tests](../tests/test_study.py) include simulated inference responses, notebook verification, metering and replay across a series boundary.

## The contract for a new team

- Each idle player sees its own inventory, the public vase, private evidence, current requests and legal actions. One command identifies the action and operands. Optional worksheet suggestions can be paged and sorted with browse. A high reading leaves other actions accessible. The worksheet uses public measurements only. A quote can estimate a particular comparison or both placement outcomes without calling the verifier. Both browse and quote cost 0.05 simulated seconds. Cost estimates refer to the current pose.
- Model calls within an epoch use the same physical snapshot. Seeded resolution validates commands against the current locks. The planner stages its request mutations and bench reservations on a copy. Accepted actions commit, then produce completion receipts. A message has a delivery event and a sender-time event under one decision ID. Rejections have neither. Retrying costs 0.05 simulated seconds. Three consecutive model or invalid-command failures suspend that actor for the remainder of the attempt. Resource conflicts do not count toward this limit.
- A delivered request remains optional. The sender can withdraw it before commitment and the recipient may decline or ignore it. Acceptance records the recipient's chosen counterpart even during a sender's existing action. A participant can have one queued physical commitment. A transfer commits only its carrier under handoff revision 1. A choice already made in the same simultaneous batch may finish. Subsequent fresh tasks wait behind the booking. Registration costs 0.05 seconds. The clock checks expiry, ownership, partner constraints and locks before starting. Joint work acquires all participants and resources together. Stale, withdrawn, expired and completed states reach both parties. Pending requests close at trial end. The initial request lifetime is 15 simulated seconds from delivery and can be varied through the manifest. This is a design parameter to test.
- A message's optional disclose field names a face the sender holds. Plain prose is never interpreted as inventory. Peer readings keep their reader, request, target pair and recipient for the game. A new fracture resets usable evidence. The private notebook distinguishes unverified future plans from facts reconstructed from receipts. With assistance enabled the model chooses its own worksheet settings.
- The local calls ledger records starts, failures and responses, including invalid responses. Only known token counts contribute to sums. Check calls_with_unknown_usage or unknown alongside those totals. Do not treat unknown use as a zero-cost generation. Logs contain private model-facing observations. Keep them out of other actors' contexts.
- The trial header records the study hash. The study file pins settings, source hashes, inference settings, model metadata and fixture hashes. A continuation with drift stops before overwriting the existing configuration. Old series without a study file remain replayable and should be finished with their original code. Use fresh output directories.

## Run the tests and the historical check

Run from the repository root with Python 3.13 and uv. No model is required for these commands.

```sh
uv sync --locked
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_team_archive.py
```

The second command regenerates all five fractures outside the repository, checks public observation digests and opportunity counts, validates the original schemas and decoded choices, verifies private verdicts and replays 911 decisions.

## Run matched blocks

One block uses a fresh fracture, deal, seat assignment, noise, model and tie-breaking draws. The same non-treatment draws are used throughout that block. A regular lattice and a connected random regular graph have identical degree sequences within each density. With fourteen players, degree four gives 28 edges and degree six gives 42. For 45 pieces with three anchors this also gives each player three loose pieces. Each topology appears in silent, messages-only and full interaction conditions. The public vase remains visible throughout. Silent players know their neighbors by default.

Start with an offline check. Use a new folder under runs and a private fixture directory outside the checkout. Preparation generates ten fresh fractures. Preserve both directories to replay later.

```sh
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1
PRIVATE=$(mktemp -d /tmp/vase-private.XXXXXXXX)
PUBLIC=runs/matched-fixtures
.venv/bin/python scripts/paired_trials.py "$PUBLIC" "$PRIVATE" --prepare --seed-base 131000 --shard-count 45
.venv/bin/python scripts/network_study.py "$PUBLIC" "$PRIVATE" runs/control --blocks 2 --proposals 183 --policy first
```

Use --policy uniform for a seeded random worksheet control. The dimensions policy ranks public observations by dimension differences, even with --assistance off. In revision 3 the first policy uses inventory order. Earlier versions used the same dimensions ranking for both policies. First and uniform require suggestions. For the model, select --policy model and point --host at a separately running isolated Ollama server with the pinned model. Use scripts/isolated_ollama.sh with a dedicated loopback port and a read-only model store. The model receives its private plan for a single fresh attempt. The matched runner does not carry plans across cells.

A proposal cap includes attempts that fail to decode and rejected commands. A seeded subset of available agents fills the final partial batch. The independent --seconds wall limit still applies. With no budget option, wall admission defines the experiment. Actions already admitted drain. Keep the budget regimes in different output directories. The program refuses paired analysis when a capped arm is cut short. A complete solve can end early. Check per-actor opportunities, errors and pending work as well as endpoint scores.

Compare messages-only with silent for the incremental value of messages under shared public observation. Full versus silent bundles messages, help and material exchange. Compare matched families at each degree and vary degree within each family. The interaction is the difference between the two family contrasts. The bootstrap resamples paired block differences. One block has no uncertainty interval, and a handful of blocks cannot support a precise scientific conclusion. A repeated measure from the same cohort needs sequence-level blocking. Use paired_trials.py for retention versus reset, which has separate admission budgets and seeded arm order.

## Initial offline verification before the study safeguards

The historical first-row control, equivalent to the current dimensions policy, ignored all graph-local interaction. Across two fractures at 57 decisions, each set of twelve cells produced one identical final state per fracture. Neither block made an attachment. At 183 decisions on the first fracture, each of the twelve cells made one attachment and ended at 7.297 simulated seconds. One replay independently checked 172 inspection returns, one correct snap and ten rejected attempts. This is a consistency test with low progress. It cannot measure intelligent coordination, model skill or the effect of topology. No live model measurements are reported here.

The physical implementation and logical study share the motion speed law. The logical model uses exact placement checks, conditional returns, and a designated mover for joint comparisons. Pose and cost checks are useful regression tests. Physical equivalence to unconstrained assembly has not been demonstrated. Benchmark before making claims about real-world handling times.

Legacy Qwen and PyBullet runs keep their own command and scoring contracts. Newly logged physical traces record pickup and landing. Earlier traces may only have a logical removal timestamp. Private score comparisons from that engine give each actor its own independent reading. Its results should be reported separately. Box conflict copies are excluded from the active Python test suite and preserved for history.

## Position and ID sensitivity

```sh
PYTHONPATH=. .venv/bin/python scripts/frozen_team_choices.py runs/opening-roundtrip
```

This reconstructs the 50 initial choices from the archived V2 protocol. It changes worksheet row order or shard labels separately and inverts the mapping. The offline check passed all 150 command validations. This checks the transformation. Model preferences require new inferences. To measure sensitivity, supply --host with an isolated local model endpoint and a fresh output folder. This runs 150 model calls including fresh unchanged controls. The script uses only public opening observations and never executes a physical choice. Keep these results separate from live closed-loop assembly runs.

## Safeguards for new studies

Use a fresh output directory for each configuration. A trial log, its plans, the original study and the model call ledger belong together. Keep the matching fixture directories. A legacy public ledger is accepted after reconstructing the observations and sibling map from the saved puzzle. New studies additionally pin the bytes of puzzle.json, puzzle.npz and siblings.json. The verifier compares both views with the saved puzzle before inference and again during study replay. The model never receives the answer map.

Every new matched study replays every planned cell before producing contrasts. Repeat this check offline with the following command.

```sh
.venv/bin/python scripts/network_study.py "$PUBLIC" "$PRIVATE" runs/control --verify
```

Replay checks the study hash, fixture, assignment, original proposal cap, admission cutoff, ordered prompts, options, decoded actions, call starts and terminal records. It reconstructs each outcome before comparing it with scores.jsonl. The state digest tracks physical and ownership state. The trajectory digest also includes observations, decisions and effects. Backend timings and raw calls are separate. These are local consistency checks. Keep an independent copy of the study and code revision for provenance.

A lost booking race or a stale observation incurs the retry delay and leaves the invalid-command counter unchanged. An existing commitment takes priority over a later withdrawal. Three model or invalid-command failures in sequence produce an explicit suspension and a corresponding trial-end event. Inventory reports use possession claims from disclosures, shown sources and offers. A comparison target alone provides no ownership evidence. A changed page filter or inventory resets an unavailable offset. Disabling assistance removes worksheet settings from the model's notebook as well as hiding the page.

### Choose the endpoint before collecting data

All regimes have a wall admission limit from --seconds. Use one of the following budget options per study. Keep results from different policies or budgets separate.

| Option | Intended comparison |
|---|---|
| --proposals 182 | Progress and completion after a global allowance, including invalid attempts. A fast actor can use more than its share. |
| --per-agent 13 | Same total allowance with 14 actors. Each player gets its own cap. An unfinished cell where a player cannot use the assigned opportunities fails the exposure check. |
| --horizon 60 | Progress, probability of completion and time spent unsolved in the first 60 simulated seconds. Each team contributes the smaller of its solve time and 60 seconds. A team unfinished at 60 contributes 60 seconds of unsolved time. Its completion indicator is zero. |
| Omit the budget option | Progress and completion under the wall limit. Unrestricted solve-time contrasts are available only when every cell solves. Different simulated observation windows make successful-only speed comparisons misleading. |

The recorded final physical state includes the drain of admitted work. In horizon mode use endpoint_correct, progress and complete for the prespecified time point. A late attachment can appear in correct and still earn zero at the endpoint. The score file includes attempted opportunities by actor, decoded commands, distinct scheduled decisions, failure kinds, retry time summed over actors, suspensions, latency, prompt use, action mix and the largest actor share. The top-level effect names describe progress. Additional groups report completion probability and the applicable time measure, in seconds. Full minus messages tests the incremental bundle of transfers and joint work.

The primary analysis refuses an incomplete block, a mismatched design, any model failure, any suspension, or a cell with zero scheduled actions. A complete solve may end early. Failed runs remain on disk. Inspect failure.json and the raw ledgers, record the failure rate by treatment, and diagnose the cause before repeating whole blocks. Avoid retrying individual cells until they look favorable. If operational reliability is itself an endpoint, report the failed attempts in a separately specified analysis.

### Check for harness effects

```sh
.venv/bin/python scripts/network_study.py "$PUBLIC" "$PRIVATE" runs/equal --per-agent 13 --blind-silent --hide-reservations
.venv/bin/python scripts/network_study.py "$PUBLIC" "$PRIVATE" runs/speed --horizon 60 --seconds 480
.venv/bin/python scripts/frozen_team_choices.py runs/current-choices --current-trial runs/equal/cell-0000/trial.jsonl
```

- With --blind-silent the silent model and planner see no neighbor list or per-neighbor inventory slots. With --hide-reservations a temporarily reserved vase face remains visible to every condition. Admission still respects locks. Contention and public attachments can still convey information.
- Compare --policy broadcast with --policy local using identical seeds and budgets. Player 0 broadcasts a greeting when possible or performs a local browse of equal duration. Local always uses that browse. All other players follow the first-row rule. The uniform-physical control samples physical actions with their operands. The uniform control samples only the recommended page.
- The three-player relay test in tests/test_team_scheduler.py assigns a true match to a sender. A scripted relay enables the owner to attach over two edges. Silence and a missing edge prevent the transfer of the clue. This is a positive control of the harness.
- The current opening diagnostic changes neighbor order, shard labels and available worksheet rows separately. Pass --host for fresh inference. The offline round trip checks legality only. The row audit reports one-based displayed rank, off-page selections, empty pages and disabled worksheets. Choosing a pair displayed at rank one cannot establish that a player consulted the worksheet.

Use fresh held-out pilot blocks to estimate variation and the incidence of failures before choosing a sample size. Prespecify a primary family, degree or interaction contrast. The design compares two graph families at two degrees. It cannot identify an optimal network density.

## Pending requests, inboxes and action history

New team manifests set `messaging_revision=2`. A comparison request identifies its sender, neighbor, source face and optional target face. The request keeps its ID until it closes. The command schema omits its exact duplicate while it is open. The planner also checks for duplicates at admission. A targeted and an open-ended request about the same source are distinct. Transfer requests apply the same rule to the shard and direction. Before handoff revision 1, collaboration requests distinguished durations. Withdraw, decline, expiry or completion releases the corresponding choice. Agents can exchange free-form follow-ups over their existing links.

Each agent gets one chronological inbox batch at its next decision. Every item carries a private sequence number and its simulated delivery time. A burst larger than 20 items survives intact. A failed inference leaves the batch available for retry. Pending incoming and outgoing requests remain visible, and an earlier peer message can still be relayed by ID. A player holding pieces may inspect while awaiting a reply or explicitly subscribe to inbox or vase changes. The existing shared clock advances to completion or expiry while players are subscribed.

The observer retains original commands, timestamps and receipts. Model requests can represent recurring history entries with a template and the original decision and event IDs. The model receives the decoding convention. The auditor expands the history and compares it to the player's observation. Planning and reflection use the same representation, and the private on-disk history is expanded for reading. Replay selects the archived protocol from its manifest.

### Candidate test for action and communication rounds

The current scheduler already freezes observations for simultaneous proposals. A global action phase followed by a global communication phase would add a synchronization barrier. If a message depends on the result of an inspection, a separate post-action inference would also add a model call.

A smaller experiment would give a ready agent **one** inference in which it may choose a physical action, a message, or both. A message chosen from the initial observation can travel immediately on a legal link. An optional instruction to share the resulting measurement can name its recipient in advance and dispatch the recorded reading only after the inspection completes. A failed admission must never generate a measurement. Keep comms-only turns, physical durations, message travel time, recipient consent and per-agent event logs. Compare this option to single-command play on the same fractures. Count actual calls, placements, wall time, simulated time and use of peer evidence. This is a proposed treatment.
