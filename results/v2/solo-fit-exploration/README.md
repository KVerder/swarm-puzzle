# Does Mistral use its previous inspection result?

On archived game five, Mistral paid for 158 inspections of face 0.0 against face 2.0. The first was new and 157 were repeats. Each returned 0.0315. The exact proposal, price approval, system manual, and user observations for decision 4.0.2 are in turn-002-transcript.txt. The JSON exchange also contains the output grammar and inference settings.

## Matched observation

We reset fracture 81005 and replayed the same saved pregame strategy on the original and revised harnesses with the same Mistral weights, sampling settings, geometry, and scoring. The diagnostic sampled 16 decision opportunities per condition. Each time an action completed, an independent conversation fork received Mistral’s decision context, its selected command, the elapsed simulated seconds and the public result. The observer asked for a brief explanation of the choice and the effect. Interviews were logged separately and never entered subsequent decisions, game memory or the simulated clock. Real time includes inference for interviews. The first exploratory control had a cold-start timeout and 15 completed actions. It is archived separately as original. The complete matched control is warm-original.

| Condition | Paid inspections | Unique pairs | Rechecks | Snaps | Attachments | Simulated seconds | Real seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 16 | 1 | 15 | 0 | 0 | 6.353 | 44.861 |
| Revised | 16 | 12 | 4 | 0 | 0 | 6.353 | 53.434 |

All 16 original decision requests matched their archived counterparts exactly. All 16 control explanations claimed pieces had attached. One claimed a previous reading of 0.95 on the first turn, before the first measurement. On the revised harness Mistral chose whether to inspect something new or recheck. The grammar enforced its selected intent using the agent’s own previous measurements. Mistral supplied both face IDs. Its choice of 0.0 as the source for every inspection explains the limited variety of motion. The physical planner charges inspection of the selected loose piece at its current location. The largest revised reading was 0.1963. No paid inspection measured a sibling pair.

The revised treatment bundled the intent grammar, a clearer description of inspection, and a quote showing the prior score when one existed. This experiment measures their combined effect. Deterministic event replay, original operand attribution and per-action price verification passed for both samples. The historic raw events label the sample cutoff wall_deadline. The sample size and actual end condition are in each summary. The runner now distinguishes this cutoff as sample_complete.

## Observer cross-check

On the archived second action, withholding the latest receipt’s reading still yielded a report of the earlier 0.0315. Supplying an explicit physical receipt saying the piece returned to its start and zero pieces attached still elicited a claim of successful attachment. These responses demonstrate that Mistral can retrieve the reading on this example and can contradict an explicit state change. They cannot establish its internal reason for approving any particular action.

observer-transcript.txt contains the observer questions, public receipts and answers. The compressed logs contain exact model packets. observer-trial.mp4 shows the revised 16-action trial. The original full-game replay is in ../solo-five-quoted/final-trial.mp4.

## Open experimental question

A same-state comparison varying just the action label (fit versus inspect_edges) would test whether the everyday meaning of “fit” encourages Mistral to report an attachment. A prediction of the number of pieces that will be attached, collected before execution in a separate conversation fork, would distinguish an incorrect prediction from an incorrect retrospective explanation. Source-face diversity, snap attempts, correct placements, and completed solves remain separate outcome measures.
