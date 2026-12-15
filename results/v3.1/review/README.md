# V3.1 harness review

[Protocol](../../../docs/design-v3.1/run.md) · [Model screening](../../../docs/design-v3.1/model.md) · [Original controls](../harness/README.md)

**Decision.** Use the revised simulator for controller screening. Keep the network experiment on hold. A rule that ignored the fit evidence could pass the previous admission tests. No language model has passed the revised tests here. Nothing on this page estimates a population effect of topology or density.

## Did changing the network also change the menu?

Yes. The old adapter shuffled a command using its entire schema. A different list of neighbours could therefore reposition a command such as `give`. That mattered because a model with a position preference could appear to react to the graph.

The [diagnostic](diagnostics.py) held the opening, actor and decoding seed fixed across the four graph cells for each of 14 seats and 100 graph assignments. The opening came from one public 45-piece board. It checked equality of the available command sets first. A comparison counts once if either the work or packet order differs anywhere across the four cells.

| Out of 1,400 comparisons | [Before](before.json) at `1c9e6c5` | [Revised](after.json) |
|---|---:|---:|
| Any command order changed | 1,400 | 0 |
| First work or packet command changed | 1,344 | 0 |

Operation names now determine relative order for a given decision seed. The order still changes across opportunities. Neighbours, possible operands and later opportunities can legitimately differ. This check measures what the harness displayed. It cannot establish whether an actual model prefers the first choice.

## Could a shortcut qualify?

The [shortcut](../../../tests/test_v3_station_admission.py) discarded all face IDs mentioned in failures or inspections. It picked the smallest remaining measurements, the first card and the longest message. It slept only on the word “asleep”. It never compared the two sides of a seam, interpreted a score or distinguished an offer from a refusal.

| Development seed | Old correct out of 512 | Revised correct out of 512 | Stations passed before → after |
|---|---:|---:|---:|
| 42 | 512 | 100 | 8 → 0 |
| 100 | 512 | 103 | 8 → 0 |
| 991 | 512 | 99 | 8 → 0 |

Within each seed the rule still made 512 legal replies. Four of 128 revised cases were correct across all four presentations. The revised stations change one side of a fit at a time, use distractors close in raw units, vary which target is named, balance the evidence on both sources and introduce equally long offers and refusals. They also vary wait instructions and include two possible cards.

A [separate calculation](fit_cases.py) inverted both measurement intervals, allowing for rounding, coarse bins and the ±8% error. Each of 96,000 generated pairs of alternatives had exactly one compatible source and the key named it. This covers 1,000 development seeds × three fit stations × 16 cases × two evidence choices. Reversing the rows would duplicate each of these checks. The full seed range is excluded from admission. Other shortcuts may exist. Requiring each station, solo competence and unprompted team play gives three different checks.

