# Prompt sensitivity: qwen3.5:4b

4 paraphrases of the system prompt (same content) × the same 20 game observations (30 shards, seeds 0–19), thinking off. Noise-free fit scores are for analysis only.

| paraphrase | valid [95 % CI] | fit | snap | request_compare | wait | other/failed | chosen-pair true score, mean |
|---|---|---|---|---|---|---|---|
| P0 original | 19/20 [0.76, 0.99] | 20 | 0 | 0 | 0 | 0 | 0.000 (n = 19) |
| P1 formal | 20/20 [0.84, 1.00] | 20 | 0 | 0 | 0 | 0 | 0.019 (n = 20) |
| P2 terse | 20/20 [0.84, 1.00] | 20 | 0 | 0 | 0 | 0 | 0.002 (n = 20) |
| P3 plain | 20/20 [0.84, 1.00] | 20 | 0 | 0 | 0 | 0 | 0.000 (n = 20) |

- **valid-action rate**: Cochran's Q = 3.00, df = 3, p = 0.392.
- **exact agreement** (same action, same ids) between two paraphrases on the same observation: 0.13 [bootstrap 95 % CI 0.07, 0.21].
- **chosen-pair quality** (paired, n = 19 observations where every paraphrase chose a fit/snap): Friedman χ² = 10.19, p = 0.0171.
- **reference on the same 20 observations**: a uniformly random held × open pair has mean true score 0.013 (true partner 0.7 % of candidates); the rule-based agent's first choice (perceived-size order) has mean true score 0.066 and is the true partner in 1/20 observations. [INFERENCE] The model's first choices are no better than random; any useful strategy has to come from the rounds and logs, which is what the protocol tests.
