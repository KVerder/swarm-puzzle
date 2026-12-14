# Team messaging protocol check

The original five-agent, 53-shard ring game reached its wall deadline after 471 decisions and 5.165 simulated seconds. It attached zero of 50 loose shards. The original event stream, including 437 comparison-request deliveries, replayed exactly with the archived protocol and the pinned fixture.

On the same decisions, the new request schema retained all 18 comparison requests for which an identical thread was absent. It removed all 419 exact repeats while their threads were open. The sender could still choose a different neighbor, source or optional target, inspect locally, or send a free-form message. This check evaluates which historical choices remain legal. The model could use those turns for other requests or actions.

All 471 compacted histories expanded back to the original public histories. Tokenizing the original system and user message bodies gave 5,282,983 tokens. Changing only the history encoding and adding its decoding instructions gave 3,482,110, a 34.1% reduction. This omits chat framing, the separate response schema, and changes to the inbox and system instructions. It measures input size, not live throughput. [Counts](archive-check.json)

The frozen probe prepares the same two-agent ten-shard state with one open-ended request under each protocol. Mistral then makes a fresh choice under each. Separate games start from the same fracture, deal, graph, seed and fixed initial search plan. Each receives six decisions across both agents. These games test the interface over a few turns. They have too few decisions to estimate solve probability. The Mistral service was isolated and CPU-only so the ongoing ring series could use the GPU.

Both frozen responses refined the open request for face `3.1` by naming target `9.1`. In the six-decision games, the original harness delivered five requests, including two repeats of open threads. It completed zero comparisons. The updated harness delivered three distinct requests, and one agent accepted a request and measured a fit of 0.0. Neither game produced a snap or placement. CPU gameplay took 267.4 and 260.1 seconds respectively. One short game per protocol cannot establish a speed or solve-rate improvement. [Scores and choices](live-check.json) · [Recorded prompts, replies and events](live-evidence.tar.gz)

The five-agent replacement series starts from game one on the original ten fractures, with fresh strategy notebooks. The user stopped the original series during its second game at 4.231 shared seconds, with zero new placements. It retains its partial observer and model logs under workbench run `4dafbf0c698b47e2a0d8f31cae356c92`. The replacement has its own ledger under `7bedefe1adbc41af9ad747b27758de54` and pins messaging revision 2. Both use a 600-second shared simulation ceiling and a 25-minute real gameplay budget per game.

To repeat the checks using the checkout's environment, run the following from the repository root. The bundle argument names a fixture directory with public and owner-only private subdirectories outside the checkout. The host argument names the isolated pinned Mistral service.

```sh
.venv/bin/python -m scripts.check_threaded_messaging /path/to/original/trial-01.jsonl
.venv/bin/python -m scripts.probe_threaded_messaging /path/to/10-shard-bundle /path/to/new-output --host http://127.0.0.1:11438
```
