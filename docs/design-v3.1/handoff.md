# Swarm puzzle V3.1 handoff

17 December 2026 · [KVerder/swarm-puzzle](https://github.com/KVerder/swarm-puzzle) · Qualified controller on `main` at [fe6576a](https://github.com/KVerder/swarm-puzzle/commit/fe6576ad00a5c6b9d93c8f49ebefc90bfcf9ab65)

**Next decision.** Select the affordable scientific target before publishing a registration. The [Gemma 4 12B results](../../results/v3.1/gemma12b-qualification/README.md) passed the single-slot deployment, all eight instruction tests, ten solo games, 32 engineering games and 128-game pilot. Pilot completion was 41/128 and invalid decisions were 1.68%. All teams relayed cards and exposed new measurements. No pieces changed hands. Only the simultaneous round clock qualified. The hypothesis remains open.

**What changed.** The response contract requires both work and a packet. Silence is explicit. The [matched development test](../../results/v3.1/packet-development/README.md) isolated Mistral's omissions. Arithmetic assistance helped it choose sources when measurements changed, but it still sent unwanted messages and selected excluded pairs. Mistral remains ineligible. Keep the display, guide, sampler, backend settings, laws of motion and all register-bound source files fixed.

**Where to resume.** Read the [draft](registration-draft.md), [cost forecast](../../results/v3.1/gemma12b-qualification/budget.json) and [recovery procedure](recovery.md). Do not draw or launch confirmation until the budget, residual loss risk and external registration are settled. The robust design is about 269 days on this PC. The substantially smaller coarse design answers a different precision question. Never use signs from the pilot to choose a profile.

**15 December 2026 update.** The scripted demo verified at `280f126`. Mistral 7B Instruct v0.3 passed repeatability at one slot and failed all eight instruction tests. It omitted the packet in all 192 explicit communication exercises. Qualification stopped before solo games. Retire this held-out cohort. [Qualification report](../../results/v3.1/mistral-7b-20261215/README.md)

## Resume on another device

Use a fresh clone, Git, uv, Python 3.13 and a Linux shell. For an existing checkout, preserve local edits and compare its revision with the reviewed code first. The commands below exercise four graph conditions with a script and verify the results offline. They require no model.

```bash
git clone https://github.com/KVerder/swarm-puzzle.git
cd swarm-puzzle
git switch main
git log -1 --oneline
uv sync --frozen --python 3.13
source .venv/bin/activate
python -m pytest -q tests/test_v3_live_archive.py
umask 077
D="$(mktemp -d)/relay"
SHA=$(python -m swarm.v3 prepare "$D" --controller relay --seed 315031)
python -m swarm.v3 run "$D" --expected "$SHA" > "$D/run.json"
python -m swarm.v3 verify "$D" --expected "$SHA" --redraw > "$D/verified.json"
cmp "$D/run.json" "$D/verified.json"
```

**Expected result.** Both archived model replays pass. The two reports match, with four games and zero missing outcomes. For all V3 tests, run `python -m pytest -q tests/test_v3*.py`. Use a new directory for each demo. Choose persistent private storage for real studies.

**What travels through Git.** The code, vase asset, instructions and published evidence are tracked. Supply the llama.cpp executable and GGUF weights separately. Git ignores `runs/`. To move an existing study, stop writers and securely copy the entire directory, including SQLite sidecars. Retain the original software environment, model logs and independently saved commitments.

## Prompt for the next chat

> Continue V3.1 on main. Review docs/design-v3.1/registration-draft.md and the pooled Gemma qualification report first. Verify the private register chain and the deployment identity. The pilot is complete and ineligible for confirmatory inference. Preserve both clocks and the single-slot simultaneous-round primary design. No confirmation games have been prepared. Check for budget authorization and external registration before drawing the new register. Keep the original analysis for any missing outcomes. Do not retune prompts or relaunch qualification on these cohorts.

---

# What the experiment measures

**Research question.** With one fixed model, how does changing who can exchange information and pieces affect the probability that a team finishes the vase? Measure topology, density and their interaction in both directions. The network changes routing, recipient choice, load and transfers together.

## One fracture, four matched games

Fourteen independent player contexts share a 45-piece vase with three fixed anchors and three loose pieces per player. A team wins if all 42 loose shards are attached by the end of round 24. Keep the fracture, deal, seating and measurement noise fixed within each block. Randomize game order and reset all player state between games.

| Network family | Degree 4 | Degree 6 |
|---|---|---|
| Two groups of seven with two cross-links | M4 · 28 edges | M6 · 42 edges |
| Uniform connected random regular graph | R4 · 28 edges | R6 · 42 edges |
| Density out of 91 possible edges | 30.77% | 46.15% |

**One fresh fracture is one independent observation.** Average random minus modular over degrees, then degree six minus four over families. The interaction is (R6 − R4) − (M6 − M4). Report all four completion rates and simultaneous 95% intervals for the three contrasts. Keep communication and progress as secondary outcomes.

## Decisions to preserve

- **Collaboration stays available.** An empty player may request a piece, relay a record, send advice, idle or enter event-driven standby. Allow one open outgoing request per neighbour. Giving transfers a shard or group passively. Players can sort pieces on a bench before attempting a physical join.
- **Work happens in parallel.** Each available model actor chooses work and a packet from the same opening state. Choosing `none` sends nothing. Receiving takes no action. Public conflicts are settled before testing fit. A lost claim provides no evidence that the pair failed.
- **Evidence is local.** Agents see exposed faces, noisy measurements, personal history and delivered records. Fine readings can err by 8% before rounding. Exclude exact failures and scores below 800. Preserve confirmed seams after splits. Suppress redundant checks and unchanged pages. Each player chooses its own strategy.
- **The clocks answer separate questions.** The primary study uses simultaneous rounds. In the exploratory seconds clock, deciding is free. Inspection costs 0.12 s without moving a shard. Giving or splitting costs 0.50 s plus travel. Joining or placing costs 0.70 s plus travel, with a return trip on failure. Calibrate the timed deadline separately.

## Why the design changed

Early V2 reviews found limited options after a player's last placement and raised concern about first-choice bias. V3.1 replaced the ranked worksheet with structured choices. Earlier scripted work showed a ceiling by round 36 and weak separation between rings and random graphs. That led to the round-24 endpoint and modular comparison. The older feasibility PDF describes the reduced task.

---

# Evidence and next study

**What the scripts showed.** On 48 held-out fractures in the reduced task, intact records yielded 142/192 solves and sealed records 48/192. This supports the value of information for that script. In the full harness, sealed relay solved 4/32, intact relay 16/32 and relay with exchange 25/32 on eight development fractures. These comparisons cannot establish which network works best for language models.

## What the earlier review verified

- **Menu bias.** Changing neighbours shifted the first command in 1,344 of 1,400 matched comparisons. Ordering by command name and decision seed reduced this to zero. A model may still favour the first choice.
- **Admission quality.** A shortcut passed all 512 old presentations. It passed zero of eight revised stations on each of three seeds. Independent checks found exactly one compatible answer in 96,000 fit cases.
- **Regression tests.** 376 V3 tests passed. A 55-test subset passed again after push. The two implementations of the game rules agreed on 10,000 randomized traces. All 296 scripted games retained their solve outcomes and placement totals across 94,871 legal decisions.
- **Live model.** Qwen3-0.6B made two legal requests alongside two failed placements. Calls took about 64 and 80 seconds on the shared CPU. The local server tokenized the 512 revised exercises without generating answers. Paging cut one busy timed prompt from 179,212 tokens to 7,561. A synthetic extreme still exceeded the input cap.

## Advance only after each check passes

1. **Deployment.** Run the native llama.cpp server and client together on loopback. An Ollama alias alone is insufficient. Benchmark widths 1, 2 and 4 with 32,768 tokens per slot. Require stable width one, 46/48 reference matches and 92/96 repeat matches. Pick the smallest passing width within 5% of the fastest.
2. **Instructions.** Precommit a fresh private station seed outside 0–999. Run 512 model calls. Require zero invalid decisions and at least 12/16 fully correct four-view cases in each of eight stations.
3. **Solo.** Solve at least six of ten fresh 10-piece games within 36 rounds. Beat the paired uniform control on total progress. Allow at most 5% invalid decisions here and in the next two stages.
4. **Team.** Run eight new four-game engineering blocks. Require both wins and losses. In at least half the games, two distinct players must forward cards and a holder must see a newly available reading at a decision. Repeat on 32 fresh pilot blocks with pooled completion of 15–85%.
5. **Confirmation.** Use `python -m swarm.v3.budget` on the verified pilot, then register the plan externally. The proposed robust design uses 9,984 new blocks or 39,936 games to detect main effects of 5 percentage points and an interaction of 10 points. Including the pilot, full occupancy costs up to 13.46 million decisions, about 156 days at one decision per second. Demonstrate recovery first. Never retry an ambiguous inference or replace a missing game. Missing outcomes require bounds.

[Execution protocol](run.md) · [Local model commands](model.md) · [Power and budget](power.md) · [Player guide](../../agents/v3/README.md) · [Review and data](../../results/v3.1/review/README.md)
