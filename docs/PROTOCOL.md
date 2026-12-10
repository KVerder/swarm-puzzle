# Protocol: iterated rounds with LLM agents (draft for review)

Status: **draft, not implemented.** Every choice marked **[default]** is mine and waits for your decision; everything else was decided by you (dates in `TASKS.md`).

## 1. Unit of the experiment

- An **agent group** = one communication graph + N agents running the same model (`qwen3.5:4b` via Ollama for trials).
- Each group plays **10 tries**. **Only try 10 is scored.**
- No orchestration: the system prompt states the rules, the tools and the goal, with no strategy hints. The prompt is identical for every graph.
- Compared conditions: graphs (empty, ring, small world, lattice, star, complete) × noise level, plus controls (section 8).

## 2. Puzzles

- **[default] A fresh fracture every try** (same vase, same shard count and difficulty, new seed), and a held-out fracture for try 10. Reason: with one fixed fracture, strategy logs could store the answer ("shard 12 goes on 45") instead of a strategy.
- Shard count for trials: 30 (27 free). Shard ids are re-randomised every try (the asset pipeline already does this).

## 3. One try (in-game)

- Physical time cap: **10 minutes**; a try ends early when every shard is on the vase. Hands move at 2× human speed.
- **Thinking takes no game time.** The simulation waits for each model call, and thinking time and tokens are logged separately (`cognition` lines).
- An agent is called whenever it is idle. It receives one observation and answers with tool calls: **at most one physical action plus at most one message** per call (the engine already allows 1 action + 1 message per tick).
- Results arrive only after the physical motion has finished (already built).

### Observation (one per call)

| part | content |
|---|---|
| header | agent id, try k of 10, time left, its neighbours, token budget left (if any) |
| hand | shards it holds: id, perceived face sizes (noisy, per agent), glaze colour |
| vase | open faces: shard, face, perceived size |
| own results | its last 10 fit readings (pair, score), its own placements |
| inbox | messages and compare requests received since its last call |
| strategy log | its own personal log from earlier tries (section 4) |
| notes | its in-try scratchpad (`write_note`) |

**[default]** At 30 shards everything fits in ~2–3k tokens. At 100+ shards the open-face list needs paging (`list_open_faces(page)`); not needed for trials.

### Tools

`fit`, `snap`, `remove`, `request_compare`, `accept_compare`, `decline_compare`, `give`, `send_message(to, text)` (a neighbour or all neighbours; ≤ 150 tokens), `wait`, `write_note(text)` (in-try scratchpad, ≤ 300 tokens, replaced on each write). All arguments are integers except message and note text. The engine validates every call; an invalid call returns an error to the agent and costs no game time.

## 4. Between tries: feedback, planning, strategy log

1. **Feedback**, private to each agent:
   - the team result: correct and wrong shards, and time used;
   - its own action counts and its own placements;
   - **[default] which of its placements were wrong**, like seeing the finished vase;
   - messages it sent and received;
   - its own thinking spend.
2. **Planning conversation** over the same graph: **[default] 3 exchanges**. In each, an agent may send one message (≤ 150 tokens) to one neighbour or to all neighbours; messages arrive at the next exchange. Thinking on.
3. **Strategy log**: each agent rewrites its personal log (**[default] ≤ 400 tokens**). Every version is kept: `runs/<group>/agent_<i>/try_<k>.md`. The log is the only memory carried into the next try.

Planning messages and log writes are logged with `phase: "plan"` / `"reflect"`, so their token spend is reported separately from in-game spend.

## 5. Model settings

- **Model:** `qwen3.5:4b`.
- **Context:** `num_ctx` 16384.
- **Thinking:** off during a try (speed), on in planning and reflection.
- **Seed:** each call gets a seed derived from (group, agent, try, call number), so a whole group replays from its logs. Ollama results repeat only on the same machine and version.

## 6. Scores and measures

- **Primary score (try 10 only):** correct shards at the end, time to 50 / 90 / 100 %, wrong placements.
- **Cost:** message tokens, thinking tokens (estimated), prompt tokens, wall time waiting for the model. Each is reported in-game and in planning separately.
- **Process:**
  - actions over time, messages per second, the communication network actually used (messages per edge);
  - how logs change across tries;
  - learning curve over tries 1–9. Not scored, but reported.

All are produced by `scripts/plot_results.py` from the logs, with 95 % CIs and rank tests.

## 7. Seeds and power

- **[default] 5 groups per graph** for trials, 10 for the real study.
- One group = 10 tries × ~10 agents × a few hundred calls. At ~1.5 decisions/s (measured, 4 agents at once), one group takes roughly 5–10 hours on the home PC [INFERENCE]. Trials should use 4–6 agents and fewer tries first.

## 8. Controls

- **Rule-based agents** on the same puzzles: the target to beat (`docs/figures/physical_sweep/`).
- **No-memory control:** the strategy log is wiped between tries. This measures learning.
- **No-planning control:** logs kept, no planning conversation. This measures what network planning adds beyond private reflection.
- **Prompt robustness:** 3 paraphrases of the system prompt on a subset. The only LLM replication of the Mason–Watts network study found that a one-sentence prompt change outweighed network shape (`docs/LIT_REVIEW.md`).

## 9. Decisions needed

1. Fresh fracture per try? (default yes)
2. Do agents see which of their placements were wrong after a practice try? (default yes)
3. Planning phase: 3 exchanges, 150-token messages, 400-token log? (default yes)
4. In-try scratchpad (`write_note`)? (default yes)
5. Groups per graph for trials (default 5) and agents per group (default 6 for trials)?
6. Which controls to run first? (default: no-memory)
