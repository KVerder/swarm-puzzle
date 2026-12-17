# Gemma 4 12B qualification for the V3.1 network study

[Controller fe6576a](https://github.com/KVerder/swarm-puzzle/commit/fe6576ad00a5c6b9d93c8f49ebefc90bfcf9ab65) · [Player guide](../../../agents/v3/README.md) · [Study rules](../../../docs/design-v3.1/run.md) · [Admission protocol](../../../docs/design-v3.1/model.md)

**Result.** Gemma passed admission and the 128-game pilot. Mistral's missing packet field was fixed, but it still failed the communication and evidence checks. The network hypothesis remains open. The [pilot](#external-pilot), [costs](#cost-and-reliability) and [matched public games](#matched-public-development-checks) distinguish these findings.

## What changed

The model must give a packet decision every time. Choosing `{"kind":"none"}` sends nothing. A separate work choice is still available. The sampler has no minimum traffic requirement. The [matched Mistral experiment](../packet-development/README.md) compared two grammars on identical input tokens, seeds and scenarios. Requiring the packet removed all 512 omissions, but Mistral produced only 96 of 192 prescribed packets exactly. It changed the chosen source on just one of 64 decisive measurement swaps.

The [measurement display](../../../swarm/v3/presentation.py) computes possible overlaps between current public and held area and perimeter ranges, accounting for rounding, coarse bins and independent errors. An isolated row means each face has only the other among locally visible possibilities. A close centre is a smaller shared bin. Neither proves that two faces fit. Only the referee can test a chosen pair. The display gives no ranking, hidden pairs, bench access or route. The [follow-up tests](../decision-evidence/README.md) changed several prompt and display details together. They cannot identify the contribution of each change.

After [testing the indirect relay explanation](../relay-qualification/README.md) we labelled a player's own address explicitly and supplied the relay explanation only when relevant. All the Gemma admission stages below use this frozen controller. The evidence is for **a model using arithmetic assistance**, with immediate work and packet choices and within-game memory. The earlier task with an optional packet, the V2 clock and independent human spatial reasoning fall outside this claim.

## Fixed deployment

The [benchmark receipts summary](widths.json) records the full model, adapter, display, guide, template, server and settings identities. The [deployment record](deployment.json) lists the registered source hashes, dependency versions and server settings. The private machine record also contains linked library digests and process limits. Hardware was a Ryzen 5 9600X and RTX 3080 with 10 GiB VRAM, driver 580.196.07. Native llama.cpp commit `39febd2ad` served Gemma 4 12B Q4_K_M on loopback. Use the exact binary, linked libraries, weights and options for reproduction. Keep a dedicated server with prompt caching off. The model file SHA-256 is `bb722270d54346adc198f213851dbe0207e87c3ecf2a0aff4d92262726215391`.

```bash
"$SERVER" --model "$WEIGHTS" --alias gemma-4-12b-q4 \
  --host 127.0.0.1 --port 18633 --offline --reasoning off --no-webui \
  --threads 6 --no-warmup --gpu-layers 99 --cache-ram 0 --no-cache-prompt \
  --no-context-shift --fit off --flash-attn on --cache-type-k q4_0 --cache-type-v q4_0 \
  --batch-size 512 --ubatch-size 256 --no-kv-unified --parallel 1 --ctx-size 32768
```

| Slots | Reference decisions matched | Own repeats matched | Passed |
|---:|---:|---:|---|
| 1 | 48/48 | 96/96 | Yes |
| 2 | 21/48 | 53/96 | No |
| 4 | 24/48 | 47/96 | No |

One inference slot achieved 0.561 decisions per real second on the benchmark. All available players see the same opening instant and the game only advances after all replies. Fourteen contexts therefore act simultaneously on the game clock. The largest round stress input took 29,852 of 30,720 available tokens. The separate timed stress input took 44,613. No seconds-clock deployment is qualified here.

## Instruction check and solo games

* [Private stations](stations.json) passed all eight tests. The model chose both actions correctly on 510/512 presentations, with zero invalid moves. All 192 requested packets were exact and all 320 silences explicit. One fine and one coarse fit answer were wrong. Each of those stations passed 15/16 complete four-view cases. All other stations passed 16/16. Prescribed messages establish compliance. Games measure voluntary use.
* [Solo](solo.json) solved ten of ten 10-piece fractures within 36 rounds, using 87 decisions. The paired uniform player sampled legal actions and attached zero of 70 loose pieces. Gemma placed all 70, made seven inspections and tried one duplicate inspection that the validator suppressed. Nine of 79 physical tests failed. All seven affected pieces later attached as sources. [Independent decision audit](solo-behaviour.json)
* Additional [scripted policies](../../../scripts/v31_scale_controls.py) ran separately on these ten boards. Uniform legal snaps attached 12 and solved none. First overlap, distance with an ambiguity penalty, and fewest competing overlaps all solved ten, in 141, 92 and 71 decisions respectively. These exploratory controls make the limits of a comparison against uniform play clear. The model did not outperform every simple rule.

## Engineering games

[Eight fresh matched blocks](engineering.json) produced 9 solves in 32 games, 1,167 of 1,344 loose pieces placed, and 166 invalid decisions in 10,546 opportunities (1.57%). All 32 games had two or more distinct forwarders and a holder with a newly usable reading. Collection took 18,813 seconds. The player did work alongside 3,361 packets. All games were checked offline against the original register with geometry redraw.

The [behaviour audit](engineering-behaviour.json) uses the private answer key only after replay. Each diagnostic counts observed decisions. Multiple decisions on the same game are dependent.

* Of 7,082 proposed snaps, 1,793 lost a public claim before testing. Those losses include 259 correct proposals. The referee accepted 1,167 true matches and rejected 4,122 wrong pairs. No wrong pair attached. Of 1,133 distinct source pieces that failed at least once within a game, 958 later attached as sources.
* Of the 5,656 wrong proposals, 1,843 were locally isolated. In all 1,843, the public target's sibling was absent from the player's held faces and the selected held face's sibling was absent from the public board. A player's bench and the board are a partial view. A locally unique overlap can be a decoy.
* Among 1,541 inspections, 497 scored at least 800. Only 177 of those were siblings. The inspector subsequently proposed the same pair 285 times counting each inspected pair once, and physically tested 275, including 117 true pairs. A high score permits a test. It never certifies a match. The validator suppressed 101 repeated inspections, 48 attempts involving previously failed pairs, 16 choices below threshold and one invalid inspection target.
* On the exact 7,082 openings where Gemma proposed a snap, it chose 1,426 true pairs. Uniform legal snaps would have proposed 62, first overlap 595, fewest alternatives 1,606 and the distance rule 1,642. Frozen alternatives cannot predict how games with different histories would finish. The player chose the first overlap on 314 of 7,020 proposals inside the chart.
* The model forwarded 5,048 times, including 2,963 revisits. Of 812 records opened, 727 were available to a holder at a decision. To isolate information value, replace only those held readings with their original coarse bins on the same screens. Fine readings reduced the number of possible pairs on 5,958 of 5,977 such observations, from 254,596 to 155,387 across the affected faces. These are repeated opportunities. A smaller search space does not prove a different action.
* Players sent 475 piece requests, 24 texts and nine declines. Of the requests, 152 reached an available player with suitable inventory at a decision. No gifts occurred. The main observed form of coordination was forwarding measurement records. Effects of transfers or unconstrained negotiation cannot be inferred.

## External pilot

**The 32-block pilot passed** with 41 solves in 128 games (32.0%), 700 invalid decisions out of 41,605 (1.68%) and useful relay opportunities in all 128 games. There were no missing or substituted outcomes. Teams attached 4,449 of 5,376 initially loose pieces (82.8%). The [independent chain check](chain.json) authenticated the original deployment, admission logs and linked reports and redrew all 50 fractures across solo, engineering and pilot. Qualification decisions used pooled results. No direction or ranking of networks is used for qualification.

| Stage | Solves | Model decisions | Invalid | Games meeting relay criterion |
|---|---:|---:|---:|---:|
| [Solo](solo.json) | 10/10 | 87 | 1 | Inapplicable |
| [Engineering](engineering.json) | 9/32 | 10,546 | 166 | 32/32 |
| [External pilot](pilot.json) | 41/128 | 41,605 | 700 | 128/128 |

The solo games are smaller and have a longer deadline. These stages use new fractures, fresh player state and no cross-game learning. Differences between rows are not estimates of learning or team size effects.

### Communication and transfers

Of 41,605 packet decisions, 20,404 were silence. There were 19,210 forwards, 1,786 requests, 179 texts and 26 declines. Of the forwards, 10,896 sent the card to someone who had seen it before. Players completed 13,238 packets alongside admitted physical work. Of 3,298 newly opened records, 2,949 reached a holder's decision while a face was exposed. On 23,786 of 23,846 observations with a readable held card, reverting only those readings to their coarse bins would expand the set of plausible pairs. Fine measurements reduced that count by 38.5% across observations. Exposure is measurable. The deliberate use of a record cannot be identified from exposure alone.

There were zero gifts. Across 597 distinct feasible requests, recipients saw a request with appropriate inventory on 1,535 turns. Of these, 1,449 had at least two rounds left and 896 had multiple pieces. The [operations audit](pilot-operations.json) checked the received request in the rendered prompt, the availability of both operands of `give` in the actual grammar and a valid hypothetical transfer through the ordinary validator. None of those turns included a transfer attempt. The [engineering audit](engineering-operations.json) had the same pattern over 373 opportunities. These observations are dependent and do not establish the player's motive.

### Geometry, competition and recovery

* [Proposal audit](pilot-behaviour.json) found an available true match on 25,119 of the 28,032 snap decisions. Agents proposed 5,443 true matches. Of the 22,589 incorrect proposals, 7,588 appeared locally isolated with both true counterparts absent from that player's corresponding visible lists. A local singleton is especially unreliable on a distributed puzzle.
* 7,047 proposals lost contention, including 994 correct proposals. The remaining 20,985 physical tests attached 4,449 true matches and rejected 16,536 mismatches (78.8%). No incorrect pair attached. Across games, 3,516 of 4,432 distinct pieces that failed as sources later attached as sources. This measures later recovery of the piece, with no reversal of an exact negative verdict.
* Of 6,740 inspections, 2,105 scored 800 or more. Only 635 of those were siblings. The inspector subsequently physically tested 1,042 high readings, including 407 true pairs. The validator blocked 465 repeat inspections, 140 choices concerning failed pairs, 90 choices below threshold, four illegal join targets and one illegal inspection target.
* On those exact 28,032 pre-arbitration screens, the uniform legal snap control picked 219 true pairs, first overlap 2,288, Gemma 5,443, fewest alternatives 5,909 and the distance rule 6,236. The player beats trivial selection but does not dominate simple geometry scripts. This study can estimate the total graph effect on the specified controller. It cannot show that a model is necessary, generally more intelligent, or better at geometrical inference than a scripted policy.

## Cost and reliability

The pilot took 74,402.63 real seconds (20 h 40 min) at 0.559 decisions/s. It processed 125,415,517 input and 1,556,990 output tokens. The maximum observed input was 6,133 tokens. Server telemetry attributes 68.55% of collection time to prompt evaluation and 29.84% to generation. API calls occupied 98.52% overall, with a 1.77 s median duration. The remainder includes the game, preflight, transport and storage. No prompt cache hit was recorded. Changing wording, tokenization, caching or inference width requires a new deployment check.

The [cost forecast](budget.json) uses the verified outcomes and recorded collection duration. These projections exclude preparation, downtime, verification, additional worker overhead and backups. Worker estimates count compressed response bodies only. Database indexes, per-game overhead and safety margins are extra.

| Prespecified profile | New fractures | Games | Days at pilot load | Journal GiB | Extra worker payload GiB |
|---|---:|---:|---:|---:|---:|
| Coarse | 352 | 1,408 | 9.47 | 14.4 | 3.7 |
| Fine | 2,688 | 10,752 | 72.34 | 109.8 | 28.2 |
| Robust | 9,984 | 39,936 | 268.68 | 407.7 | 104.9 |

The [power analysis](../../../docs/design-v3.1/power.md) gives the conditions and limitations for each. The coarse profile targets interval radii of 10, 10 and 20 percentage points. Fine assumes a variance bound for individual power at 5, 5 and 10 points. The robust profile provides the joint power guarantee at those targets under the stated assumptions. A change of profile requires an explicit decision before registration.

The [offline rehearsal](rehearsal.json) recovered a full solo trajectory from 12 stored decisions, blocked a lost reply, and made no model calls. In the [live rehearsal](disconnect.json), a separate worker continued after the coordinator deliberately disconnected. The original reply was recovered without another generation. Two decision opportunities produced exactly two completions in the server log and the two envelopes matched the redrawn replay. The [worker](../../../docs/design-v3.1/recovery.md) was tested separately after the pilot. A failure that loses the backend answer before the worker's durable write remains unrecoverable. No reliability target over millions of calls follows from a short rehearsal.

**Decision.** The controller passed qualification for the simultaneous-round experiment. Confirmation has not been registered or launched. The [registration draft](../../../docs/design-v3.1/registration-draft.md) preserves the full research question. Agree on the compute commitment and remaining loss risk, then record the protocol externally and bind the new assignment register before dispatching any confirmation game.

## Matched public development checks

These diagnostics followed the pilot. They use public observations outside the private admission samples. The controller and gates stayed fixed.

### What Mistral did

Mistral 7B Instruct v0.3 Q4_K_M repeated all 512 public exercises at seed 137 with [the final display](frozenM.json). All rendered inputs, token requests and raw replies matched the earlier [inventory revision](../decision-evidence/finalM.json). The last change concerned remote and self addresses. No corresponding new prompt text was triggered by these exercises.

* Mistral attempted all 192 requested sends, with 162 exact. It sent 165 times when asked to stay silent, chose correct work 468 times and got both slots right 298 times. It produced 23 invalid choices. It chose the right source on both sides of 57/64 decisive fine and coarse measurement changes. The geometry improvement is real on these public exercises. The joint behaviour still fails admission.
* On a single public game **without a prescribed action** per model at seed 513, both teams started with identical player observations. The same assignment, order, noise, deadline and graph were verified. Each team was free to act for 24 simultaneous rounds. Later choices change later observations. The game cannot estimate a general performance gap or network effect.

| Controller | Pieces attached | Packets / decisions | Forwards | Records opened | Available to holder | Requests | Gifts | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Mistral](development-mistral.json) | 8/42 | 336/336 | 68 | 14 | 7 | 265 | 24 | 70 |
| [Gemma](development-gemma.json) | 31/42 | 152/336 | 147 | 31 | 26 | 5 | 0 | 4 |