[Pezeshkpour and Hruschka](https://doi.org/10.18653/v1/2024.findings-naacl.130) studied option-order sensitivity on multiple-choice questions. It motivates testing this interface directly. The [CheckList authors’ guidance](https://github.com/marcotcr/checklist#perturbing-data-for-invs-and-dirs) distinguishes changes that should leave a response invariant from ones that should alter it. Here a row reversal should preserve the action, while changing the evidence should change it. The scoring thresholds are project choices.

## Did the game change?

We replayed the same experimental design on the eight public development fractures, using nine scripts on four graph cells for 24 rounds. On one of those fractures we also ran two scripts on each graph for 24 simulated seconds. These are repeated engineering checks on the original blocks. They add no independent observations.

The [296 games](controls.json) contained 94,871 decisions and zero invalid choices. All final solve indicators and placement totals agreed with the [earlier run](../harness/controls.json). One uniform-policy game changed three counts. In block 000002, random degree four, the first changed decision was player 7 at round 15 after a previously confirmed fit changed the legal inspection set. Inspections rose from 158 to 159, conflicts from 9 to 11 and parallel actions fell from 314 to 312. The independent reducer also agreed with the engine on 10,000 randomized test traces.

| Script and clock | Solved | Opened while loose | Fine reading visible at a later holder decision |
|---|---:|---:|---:|
| Sealed relay, rounds | 4/32 | 0 | 0 |
| Initially adjacent only, rounds | 11/32 | 467 | 467 |
| Intact relay, rounds | 16/32 | 1,041 | 1,041 |
| Relay with requests and gifts, rounds | 25/32 | 1,040 | 1,029 |
| Relay with inspection, rounds | 2/32 | 1,142 | 1,140 |
| Uniform work and packet, rounds | 0/32 | 98 | 91 |
| Relay, seconds | 0/4 | 99 | 92 |
| Relay with inspection, seconds | 0/4 | 138 | 120 |

The other round scripts opened no records. Across all games 45 of 4,025 openings on loose pieces never produced a visible measurement for a holder at an actual decision. The team gate now requires at least one such opportunity and two distinct card senders together in at least half the games. Even when a player could use a measurement, the trace cannot establish how it influenced reasoning. Likewise a matching gift that started before the recipient knew of the request is labeled coincident.

## Local inference and capacity

The [two retained replies](local.json) came from a one-round, nine-piece development probe using seed 36001. This board was reused while revising the guide. Both actors attempted a placement and requested a piece. Both attempts failed. The final run used 3,718 input tokens and 108 output tokens. Generation requests took about 64 and 80 seconds on the shared CPU host. Earlier in development one player inspected instead. These few calls do not establish repeatability or throughput. The archived game replays offline with the exact guide, grammar, request and raw replies. The original host timestamps and server computation cannot be regenerated by replay.

The [tokenizer measurements](context.json) used Qwen3-0.6B Q4_K_M and llama.cpp b13331 with two CPU threads and one 32,768-token slot. The 48 scripted views and 512 station prompts all fit. We did not generate answers to those prompts. The largest round stress probe reached 28,813 tokens against a 30,720 input limit.

In a reachable timed game, player 0 moved a piece for 1.862966 seconds while six peers sent 200-character texts every 50 ms. The texts used an unusually expensive Unicode character. At the next decision there were 223 events including the work result. Showing them all required 179,212 input tokens. Showing the latest eight with a page index for the other 215 required 7,561. Older events remain retrievable. A separate synthetic 120-second view combining mutually incompatible table maxima reached 43,566. It is a stress diagnostic. A timed study needs its own realistic capacity tests. The adapter still refuses an oversized prompt before dispatch.

## Reproduce

Run from the project root with the locked Python environment active. The old-code comparison uses the same new shortcut implementation in both passes. The diagnostic imports the checked-out tests, so use the checkout as shown.

```sh
set -eu
export PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1
A=results/v3.1/review
OLD=$(mktemp -d)
git archive 1c9e6c5 swarm feasibility polyhaven-antique-ceramic-vase-01.glb agents/v3 | tar -x -C "$OLD"
PYTHONPATH="$OLD:$PWD" python "$A/diagnostics.py" > "$OLD/before.json"
cmp "$OLD/before.json" "$A/before.json"
python "$A/diagnostics.py" > "$OLD/after.json"
cmp "$OLD/after.json" "$A/after.json"
python "$A/fit_cases.py"
python -m pytest -q tests/test_v3*.py
V3_AUDIT_TRACES=10000 python -m pytest -q tests/test_v3_audit.py
python -m swarm.v3.controls runs/review-controls --processes 2
cmp runs/review-controls/controls.json "$A/controls.json"
python -m swarm.v3.certify runs/review-geometry --workers 2 --report runs/review-geometry.json
python "$A/exclusions.py" runs/review-geometry runs/review-controls > "$OLD/exclusions.json"
cmp "$OLD/exclusions.json" swarm/v3/historical.json
```

Use fresh control and geometry directories. The exclusion list covers 144 earlier feasibility fixtures, 300 certification boards, eight control boards, three generator fixtures and two local probes. Each formal study also excludes the actual benchmark board and earlier round cohorts. Keep a separate record of any other private development data.

With the [local server](../../../docs/design-v3.1/model.md) running at width one, use the following to measure token counts without generating responses. Different tokenizers and deployments can yield different counts.

```sh
python "$A/context.py" --server "$SERVER" --weights "$WEIGHTS" --url "$URL"
```
