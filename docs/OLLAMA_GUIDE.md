# Running the agents on a local Qwen model with Ollama

Goal: trial runs of LLM agents on the home PC (RTX 3080, 10 GB VRAM; 32 GB RAM; Manjaro) with a small open-weights Qwen model served by Ollama. No API key, no per-token cost.

Status (2026-12-10): Ollama works on this PC and `scripts/ollama_check.py` checks that a model can play (one decision at a time, validated by the engine). The LLM agent harness and the 10-round loop are **not built yet**: they need the decisions listed in `TASKS.md`. Section 6 says how they will use this setup.

## 1. What is already on this PC (checked 2026-12-10)

| item | state |
|---|---|
| Ollama server | running as a systemd service, version 0.40.14, binary `/usr/local/bin/ollama` (installed by Ollama's install script) |
| second install | Manjaro package `ollama` 0.40.16 at `/usr/bin/ollama`. The `ollama` command in your shell is the 0.40.14 one, and the client warns about the version mismatch |
| GPU | used: `ollama ps` shows `100% GPU` |
| models | gemma4:12b, gemma4:31b, qwen3.8:27b, mistral, mixtral, mistral-large. **No small Qwen yet.** |

**Tidy up (optional, recommended).** Keep one install. The running service uses `/usr/local/bin/ollama`, which ships its own CUDA libraries (`/usr/local/lib/ollama`), so the simplest fix is to remove the distro copy:

```bash
sudo pacman -R ollama
```

Alternative: use Manjaro's packages only. Install `ollama-cuda` (the base `ollama` package has separate `-cuda`, `-rocm` and `-vulkan` variants, so it most likely has no NVIDIA backend [INFERENCE]), then remove the `/usr/local` install and point the service at `/usr/bin/ollama`. Either way, check afterwards that `ollama --version` prints a single version.

## 2. Pick the model

The current small Qwen line in Ollama is **qwen3.5**. Every size supports tool calling and thinking, has a 256K maximum context, and is Apache 2.0 ([SOURCE](https://ollama.com/library/qwen3.5)):

| tag | download | fits 10 GB VRAM? | use |
|---|---|---|---|
| `qwen3.5:0.8b` | 1.2–1.3 GB | yes | smoke tests of the plumbing only |
| `qwen3.5:2b` | 2.7–3.1 GB | yes | very fast trials |
| **`qwen3.5:4b`** | 3.3–4.0 GB | yes, with room for context and parallel agents | **start here** |
| **`qwen3.5:9b`** | 6.6–7.6 GB | yes, with ~16K context | **real trials** once the 4b works |
| `qwen3.8:27b` (already pulled) | 17–18 GB | no: Ollama splits it between GPU and RAM, much slower | occasional comparison only |

The "download" column is the weight size. The context window's memory (the KV cache) comes on top and grows with `num_ctx` and with the number of parallel requests.

```bash
ollama pull qwen3.5:4b
```
```bash
ollama run qwen3.5:4b "Say hello in five words."
```
```bash
ollama ps
```

`ollama ps` must show `100% GPU` in the PROCESSOR column. A CPU share means the model plus its context did not fit: lower `num_ctx` or pick a smaller model.

## 3. Settings that matter for agents

- **Context length.** Ollama's default is only **4,096 tokens on GPUs under 24 GB** ([SOURCE](https://docs.ollama.com/context-length)). One game observation is already ~1,800 tokens (measured), plus the system prompt, the agent's strategy log, its messages and its history. Set it per request with `options.num_ctx` (the check script does this; default 8192), or for the whole server (below). Start with 8K–16K on the 4b model.
- **Thinking.** qwen3.5 thinks by default ([SOURCE](https://docs.ollama.com/capabilities/thinking)): the reasoning arrives in a separate `thinking` field and can be long. Send `"think": false` for in-round actions (speed). Send `"think": true` for the between-round reflection and planning, where quality matters and time doesn't.
- **Parallel agents.** By default Ollama works on one request per model at a time; others queue (`OLLAMA_NUM_PARALLEL`, default 1 on CUDA ([SOURCE](https://docs.ollama.com/faq))). Each parallel slot needs its own context memory: 4 slots × 8K costs as much as 1 × 32K. Try 4 on the 4b model.
- **Keep the model loaded.** `OLLAMA_KEEP_ALIVE=-1` stops Ollama from unloading it after 5 minutes idle (the reflection phase can be longer).

Server-wide settings go into the systemd service:

```bash
sudo systemctl edit ollama
```

Add these lines in the editor that opens, then save:

```
[Service]
Environment="OLLAMA_CONTEXT_LENGTH=16384"
Environment="OLLAMA_NUM_PARALLEL=4"
Environment="OLLAMA_KEEP_ALIVE=-1"
```

```bash
sudo systemctl restart ollama
```

## 4. Check that the model can play

`scripts/ollama_check.py` builds a real game observation (30-shard puzzle: your shards with their perceived face sizes, the open faces on the vase, your neighbours). It offers the model four tools (`fit`, `snap`, `request_compare`, `wait`), lets it pick one, runs that action in the engine, and reports whether the call was valid and accepted, plus latency and generation speed.

```bash
uv run python scripts/ollama_check.py --model qwen3.5:4b --trials 10
```
```bash
uv run python scripts/ollama_check.py --model qwen3.5:4b --trials 20 --parallel 4
```
```bash
uv run python scripts/ollama_check.py --model qwen3.5:9b --trials 10 --think --num-ctx 16384
```

How to read the output:
- `valid actions accepted by the engine: k/n`: below ~90 % means the model invents ids or ignores the tool format. Try the larger model, `--think`, or a shorter observation.
- `latency per decision` and `decisions/s overall`: this sets how long a round takes (next section).
- the `loaded:` line, or `ollama ps`: the model must be fully on the GPU.

**Measured here with gemma4:12b** (already installed; a stand-in until a Qwen is pulled): 8/8 valid actions; 1.2 s per decision alone; 4 agents at once → 3.3 s each, **~1 decision/s for the whole swarm** (default of one request at a time); prompt ~1,800 tokens; ~150 tokens/s generation. Measure qwen3.5 the same way.

## 5. Time: game clock vs thinking (decided 2026-12-10)

**Thinking does not use game time; it is measured separately.** The simulation waits while an agent waits for its model, so the 10-minute limit is physical time only. Every model call is logged as a `cognition` line in the run log (`World.record_cognition`; `swarm/llm.py`):

| field | meaning |
|---|---|
| `wall_s` | seconds the agent waited, including queueing behind other agents |
| `server_s`, `load_s` | Ollama's own processing and model-load time |
| `prompt_tokens`, `prompt_cached_tokens` | input tokens, and how many came from Ollama's cache |
| `output_tokens` | all generated tokens. **Includes thinking**: measured, the same prompt gave 29 tokens without thinking and 394 with |
| `thinking_tokens_est` | estimate: Ollama reports no separate thinking count (and has no tokenize endpoint here), so output tokens are split by the character share of thinking text vs answer |
| `phase` | `round` (in-game actions) or the reflection/planning phase between rounds |

`analysis.timeline(log)["cognition"]` sums these per agent and per phase. The check script prints the same totals. Measured with gemma4:12b, one decision: **1.2 s and ~30 generated tokens without thinking; 14 s and ~2,900 tokens (~95 % thinking) with thinking.**

## 5b. What this means for the 10-round experiment [INFERENCE]

- An agent makes roughly 300–500 decisions in a 10-minute round at 2× hand speed. With 10 agents and 10 rounds, that is ~50,000 model calls per agent group.
- At ~1 decision/s for the whole swarm, that is ~14 hours per group. So:
  1. The physics clock already waits for the agents (section 5), so a slow GPU makes runs take longer in wall time, not worse in game time. Thinking spend shows up as a separate cost per agent.
  2. Trial with **fewer shards (30), fewer agents (4–6) and shorter rounds** before full runs.
  3. Raise `OLLAMA_NUM_PARALLEL` and use the 4b model to get more decisions per second. Measure it with `--parallel`.
- Determinism: pass `options.seed` and a fixed temperature. Results should then repeat on the same machine and Ollama version, but don't rely on it across GPUs or versions; the run logs record every action anyway.

## 6. How the harness will use this (plan, not built)

- **One Ollama server, one model, N agents.** Each agent is a separate conversation (its own system prompt, strategy log and message history) sent to the same model.
- **Tools = engine actions**: `fit`, `snap`, `remove`, `request_compare`, `accept_compare`, `give`, `send_message`, `wait`. Arguments are integers, validated by the engine as now; an invalid call is returned to the agent as an error.
- **Each turn's observation** is built from the engine: held shards, open faces, inbox, the agent's own recent results, and the time left.
- **Between rounds**: the agent gets its own round summary, reads and rewrites its personal log file, and exchanges a limited number of messages with its graph neighbours (planning phase, `think: true`). Logs are kept in the run folder.
- **Backend interface**: an `LLMBackend` with one `chat(messages, tools, think)` method. Ollama first; the same interface can later take vLLM on a rented GPU or a hosted API, without touching the agents.

## 7. Troubleshooting

| symptom | fix |
|---|---|
| `ollama ps` shows CPU or a CPU/GPU split | smaller model, lower `num_ctx`, lower `OLLAMA_NUM_PARALLEL`; close other GPU programs |
| `unknown architecture` / model won't load | update Ollama (newer Qwen versions need newer releases) |
| no tool call, only text | try `--think`; check `ollama show qwen3.5:4b` lists `tools`; shorten the observation |
| very slow first call | normal: the model is loading (measured 5.4 s vs 1.2 s after) |
| client/server version warning | two installs (section 1) |
