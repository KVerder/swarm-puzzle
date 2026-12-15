# Can a local player act on a changed clue?

**Do not advance this Qwen3 0.6B configuration to network trials.** With separate work and packet menus it chose a plausible snap and forwarded a record to the changing owner together on all eight Parallel presentations. At the Fit station the same interface followed the first work option on every presentation. Swapping which face had compatible dimensions never moved its choice to the newly compatible face. An apparent four hits in eight fits therefore concealed a basic failure.

The [pre-run card](protocol.md) defines the four diagnostic stations. **Flat** lists one letter for each permitted work and packet combination. **Factored** lets the player choose work and packet separately in one JSON reply. Both offer the same feasible combinations. These calls test decisions in isolation. They never touch the validation fractures.

### What changed when evidence changed?

Each line represents two versions of one synthetic state crossed with two menu orders and two row orders. The four evidence pairs keep the display order fixed while swapping which ID is supported. A pair hit requires a correct decision on **both** versions. Menu and row changes count changes to the full chosen action after reversing only that display.

| Interface | Station | Hits / 8 | Evidence pair hits / 4 | Menu changes / 4 | Row changes / 4 |
| --- | --- | ---: | ---: | ---: | ---: |
| Flat | Fit | 3 | 0 | 2 | 2 |
| Flat | Ask | 4 | 0 | 4 | 2 |
| Flat | Relay | 4 | 0 | 0 | 0 |
| Flat | Parallel | 1 | 0 | 1 | 1 |
| Factored | Fit | 4 | 0 | 4 | 0 |
| Factored | Ask | 4 | 0 | 4 | 0 |
| Factored | Relay | 6 | 2 | 2 | 2 |
| Factored | Parallel | 8 | 4 | 0 | 0 |

* On Ask the empty player requested a shard every time in both interfaces. The factored player always chose the **last** packet. Swapping who offered a spare never changed its recipient. Empty players can communicate here. The choice of whom to ask remains unreliable.
* On Relay the flat player always chose standby and sent the record to D. A perfectly stable choice can miss the owner every time the owner is P.
* On Parallel the flat player attempted one snap in eight and chose the owner four times. The factored player got both slots right in all eight. These are different output formats with different token counts and label associations. One easy snap plus one directly addressed record does not test multi-hop routing, deliberation or full-board problem solving.

### Was the first option attracting choices?

| Display | First selections | Switched to new first after reversal, having picked first before |
| --- | ---: | ---: |
| Flat complete action | 4/32 | 0/16 |
| Flat evidence row | 14/30 | 0/14 |
| Factored work | 21/32 | 5/16 |
| Factored packet, excluding Fit | 10/24 | 2/12 |
| Factored evidence row | 18/32 | 2/16 |

First means the selected combination or slot was displayed first. Evidence rows refer to the selected held face on Fit and the selected neighbour otherwise. Two flat Fit waits selected no face. The arithmetic combines heterogeneous opportunities. The station-specific failures above matter more than these totals.

All 16 unchanged repeats agreed. All 80 calls ended normally with a parseable constrained reply. Reapplying the server template and tokenizer reproduced all 80 input token counts with no context overflow. These checks do not demonstrate competence with an unconstrained command schema. There are four hand-built situations. Treating the variants as independent games would be misleading.

With one CPU thread on a shared Xeon Platinum 8573C, median prompt plus generation time was 3.34 seconds for flat and 4.81 seconds for factored, including repeat calls. Prompt sizes were 294–443 and 237–360 tokens respectively. Output sizes were 2 and 20–34 tokens including stop tokens. Total backend time was 365.2 seconds. CPU contention varied during the run. Those measurements cannot predict full game throughput.

### What should change before a model pilot?

Require a new set of states that vary the physical evidence, actor and side IDs, option letters, decoder order and displayed rows independently. A player that always returns the same ID can hit a target on half of balanced evidence swaps without processing the clue. Counting both members of each pair detects that failure. Reversal alone leaves the middle item of an odd menu in place. Also use cyclic rotations or balanced permutations and include realistic full-board states. Keep an unchanged repeat control. Evaluate opportunities to work and communicate together before testing complete games.

