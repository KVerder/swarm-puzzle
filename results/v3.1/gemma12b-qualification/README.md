# Gemma 4 12B qualification for the V3.1 network study

[Controller fe6576a](https://github.com/KVerder/swarm-puzzle/commit/fe6576ad00a5c6b9d93c8f49ebefc90bfcf9ab65) · [Player guide](../../../agents/v3/README.md) · [Study rules](../../../docs/design-v3.1/run.md) · [Admission protocol](../../../docs/design-v3.1/model.md)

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
