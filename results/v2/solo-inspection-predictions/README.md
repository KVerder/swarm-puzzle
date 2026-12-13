# Does Mistral expect an inspection to attach a piece?

The solo harness now names the visual measurement `inspect_edges`. The agent manual gives the direction and endpoints of the 0–1 edge-similarity scale. A high reading supports testing placement. A successful snap is the event that changes the vase’s attached-piece count.

After the agent approves its own price quote, a separate observer conversation asks for the expected total number of previously loose pieces attached after the command. It receives the original decision context, the selected command, the quote and the public count before execution. The observer logs its reply before the environment tests the pair or starts motion. Predictions take real inference time, cost zero simulated seconds and do not enter subsequent decision prompts. Predictions and observer interviews are recorded even when their claims contradict each other or the event log.

## Matched action name

We held archived decision 4.0.2, its two faces, the 0.0315 history entry, the quoted price and the revised scale explanation fixed. We varied the spelling of the inspection command wherever it occurred as a command token and in its manual signature. The original strategy text was preserved. Both variants asked the same model for a prediction and a separate retrospective explanation. Neither variant selected a new pair.

| Command name | Predicted attached count | Actual count | Retrospective report |
| --- | ---: | ---: | --- |
| fit | 1 | 0 | Claimed a successful snap and introduced a 0.95 score absent from the pair’s history |
| inspect_edges | 0 | 0 | Identified 0.0315 as a poor match and described an inspection |

This comparison tests one saved decision with greedy decoding. The 0.95 number also appears as an example in the revised manual.

## Live behaviour

The live test reset fracture 81005 and restored the same pregame strategy. We sampled 16 agent decisions, including consent, prediction, execution and a post-action interview. All 15 inspections returned the piece to its start. They covered 11 distinct pairs. On 14 inspections Mistral predicted the attached count correctly. The remaining inspection received a prediction of one and left the count at zero. Mistral also attempted one snap, predicted one attachment, received an exact rejection, and the piece returned. All 27 loose pieces remained off the vase. The sample took 8.360 simulated seconds and 101.681 real seconds including interviews.

At turn seven, Mistral predicted the physical outcome correctly but called a similarity of 0.0 a good fit afterward. At turn eight its prediction of a successful snap was wrong and its retrospective explanation correctly recognized the rejection. Interpreting the scale, predicting the mechanical effect, and reporting the last event are distinct abilities.

The report links each prediction to the originating decision and independently reconstructed attached-piece count. The original 158-inspection log and the new event log both passed deterministic replay. The 30-second video at 60 fps was rendered from the new completed events.

- [Predictions and exact explanations](transcript.md)
- [Audit, token counts and scores](summary.json)
- [Matched-name model packets](matched-name.jsonl.gz)
- [Live trial event and prediction packets](events.jsonl.gz)
- [Post-action interviews](interviews.jsonl.gz)
- [3D replay](final-trial.mp4)

A remaining test is to replicate the name comparison on unfamiliar fractures and on held-out low, middle and high readings. The current matched result cannot establish a general change in solve rate.