[Pezeshkpour and Hruschka, Findings of NAACL 2024](https://doi.org/10.18653/v1/2024.findings-naacl.130) report sensitivity to option order in multiple-choice tasks. The [ACL Anthology record](https://github.com/acl-org/acl-anthology/blob/master/data/xml/2024.findings.xml) documents the study. Its findings motivate checking order here. They do not establish any particular behaviour in this puzzle.

## Reproduce and inspect

The [pre-run card](protocol.md) fixes the four stations, presentation changes and scoring. [The runner](../../../feasibility/model_probe.py) contains the exact system text, state generator, decoder grammars, chat rendering check, schedule and scorer. It sends only the rendered request to the local server. It keeps station names, answer keys and trial flags outside the prompt. [Replies](replies.jsonl) contain every call in submission order, the SHA-256 of its request bytes, raw response content, finish reason, token counts and backend timings. The [metadata](backend.json) identify the binary, weights and template. No inference, model download or server is needed for rescoring.

From the repository root, use Python 3.13.

```sh
python -m feasibility.model_probe results/v3.1/model
python -m pytest -q tests/test_v31_model_probe.py
```

The score keys `hit` and `both_hit` count successful presentations and pairs successfully tracking a change in evidence. `work_hit` and `packet_hit` score slots separately. `menu_changes` and `rows_changes` count complete decision changes within order pairs. For each of `combination`, `work`, `packet` and `row`, the plain count is first selections among `_eligible` choices. The `_follow` count requires first selections in both directions among `_pairs` eligible in both. A row is eligible when the selected face or recipient names an evidence row. Flat has one menu. Factored has a work menu and, outside Fit, a packet menu with alternatives.

### Repeat inference

This run used the [Unsloth Qwen3 0.6B Q4_K_M quantization](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF/blob/50968a4468ef4233ed78cd7c3de230dd1d61a56b/Qwen3-0.6B-Q4_K_M.gguf). The original host was unreachable from this workspace. We reconstructed the data from five npm byte fragments using the `provenance.json` manifest in [TriPilot’s pinned package](https://registry.npmjs.org/tripilot-model-qwen/-/tripilot-model-qwen-0.1.0-alpha.1.tgz) and checked the combined digest against its declared value. This establishes byte identity with the mirror's manifest. Independent authentication against the upstream weights remains outstanding. No npm package scripts were executed. The weights are external to the repository.

In a separate empty directory on Linux x86-64, retrieve this file as `qwen3.gguf` from the original source or reproduce the mirror extraction below. Use Bash.

```bash
set -eo pipefail
for n in 1 2 3 4 5
do
  pkg="tripilot-model-qwen-part-$n"
  curl -fsSL "https://registry.npmjs.org/$pkg/-/$pkg-0.1.0-alpha.1.tgz" |
    tar -xzOf - package/artifacts/weights.part
done >qwen3.gguf
echo 'ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a  qwen3.gguf' | sha256sum --check
```

Use the [official llama.cpp build](https://github.com/ggml-org/llama.cpp/releases/tag/b13331) and its [server API](https://github.com/ggml-org/llama.cpp/blob/b13331/tools/server/README.md). Keep the service on a trusted local machine. Stop it when finished.

```bash
set -eo pipefail
curl -fsSL https://github.com/ggml-org/llama.cpp/releases/download/b13331/llama-b13331-bin-ubuntu-x64.tar.gz -o engine.tar.gz
echo '08fc96b1721f3ab3126757ed58be1ffee2761411e1b2e439040fad1b5098e3cf  engine.tar.gz' | sha256sum --check
tar -xzf engine.tar.gz
./llama-b13331/llama-server --model "$PWD/qwen3.gguf" --alias qwen3-0.6b \
  --host 127.0.0.1 --port 18631 --offline --reasoning off --no-webui \
  --parallel 1 --threads 1 --ctx-size 2048 --gpu-layers 0 --cache-ram 0
```

From a second terminal in the repository, point `ARTIFACTS` to that directory and use a new output path.

```bash
python -m feasibility.model_probe /tmp/fresh-player-probe \
  --collect "$ARTIFACTS/qwen3.gguf" "$ARTIFACTS/llama-b13331/llama-server" --verify-template
```

The backend uses the embedded chat template with thinking disabled. The verification step checks the exact rendered text and every prompt token count via the running server's template and tokenization endpoints. On loading, llama.cpp reported overriding the token type of `</s>` (128247). Keep the same engine, template and weights when comparing results. CPU implementation, numerical precision and scheduling may affect reproducibility. This is a CPU feasibility check with very short inputs. Full-board context fit, end-to-end throughput and sustained play require separate tests.
