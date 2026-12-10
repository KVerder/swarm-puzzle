# Local model benchmark: qwen3.5:4b

Each row: 12 decisions on real 30-shard observations (seeds 0–11), each executed in the engine. Ollama service environment: `Environment=PATH=/home/kverder/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/bin:/opt/cuda/bin:/usr/bin/site_perl:/usr/bin/vendor_perl:/usr/bin/core_perl:/home/kverder/.lmstudio/bin`.

| thinking | context | agents at once | valid actions [95 % CI] | latency median (IQR) s | decisions / s | generated tokens | thinking tokens (est.) | failures |
|---|---|---|---|---|---|---|---|---|
| off | 8192 | 1 | 11/12 [0.65, 0.99] | 0.80 (0.78–0.83) | 1.08 | 69 | 0 | {'engine': 1} |
| off | 8192 | 4 | 11/12 [0.65, 0.99] | 2.89 (2.63–3.00) | 1.29 | 69 | 0 | {'engine': 1} |
| off | 16384 | 1 | 11/12 [0.65, 0.99] | 0.80 (0.79–0.81) | 1.10 | 69 | 0 | {'engine': 1} |
| off | 16384 | 4 | 11/12 [0.65, 0.99] | 2.77 (2.23–2.95) | 1.42 | 69 | 0 | {'engine': 1} |
| on | 8192 | 1 | 11/12 [0.65, 0.99] | 5.94 (5.32–7.41) | 0.15 | 868 | 790 | {'engine': 1} |
| on | 8192 | 4 | 11/12 [0.65, 0.99] | 21.23 (20.42–27.85) | 0.16 | 868 | 790 | {'engine': 1} |
| on | 16384 | 1 | 11/12 [0.65, 0.99] | 5.99 (5.46–7.52) | 0.15 | 868 | 790 | {'engine': 1} |
| on | 16384 | 4 | 11/12 [0.65, 0.99] | 21.47 (20.36–26.25) | 0.16 | 868 | 790 | {'engine': 1} |