Mistral got 10 of 186 snap proposals right, of which two lost contention. It tried 52 pairs already known to have failed and 18 inadmissible held-piece joins. Of its 265 requests, six were fulfilled and three coincided with a transfer already underway. A gift can also occur without a matching request. Gemma selected 47 true pairs in 269 proposals, with 16 lost to contention. It opened 20 of 31 records starting at a distance of two or three hops. Mistral opened seven of 31. Both teams used all 14 players to forward.

### Can the players give pieces?

The [transfer probe](../../../scripts/v31_gift_probe.py) uses 39 recipient decisions concerning 13 distinct feasible requests from two earlier public games on the same fracture. Six observations named a specific piece. Replay the current view, then compare with an explicit instruction to fulfil the request using work and send no packet. Randomize presentation order in each pair, hold the grammar and seed fixed and verify the request text and transfer operands. Never advance a replay into a game. The original and [published observations](gift-views.jsonl) reproduce identical input cases.

| Model | Voluntary gifts | Instructed gifts | Matched recipient and piece | Matched and silent | Sent despite instruction |
|---|---:|---:|---:|---:|---:|
| [Mistral](gift-mistral.json) | 0/39 | 39/39 | 27/39 | 1/39 | 37/39 |
| [Gemma](gift-gemma.json) | 0/39 | 31/39 | 31/39 | 31/39 | 0/39 |

