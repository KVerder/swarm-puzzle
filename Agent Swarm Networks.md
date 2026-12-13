testing out effectiveness of inter-agent communication in orchestrated swarms
networks, scale-free, small-world, etc
betweenness measures
hypergraph, simplex




Look at a colony of ants or a hive of bees and you'll see emergent intelligence in action; building structures with a level of complexity no single individual of the swarm could have architected. Although parallels to humans are easily drawn, there does to seem to be an element unique to us in the ability to be aware of the products of our collective efforts. Cities are designed, companies are led.

But we still implicitly rely on this kind of emergent intelligence in plenty of ways. Adam Smith's invisible hand in the market certainly presumed emergent intelligence. So does our belief in the wisdom of the crowds. We even have some compelling evidence to back it up; people guessing the number of marbles in a jar are found to usually get surprisingly close on average. But, and here's the kicker, if those same people guessing at the marble count talk to each other, influence each other's guesses, this effect changes; the average of all guesses will not be nearly as reliably accurate.

Today we have a new kind of intelligence to contend with, the artificial kind. And, for now, they are still being directed by good old humans. So how could we organise individual nodes of intelligent agents so that their collective intelligence is maximised? Very clever people seem to think there is something to the idea. Sparse networks of simple rules-based agents do better at hard problems than dense networks (Lazer & Friedman, 2007). As with the marbles, estimate sharing shrinks the diversity of opinions without making the group more accurate (Lorenz et al., 2011). Specifically on AI agents, sparse agent graphs perform better or equal to dense graphs at lower token cost (Li et al., 2024).


We would need agents to work on an issue that could be solved collaboratively and verified easily. Then I broke a vase and decided to go with that. 

Agents are set in a circle in digital spaces as nodes of a graph. The edges between them decides who can communicate with who. Each is assigned a number of shards from a broke vase, to be reassembled in the middle of the circle. Agents can check how well shard edges align, but only of shards in their possession or already placed in the middle. They can give pieces to one another, but only to agents to whom they are directly connected.

The agents are each a separate instance of Qwen3.5:4b.

Agents can:
- communicated to connected nodes
- compare by looking at shard edges they have or have been placed (noisy)
- place shard edges 

# Design
 vase.glb ──► [A] Asset pipeline ──► shards + true poses + adjacency + anchors
                                             │
                     ┌───────────────────────┴───────────────┐
                     ▼                                       ▼
              [B] World engine  ◄── actions ──  [D] Agent harness ◄──► [E] Inference backend
              (state, physics, snap, fit)        (rounds, prompts,          (vLLM / API)
                     │                            tool calls, memory)
                     │                                  ▲
                     │                          [C] Comms layer
                     │                          (graph, inbox, token budget)
                     ▼
              [F] Scoring ──► [G] Runner + logs ──► [H] Viewer + analysis


