# Literature review: network structure, LLM agent swarms, and a broken vase

For the blog post about this experiment. Compiled 2026-12-10. Every factual claim about a paper links to the page it was checked against; anything marked [INFERENCE] is my reading, not the paper's. Papers listed only as "related" had their title and venue checked but not their findings.

**The experiment in one paragraph.** LLM agents sit on the nodes of a fixed communication network and reassemble a 3D vase broken into 30–1000 shards. They can only perceive through noisy, physical comparisons of two edges. They can talk only to network neighbours, and every action takes physical time in a physics engine. Across 10 rounds they keep private strategy logs and plan together over the same network. The question: how does network shape (sparse vs dense) change speed, token cost and quality, and does the best shape change as the task gets more ambiguous?

---

## 1. Network structure and collective problem solving (humans and simulations)

The field's central tension: denser, more efficient networks spread good solutions faster, but they also cut the diversity a group needs to find better ones.

- **Lazer & Friedman (2007)**, agent-based simulation on complex (NK) problems: the more efficient the network is at spreading information, the better short-run and the worse long-run performance. Inefficient networks keep diversity and explore more; at intermediate time frames, moderate connectivity does best ([SOURCE](https://journals.sagepub.com/doi/10.2189/asqu.52.4.667)).
- **Mason & Watts (2012)**, human experiment: efficient networks *outperformed* inefficient ones, even on a problem space thought to favour inefficient networks; the authors explain this through individuals' explore/exploit choices ([SOURCE](https://pubmed.ncbi.nlm.nih.gov/22184216)).
- **Barkoczi & Galesic (2016)** reconcile the two: the effect of network structure depends on the **social learning strategy**. Inefficient networks win when individuals copy the best member; conformity based on small samples excels on complex tasks ([SOURCE](https://www.nature.com/articles/ncomms13109)).
- **Shore, Bernstein & Lazer (2015)**, 16-person lab networks: clustering helps exploration of *information* (facts) but hurts exploration of *solutions* (theories) ([SOURCE](https://pubsonline.informs.org/doi/10.1287/orsc.2015.0980)).
- **Bernstein, Shore & Lazer (2018)**: *intermittent* social influence gives the higher average of constant influence and the best-solution quality of no influence ([SOURCE](https://www.pnas.org/doi/10.1073/pnas.1802407115)).
- **Data science competitions (PLOS One, 2020)**: across 16 competitions, groups with inefficient networks found better solutions in every trial, on both average and best solution ([SOURCE](https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0237978)).
- **Kearns, Suri & Montfort (2006)**, graph colouring with human subjects: preferential-attachment networks were hardest, cycles easier, small worlds easiest; more information helped or hurt depending on the structure ([SOURCE](https://www.science.org/doi/abs/10.1126/science.1127207)).
- Related: Mason, Jones & Goldstone (2008), *Propagation of innovations in networked groups*, J Exp Psychol Gen 137:422–433 ([SOURCE](https://doi.org/10.1037/a0012798)); Derex & Boyd (2016), *Partial connectivity increases cultural accumulation within groups*, PNAS ([SOURCE](https://www.pnas.org/doi/10.1073/pnas.1518798113)); Fang, Lee & Schilling, *Balancing exploration and exploitation through structural design*, Organization Science 21:625–642 ([SOURCE](https://doi.org/10.1287/orsc.1090.0468)).

**Wisdom of crowds (aggregating noisy estimates, closest to our evidence pooling):**
- **Becker, Brackbill & Centola (2017)**: in *decentralised* networks, social influence makes group estimates more accurate even as beliefs converge; in *centralised* networks, central individuals dominate and error can grow ([SOURCE](https://www.pnas.org/doi/full/10.1073/pnas.1615978114)).
- **Almaatouq et al. (2020)**: with network plasticity and feedback, groups beat their best member ([SOURCE](https://www.pnas.org/doi/10.1073/pnas.1917687117)).
- A 2022 review in *Trends in Cognitive Sciences* summarises the split: problem-solving outcomes are governed by informational efficiency (average path length), wisdom-of-crowds outcomes by network centralisation ([SOURCE](https://www.cell.com/trends/cognitive-sciences/fulltext/S1364-6613(22)00205-4)).

## 2. Communication topology in LLM multi-agent systems

Most of this work tunes or learns a topology to save tokens on question-answering benchmarks (MMLU, GSM8K, HumanEval).

- **Multi-agent debate** (Du et al., ICML 2024): several model instances debating improves reasoning and factuality ([SOURCE](https://proceedings.mlr.press/v235/du24e.html)).
- **Sparse debate** (Li et al., EMNLP Findings 2024): neighbour-only debate matches or beats fully connected debate (+2 % on MATH) while cutting input tokens by over 40 % ([SOURCE](https://aclanthology.org/2024.findings-emnlp.427.pdf)).
- **MacNet** (Qian et al., ICLR 2025): agents on directed acyclic graphs scale to over a thousand agents, and **irregular topologies outperform regular ones** ([SOURCE](https://arxiv.org/abs/2406.07155)).
- **GPTSwarm** (Zhuge et al., ICML 2024): agents as optimisable graphs; prompts and connectivity are optimised automatically ([SOURCE](https://proceedings.mlr.press/v235/zhuge24a.html)).
- **AgentPrune** (ICLR 2025) names "communication redundancy" and prunes edges for 28–73 % fewer tokens ([SOURCE](https://proceedings.iclr.cc/paper_files/paper/2025/file/bbc461518c59a2a8d64e70e2c38c4a0e-Paper-Conference.pdf)); **G-Designer** (ICML 2025) designs task-specific topologies, up to 95 % fewer tokens ([SOURCE](https://proceedings.mlr.press/v267/zhang25cu.html)); **AgentDropout** (ACL 2025) removes redundant agents and edges ([SOURCE](https://aclanthology.org/2025.acl-long.1170.pdf)).
- **Why sparse helps** (EMNLP 2025): moderately sparse topologies suppress error propagation while keeping useful information flowing, and typically perform best ([SOURCE](https://aclanthology.org/2025.emnlp-main.623.pdf)).
- **Caution about this literature** (2026): a simple random routing of each agent to two new peers per round is a strong baseline that complex topology control should be tested against ([SOURCE](https://arxiv.org/html/2609.27150v1)); an EMNLP 2026 audit found that efficiency methods sometimes *add* tokens or collapse accuracy, depending on topology and task ([SOURCE](https://aclanthology.org/2026.emnlp-main.798.pdf)).

## 3. Do LLM agent groups behave like human networks? (2025–2026)

The newest strand, and the one this experiment speaks to most directly.

- **Mason–Watts replicated with 16 LLM agents** (arXiv 2026): shorter-path networks helped only when agents were told to randomise their first choice. **That one-sentence prompt change had more than three times the effect of network topology.** LLM copying was largely positional rather than payoff-driven, and a Bayesian-optimisation baseline beat the LLM agents ([SOURCE](https://arxiv.org/html/2607.14574v1)).
- **LLM agents converge too early** (Zomer & De Domenico, npj AI 2026): their consensus tendency causes premature convergence in optimisation; a ring topology stabilises the search, at the cost of speed. This echoes Lazer & Friedman ([SOURCE](https://www.nature.com/articles/s44387-026-00091-5)).
- **Topology may not matter for LLM consensus** (arXiv 2026): LLM belief updates break the assumptions of classical consensus models (they even move *away* from peers). Algebraic connectivity explains almost none of the outcome; populations of several models agree confidently on false claims regardless of network ([SOURCE](https://arxiv.org/html/2610.37699)).
- **Attention, not wiring** (arXiv 2026): limited attention makes LLM populations herd; wisdom-of-crowds behaviour returns only with wide attention on undirected, degree-regular exposure graphs ([SOURCE](https://arxiv.org/html/2607.03695)).
- **More information is not always better** (arXiv 2026, 1,080 episodes, six games): sharing helps when individual and group goals align and hurts under free-riding; a modular "barbell" network was reliably the worst ([SOURCE](https://arxiv.org/html/2611.11714v1)).
- Related: majority-following in AI agents persists to groups above 1,000 for advanced models (Science Advances 2026) ([SOURCE](https://www.science.org/doi/10.1126/sciadv.aea6091)); networked LLM opinions are pulled toward a model-specific bias, with Qwen3 the most socially influenced of the families tested (EMNLP Findings 2026) ([SOURCE](https://aclanthology.org/2026.findings-emnlp.2162.pdf)); LLM agents growing a network use preferential attachment and homophily (Mehdizadeh & Hilbert 2025) ([SOURCE](https://link.springer.com/article/10.1007/s13278-025-01535-7)).

## 4. Learning across rounds with written memory

Our agents keep a private strategy log between rounds.

- **Reflexion** (Shinn et al., NeurIPS 2023): agents improve across trials by writing verbal reflections on feedback into an episodic memory, without changing weights ([SOURCE](https://proceedings.neurips.cc//paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html)).
- **ExpeL** (Zhao et al., AAAI 2024): agents extract insights in natural language from past tasks and recall them later; performance rises with experience ([SOURCE](https://ojs.aaai.org/index.php/AAAI/article/view/29936)).
- **CoELA** (ICLR 2024): LLM agents cooperating in embodied tasks with decentralised control and *costly* communication ([SOURCE](https://proceedings.iclr.cc/paper_files/paper/2024/file/54b8b4e0b4ba4aad112e84f32e3b5dbb-Paper-Conference.pdf)).

## 5. The task: reassembling broken objects

- **Breaking Bad** (Sellán et al., NeurIPS 2022): over a million simulated fractured objects for reassembly research ([SOURCE](https://proceedings.neurips.cc/paper_files/paper/2022/hash/fe18f2090bf1e0fd5a1ded5bdd7ca351-Abstract.html)).
- **RePAIR** (NeurIPS 2024): 1,070 real fresco fragments from Pompeii, with archaeologists' ground truth; current methods struggle on it ([SOURCE](https://proceedings.neurips.cc/paper_files/paper/2024/file/3507ec8d7d6895eb9feb87a2098abe11-Paper-Datasets_and_Benchmarks_Track.pdf)).
- **GARF / FRACTURA** (ICCV 2025): reassembly that generalises to real fractures in ceramics, bone, eggshell and stone ([SOURCE](https://openaccess.thecvf.com/content/ICCV2025/papers/Li_GARF_Learning_Generalizable_3D_Reassembly_for_Real-World_Fractures_ICCV_2025_paper.pdf)).
- Survey of computational reassembly (Computer Graphics Forum 2025) ([SOURCE](https://onlinelibrary.wiley.com/doi/10.1111/cgf.70081)); a "co-creation space among assemblers" that uses several cooperating assemblers (AAAI 2024) ([SOURCE](https://ojs.aaai.org/index.php/AAAI/article/view/28556)).

All of these solve reassembly with one algorithm that sees every piece. None treats it as a *distributed* problem, where perception is private and noisy and pieces are physically held by different agents [INFERENCE].

---

## 6. What this experiment adds [INFERENCE]

| feature | prior LLM-topology work | this experiment |
|---|---|---|
| network | designed or learned to save tokens | fixed, the independent variable |
| task | text benchmarks, one answer | physical puzzle with partial credit and ground truth |
| perception | everyone reads the same question | private, noisy, physical comparisons; independent noise per agent |
| time | not modelled | physics-engine time; thinking time and tokens measured separately |
| learning | usually a single episode | 10 rounds, private strategy logs, planning over the same network |
| baseline | other LLM topologies | rule-based agents with switchable rules (`docs/RULES_PLAN.md`), plus human network science |

**Hypotheses the literature suggests:**
1. **Evidence pooling favours degree.** Our first rule-based sweep found that agent degree, not edge count, decides success at high noise (`WORKLOG.md`, 2026-12-10). This is the wisdom-of-crowds mechanism, and it is consistent with Becker et al.
2. **A sparse-beats-dense flip needs a copying channel.** Lazer & Friedman's effect comes from emulating others' solutions; Barkoczi & Galesic show it depends on the learning strategy. Pooled independent readings have no such channel; relayed claims do.
3. **LLM conformity may make density harmful.** Premature convergence, false consensus and herding in 2026 LLM populations predict that dense networks herd on wrong claims.
4. **Prompt effects may swamp topology.** The Mason–Watts LLM replication saw a one-sentence prompt change triple the topology effect. Prompts and strategy logs should be checked for robustness before any topology claim.

**Design lessons taken from the literature:**
- report token cost and accuracy together;
- compare against strong simple baselines;
- randomise initial conditions;
- use enough seeds (our sweep had seed SDs up to ±27 correct shards);
- keep human results (Mason & Watts; Kearns et al.) as reference points.

## 7. Reference list (short form)

Almaatouq et al. 2020, PNAS 117 · Barkoczi & Galesic 2016, Nat Commun 7:13109 · Becker, Brackbill & Centola 2017, PNAS 114(26) · Bernstein, Shore & Lazer 2018, PNAS · Derex & Boyd 2016, PNAS 113(11) · Du et al. 2024, ICML · Kearns, Suri & Montfort 2006, Science 313:824 · Lazer & Friedman 2007, ASQ 52(4):667 · Li et al. 2024, Findings of EMNLP · Mason, Jones & Goldstone 2008, JEP:G 137 · Mason & Watts 2012, PNAS 109(3):764 · Qian et al. 2025, ICLR · Sellán et al. 2022, NeurIPS D&B · Shinn et al. 2023, NeurIPS · Shore, Bernstein & Lazer 2015, Org Sci · Zhao et al. 2024, AAAI · Zhuge et al. 2024, ICML · Zomer & De Domenico 2026, npj AI 2:36 · plus the 2024–2026 papers linked above by title.