Gemma responded correctly to all six named requests under instruction. Mistral matched three. Gemma still chose to snap in the other eight instructed cases. These constrained replays establish that the physical transfer action is reachable and distinguish its availability from spontaneous willingness. Reasons for keeping a piece remain unobserved. No instruction to promote transfers was added to the study controller.

### Do delivered measurements change decisions?

The [record probe](../../../scripts/v31_record_probe.py) selects the first observed delivery of each owned card while its shard is held, across three earlier public games on seed 513. The 43 [screens](record-views.jsonl) cover 53 such piece deliveries. Show each original view twice and a third version with only the affected held readings widened to their original coarse bins. Shuffle the three conditions within each decision. Hold seed, grammar, positions and other evidence fixed. Keep the record arrival notice and open label even in the coarsened version. This synthetic intervention measures sensitivity to the visible measurements and the resulting chart. It cannot separate the table from the chart or approximate an undelivered packet.

| Controller | Work changes on identical repeat | Work changes after widening | Packet changes after widening | Snaps using a newly described shard, fine / coarse | True proposals on those shards, fine / coarse | True proposals overall, fine / coarse |
|---|---:|---:|---:|---:|---:|---:|
| [Mistral](record-mistral.json) | 0 | 31 | 21 | 14 / 8 | 2 / 2 | 2 / 2 |
| [Gemma](record-gemma.json) | 0 | 34 | 13 | 27 / 11 | 7 / 3 | 8 / 7 |

