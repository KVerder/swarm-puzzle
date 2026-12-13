# Five solo games with full history and advance cost quotes

One local Mistral agent played the five fractures from the previous solo study in their original order, starting with an empty notebook. Each game began from the matched fresh state, with three anchors and 27 loose pieces. The first four games were practice. Game five was scored by the simulated time of the last correct placement. An unfinished game has no solve time. Each game had 285 real seconds to start decisions. A new model call to approve each proposal shares this window with the search decisions.

- Every proposal and end-of-game reflection received the chronological history for the current fracture. Cost approvals saw the same history and the agent's selected command. The next game's planner inherited the player's own strategy notebook.
- Every valid proposal received either a fixed price or both conditional prices before movement. The exact sibling query ran only after approval of a snap or join. Quotes were computed from the selected faces' local contours, public target pose and current hand position.
- One audit expanded every catalog and repetition count back to the original command, time, outcome and charge. A second check recomputed each quote during replay, verified consent before movement and checked the charged branch. The isolated inference process had no mount for the repository or the sibling map.
- For example, the first game quoted 1.770227 simulated seconds for a correct placement and 2.895053 seconds for a wrong one. The agent approved the move. The attempted placement failed, returned the piece, and charged 2.895053 seconds.

[Exact player manual](agent-README.md) · [Baseline study on these same fractures](../solo-five-readme/README.md)

## Results

| Game | Proposals | Approved / cancelled | Paid fits | Distinct fitted pairs (prior run) | Exact snaps | Placed | Simulated activity (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 163 | 163 / 0 | 162 | 2 (1) | 1 | 0/27 | 61.838 |
| 2 | 155 | 155 / 0 | 155 | 2 (1) | 0 | 0/27 | 56.416 |
| 3 | 146 | 146 / 0 | 146 | 2 (1) | 0 | 0/27 | 53.184 |
| 4 | 156 | 156 / 0 | 156 | 1 (2) | 0 | 0/27 | 56.781 |
| 5 | 158 | 158 / 0 | 158 | 1 (1) | 0 | 0/27 | 57.514 |

The five-game run used 6,976,001 model tokens and 1587.4 real seconds through the final render. The observer verified the applicable price on every executed action and the complete final journal for each reflection. It independently expanded 60,216 prior turns across the proposal prompts. The verified records include 769 repeat inspections out of 777 and 1 unsuccessful vase placements out of 1 attempts.

All five vases ended with 0 of 27 loose pieces attached. In the scored fifth game, Mistral approved 158 inspections of a single pair and attempted zero placements. The cost interface worked, but it did not produce sustained search or a solve. Across the five games it approved every quote and made only one snap attempt. Its exact failure returned the piece to the bench. No later placement recovered it. The baseline had 22 failed snap attempts and also solved zero games.

The earlier study used the same five fractures and wall-clock windows. This revision changed the manual, history presentation, and number of inference calls needed per physical action. The comparison describes behaviour on these fixtures; it cannot isolate the effect of pricing alone.

[Scored 3D replay](final-trial.mp4) · [Solve-time plot](solve-times.png) · [Original skill notebook](vase-repair-skill.md) · [Chronological player journals](agent-history/) · [Raw prompts, prices, approvals and completions](model-records.tar.gz) · [Audited game scores](behaviour.json) · [Context check](context.json)
