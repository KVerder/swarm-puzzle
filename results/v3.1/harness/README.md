# Full-harness engineering checks

[Execution protocol](../../../docs/design-v3.1/run.md) · [Model admission](../../../docs/design-v3.1/model.md) · [Power](../../../docs/design-v3.1/power.md)

These data exercise the V3.1 implementation frozen at `ab93db8`. They are public development material. Neither the eight control fractures nor the model probes qualify for pilot or confirmation. The subsequent execution-range option only changes which full blocks a job processes. Since the register hashes the source, replay old journals with their original code.

## What the network let scripts do

Each of eight independently generated vases was played on each of four graphs under nine scripted controls. Each game began with three anchors and 42 loose shards. Each had 24 rounds. Controls received the same projections as the model. The ledger and second reducer checked each game. [Individual outcomes](controls.json) omit private SQLite journals. The total placed column has a maximum of 1,344 per row.

| Control | Completed out of 32 | Total placed | Records opened while loose |
|---|---:|---:|---:|
| First displayed legal placement | 0 | 36 | 0 |
| Uniform legal placement | 0 | 20 | 0 |
| Uniform legal work and packet | 0 | 9 | 98 |
| Silent dimensional matching | 4 | 1,104 | 0 |
| Same relay with sealed records | 4 | 1,104 | 0 |
| Same relay with only initially adjacent records readable | 11 | 1,213 | 467 |
| Relay with intact records | 16 | 1,297 | 1,041 |
| Relay plus requests and gifts | 25 | 1,311 | 1,040 |
| Relay with inspection before trying a fit | 2 | 1,035 | 1,142 |

In 12 matched games intact relay solved and sealed relay failed. There were zero reversals, four joint successes and 16 joint failures. Against initially adjacent records, seven games changed to success and two changed to failure. The run checks that each packet schedule matches over the common prefix, including the earlier terminal round. The shorter game has no observations after that point. All four silent trajectories agreed for each fracture. These are mechanism checks.

The exchange script made 97 gifts and sent a packet alongside admitted physical work 2,748 times. It changed both allocation and behaviour. Its higher completion fraction does not identify a causal effect of gifts alone. With intact relay, M4, M6, R4 and R6 solved 2, 3, 6 and 5 out of eight. With exchange, those counts were 7, 5, 7 and 6. The apparent topology difference depends on policy. The tiny number of independent vases and exploratory choice of scripts preclude generalizing these rates to the intended model.

### Same opening, different clock

On the first fracture we also ran relay and inspect on all four graphs with a diagnostic 24-second cutoff. Neither completed. Inspect attached 106 of 168 pieces and relay attached 38. Inspect issued 1,147 local measurements. The eight physical games had 2,004 decisions. Together with 92,867 decisions in 288 round games this gives **94,871 decisions with zero invalid slots**. Comparing this one case with the table above does not quantify a population effect of time. Choose a physical cutoff on separate calibration data.

## Local model

The [two actual responses](local.json) came from Qwen3-0.6B Q4_K_M running locally on llama.cpp b13331. The CLI prepared a fresh nine-piece development board, two seats, a single round, seed 64. Each actor requested a piece from the other. One attempted a public placement and the other attempted a bench join. Both work choices were legal and both failed. The two inputs totaled 3,365 tokens and the outputs totaled 120. Host inference took about 191 and 157 seconds with one CPU thread during competing test jobs. This measures a heavily loaded smoke run, not sustainable throughput. Offline verification after server shutdown reproduced the report, including its seals.

An earlier two-player integration probe on a different board also produced two requests alongside a snap and an inspection. Neither brief probe tests solving competence. The [previous small-model evidence failure](../interface/README.md) is a reason to screen a stronger candidate on new stations. This release includes no passed model admission, pilot, confirmatory network estimate or timed model comparison.

The archive test reconstructs the puzzle and replies, checks the exact user turn, grammar, seed, raw decoding and semantic digest, and replays the result. It cannot regenerate the original monotonic timestamps or independently attest the server. The original ledger seal is recorded for provenance.

## Geometry and network checks

The [physical cohort](geometry.json) comprises 100 development puzzles each with 9, 10 and 45 pieces. Of 422 candidate fractures, 122 had disconnected material and were rejected. All 300 accepted fixtures had different grid identities, disjoint from the 144 earlier fixtures. Full-information assembly verified within 24 rounds for every board. The 45-piece schedules took 5–8 rounds, median seven. This is a solvability certificate, never a hint to players.

All 189,269 true actor-pair inspection readings were between 800 and 1,000 inclusive. On the full-size boards, 905,388 of 46,371,206 cross-piece nonmate readings (1.95%) reached 800. For the nearest wrong candidate by fine area and perimeter, 130,030 of 365,288 (35.60%) reached 800. These are latent checks over the generator, including faces a player may never see. A high score alone cannot settle a match.

The smallest full-size contact had area about 0.00000345 mm². In a [connectivity sensitivity check](contacts.json), removing all contacts below 100 mm² retained 10,872 of 13,046 contacts and left all 100 full-size boards connected. Changing eligibility could still change the available actions, difficulty and treatment effects. No threshold was imposed after seeing these results. Physical manipulation would need new tolerances and validation.

[Graph checks](graphs.json) used 1,000 additional block seeds. All 4,000 draws were connected simple 14-vertex graphs with the intended degrees. Exhaustive enumeration of the equal-sized partitions recovered a unique two-edge cut in each modular graph and the same partition across both degrees. All 24 game orders occurred. Mean shortest path was 2.179, 1.835, 1.852 and 1.540 in M4, M6, R4 and R6, respectively. See also the [sampling proof](../networks/README.md).

## Reproduce

Run at the repository root using the locked Python 3.13 environment. Use new directories for the controls and geometry cohort. These commands perform no inference. The certificate digest excludes timing, which varies by host.

```sh
export PYTHONPATH="$PWD"
export OPENBLAS_NUM_THREADS=1
A=results/v3.1/harness
python -m swarm.v3.controls runs/controls --processes 3
cmp runs/controls/controls.json "$A/controls.json"
python -m swarm.v3.certify runs/geometry --workers 2 --report runs/geometry-summary.json
python -c 'import json,sys; a,b=map(lambda x:json.load(open(x)),sys.argv[1:]); assert a["certificate_digest"] == b["certificate_digest"]' runs/geometry-summary.json "$A/geometry.json"
python "$A/contacts.py" runs/geometry > runs/contacts.json
cmp runs/contacts.json "$A/contacts.json"
python "$A/check_graphs.py" > runs/graphs.json
cmp runs/graphs.json "$A/graphs.json"
python -m pytest -q tests/test_v3_live_archive.py
V3_AUDIT_TRACES=10000 python -m pytest -q tests/test_v3_audit.py
```