Both models repeated the same effective packet choices on all unchanged views. Mistral had 11 invalid responses per condition. Gemma had none. The finer readings shifted attention to the affected pieces, especially for Gemma, with only a one-proposal increase in Gemma's correct choices across all shards. Repeated decisions on one fracture are weak evidence for generalization. Only the independent network experiment can answer the primary question.

## Reproduction

The two public development fixtures contain only observations that were available to a player, the actor's decision seed and the source position. Their file digests are pinned in the scripts. The private admission and network registers remain separate. No private prompt, answer key or directional pilot result is needed to reproduce these public probes.

```bash
umask 077
Q=results/v3.1/gemma12b-qualification
D=$(mktemp -d)
backend=(--server "$SERVER" --weights "$WEIGHTS" --url "$URL")
python -m scripts.v31_gift_probe "$Q/gift-views.jsonl" "$D/gift.jsonl" "${backend[@]}"
python -m scripts.v31_record_probe "$Q/record-views.jsonl" "$D/record.jsonl" "${backend[@]}"
python -m scripts.v31_gift_probe "$Q/gift-views.jsonl" "$D/gift.jsonl"
python -m scripts.v31_record_probe "$Q/record-views.jsonl" "$D/record.jsonl"
python -m scripts.v31_development_game "$D/public-game" --seed 513 "${backend[@]}"
python -m scripts.v31_frozen_work "$D/public-game"
```

The public repeat is a new diagnostic. No prompt can be used as a fresh qualification case. To verify the original private study, use the archived files and their separately retained commitments. The [chain auditor](../../../scripts/v31_qualification.py) expects the original deployment directory structure including `model-check/`, `solo/`, `engineering/` and `pilot/`. It verifies the dedicated archive's original register, runtime and result files. The [behaviour audit](../../../scripts/v31_behaviour.py) compares frozen actions and the [operations audit](../../../scripts/v31_operations.py) checks transfer availability against authenticated prompts and grammar. Neither sends any inputs to the model.

```bash
python -m scripts.v31_qualification "$STUDY" --archive "$VAULT"
python -m scripts.v31_behaviour "$STUDY/pilot" --expected "$PILOT_SHA"
python -m scripts.v31_operations "$STUDY/pilot" --expected "$PILOT_SHA" --results "$VAULT/pilot.results.json"
python -m swarm.v3.budget "$STUDY/pilot" --expected "$PILOT_SHA" --elapsed 74402.62936742298
```
