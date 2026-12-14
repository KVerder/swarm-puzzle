# Ten Mistral agents on a 23-piece vase

The group attached **16 of the 20 loose shards** before the six-minute compute window closed to new decisions. Including the three anchors, the final vase contained 19 of 23 pieces. The puzzle clock reached 13.914 simulated seconds. The attempt was unfinished and has no solve time. Real compute including planning and reflection was 431.72 seconds. Ollama metered 1,555,537 tokens.

Ten agents with fresh notebooks each started with two loose shards on Voronoi fracture seed 118001. They used the same Mistral model, team harness, 10% comparison noise, two-neighbour ring and 360-second decision window as the [ten-piece ring game](../ten-agent-ring/README.md).

- The agents completed 204 inspections of distinct face pairs. Seventeen readings reached 0.8. All 16 exact snap attempts followed a high reading, and every snap attached the tested piece correctly.
- The remaining high reading was 1.0 for faces 10.6 and 19.5. Agent 6 received it when an already admitted inspection finished after decision admission closed. It had no subsequent turn to try a snap.
- Five other comparison commands were rejected because a piece or participant was in motion. Three collaboration proposals were sent and followed locally 16 times. No proposal was accepted. There were no joint comparisons, free-text messages or piece transfers.
- Independent replay verified all completed actions and the final state. The public model interface supplied the private exact verdict only for an attempted placement. The isolated inference process could not see the workspace or the answer file.

The 3D video shows the full attempt at real speed, at 60 fps. [Replay](final-trial.mp4) · [Audit](diagnostic-audit.json) · [Scores and token counts](scores.jsonl) · [All ten agents’ model exchanges and diaries](trial-log.tar.gz)
