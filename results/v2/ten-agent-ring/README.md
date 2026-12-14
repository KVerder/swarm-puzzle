# Ten Mistral agents on a ring

Ten agents assembled the ten-shard vase on fracture seed 117015. Three anchors were in place at reset. All seven remaining shards were correctly attached after **7.395751 simulated seconds**. Compute time including planning and reflection was **167.161 seconds**, with 497,015 metered tokens. The 360-second decision window matched the earlier solo and two-agent games.

The ring had ten undirected links, two neighbours per agent, and a realized density of 10/45. Each agent started with a fresh private notebook. Agents 0–6 received one loose shard each. Exact sibling labels stayed outside the isolated Mistral process. Each agent chose its own actions using the same team harness as the final two-agent game. The observer recorded 114 decisions, 113 completed actions, one comparison rejected because a resource was already moving, and zero inference errors.

The agents inspected 52 distinct pairs with the standard 10% noise setting. Seven readings reached 0.8; each led to a correct snap. All inspected pieces returned to their starting poses. All seven successful placements persisted. The nine collaboration proposals generated 45 local request follows. There were no acceptances, reminders, joint comparisons, transfers, relays or free-text messages. The physical actions overlapped on the simulated clock. This single ring run cannot distinguish the contribution of network topology from having seven independent shard holders.

| Agent | Loose shards at reset | Completed inspections | Correct snaps | Collaboration proposals | Local follows |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 13 | 1 | 1 | 1 |
| 1 | 1 | 15 | 1 | 0 | 0 |
| 2 | 1 | 1 | 1 | 1 | 5 |
| 3 | 1 | 1 | 1 | 1 | 8 |
| 4 | 1 | 10 | 1 | 1 | 2 |
| 5 | 1 | 2 | 1 | 1 | 5 |
| 6 | 1 | 10 | 1 | 1 | 3 |
| 7 | 0 | 0 | 0 | 1 | 7 |
| 8 | 0 | 0 | 0 | 1 | 7 |
| 9 | 0 | 0 | 0 | 1 | 7 |

| Same fracture | Simulated solve seconds | Real compute seconds | Model tokens |
|---|---:|---:|---:|
| One agent, scored game five | 60.79 | 188.26 | 561,867 |
| Two connected agents, final interface | 18.63 | 56.49 | 230,705 |
| Ten agents, ring | 7.40 | 167.16 | 497,015 |

The solo agent had access to its prior strategy notebook. The two group runs started with fresh notebooks. Times exclude video rendering. The 30-second replay uses the established 60 fps format, so the 7.40-second assembly plays in slow motion.

[3D replay](final-trial.mp4) · [Independent replay and motion audit](diagnostic-audit.json) · [Exact prompts, responses, strategies, receipts and event log](trial-log.tar.gz) · [Previous matched fracture](../receipt-search/README.md)
