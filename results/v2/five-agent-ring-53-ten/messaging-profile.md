# Game 1 messaging profile

The sample starts at the first gameplay decision and ends after the batch containing decision 370 in workbench run `4dafbf0c698b47e2a0d8f31cae356c92`. Five Mistral agents played on a ring with 53 shards. Planning, reflection and rendering fall outside the sample. Four admitted actions were still in flight at the endpoint.

| Measurement | Observed |
|---|---:|
| Elapsed real decision time | 1,018.9 s |
| Shared simulated time | 4.115 s |
| Model prompt evaluation | 853.9 s |
| Model output generation | 137.7 s |
| Delivered comparison requests | 336 |
| First deliveries / reminders on existing requests | 17 / 319 |
| Completed edge comparisons / exact vase fits attempted | 2 / 0 |
| Model prompt evaluation and generation for the 319 reminder decisions | 875.5 s |

Real elapsed time uses the last response timestamp less the estimated first call start. Ollama reported one inference slot. Durations for prompt evaluation and generation can therefore be added across requests. Summed client latency includes overlapping queue waits. Reminders took 88.3% of model processing in this window. An agent choosing another action in the same turn would still incur inference cost.

## What agents could see

For every completed comparison request, match its decision ID to the sender's pre-action observation. Look in `outgoing_requests` for the same request kind, recipient and ordered face list, including whether the sender specified a target. All 319 reminders matched an existing visible request with the same request ID. None of the 17 first deliveries matched. The classifier required only the sender's public state. Local inspection was available on all 319 reminder turns. A recipient-side action to accept an incoming comparison was also available to the actor on 242 of them.

Four agents entered two exclusive 600-second agreements. They could inspect or end their agreements, and an active agreement excluded vase snaps. These long commitments and repeated reminders are separate behavioral effects.

## Next protocol test

1. Represent each open comparison as one thread. Re-submitting the exact same request refers to its existing ID. Put a deliberate reminder behind an explicit command that names that ID. A different face, target or neighbor creates a different request. Free-form communication stays available on every permitted link.
2. Project one current status per thread into the inbox. Keep every original delivery, receipt, update, expiry and timestamp in the observer log. Show the pending request and the actions available while waiting in the sender's decision prompt. Deliver updates available at the same decision point in a single observation, preserving their order. Let an agent explicitly subscribe to a reply or expiry while it continues local work. If it elects to wait, wake it on a relevant change. The scheduler must advance to the next event or expiry even if everyone waits. A later receipt cannot be visible to an earlier action.
3. Measure decisions on matched frozen observations with and without that interface. Then compare fresh, same-seed games. Record distinct requests, intentional reminders, acceptance, completed comparisons, snaps, physical progress per real minute and input tokens. Check that evidence still reaches its intended recipient and agents can still relay, revise or decline. Hold the simulated message cost fixed. A global send quota would change communication capacity as a function of the number of neighbors.
4. Test prompt compression as an independent factor. In an offline prototype, identical command and receipt templates were stored once, with the original decision IDs and event IDs supplied for each occurrence. All 370 histories decoded to the original objects. With a decoding legend, the pinned Mistral tokenizer counted 28.4% fewer tokens across system and user message bodies, and 43.2% fewer over the last 25 decisions. This excludes chat framing and the separate JSON response grammar. Live speed and the model's ability to interpret the format still need measurement.

The completed game subsequently supplied all 471 decisions for the [implemented protocol check](../threaded-messaging/README.md).
