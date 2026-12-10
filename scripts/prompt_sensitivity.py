"""Prompt sensitivity: does rewording the system prompt (same content) change what a local model
does on identical game situations? Runs each paraphrase on the same observations (seeds) and
reports, with tests:
- valid-action rate per paraphrase (Wilson 95 % CI; Cochran's Q across paraphrases, paired);
- action-type mix (chi-square test of independence);
- exact agreement: share of observations where two paraphrases choose the identical action
  (mean over paraphrase pairs, bootstrap 95 % CI over observations);
- quality of chosen fit/snap pairs: noise-free fit score (analysis only), Friedman test (paired).

Usage: uv run python scripts/prompt_sensitivity.py --model qwen3.5:4b --obs 20
"""
import argparse
import importlib.util
import itertools
from pathlib import Path

import numpy as np
from scipy import stats

from swarm.asset import load_puzzle

spec = importlib.util.spec_from_file_location("ollama_check", Path(__file__).with_name("ollama_check.py"))
oc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oc)

PARAPHRASES = {
    "P0 original": oc.SYSTEM,
    "P1 formal": ("You are an agent in a team that is reconstructing a fractured ceramic vase. Some fragments are in "
                  "your possession and some have already been attached to the vase. Every fragment has fracture "
                  "faces, and two fragments belong together when a face of one matches a face of the other. The face "
                  "sizes shown to you are approximate, and fit measurements contain noise. Select exactly one action "
                  "by calling a single tool, using only identifiers present in the observation."),
    "P2 terse": ("Team task: rebuild a broken vase. You hold some shards; others are already on the vase. Shards fit "
                 "where a face of one matches a face of another. Sizes are rough; fit readings are noisy. Call exactly "
                 "one tool. Only use ids from the observation."),
    "P3 plain": ("A ceramic vase has broken and your group is putting it back together. Some pieces are in your hands "
                 "and some are already back on the vase. Two pieces go together when one of their broken edges matches. "
                 "The sizes you see are only estimates, and checking how two edges fit gives a noisy answer. Pick one "
                 "thing to do by calling one tool, and only use the ids you were shown."),
}


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--puzzle", default="build/p30_h0_s1")
    ap.add_argument("--obs", type=int, default=20)
    ap.add_argument("--out", default="docs/figures/prompt_sensitivity.md")
    a = ap.parse_args()
    pz = load_puzzle(a.puzzle)
    res = {name: [oc.trial(a.model, False, 8192, s, pz, system=txt) for s in range(a.obs)]
           for name, txt in PARAPHRASES.items()}
    names = list(res)
    L = [f"# Prompt sensitivity: {a.model}", "",
         f"{len(names)} paraphrases of the system prompt (same content) × the same {a.obs} game observations "
         "(30 shards, seeds 0–{}), thinking off. Noise-free fit scores are for analysis only.".format(a.obs - 1), "",
         "| paraphrase | valid [95 % CI] | fit | snap | request_compare | wait | other/failed | chosen-pair true score, mean |",
         "|---|---|---|---|---|---|---|---|"]
    kinds = ["fit", "snap", "request_compare", "wait"]
    table = []
    for n in names:
        R = res[n]
        ok = sum(r["ok"] for r in R)
        lo, hi = wilson(ok, len(R))
        cnt = [sum(1 for r in R if r.get("action") and r["action"][0] == k) for k in kinds]
        other = len(R) - sum(cnt)
        table.append(cnt + [other])
        ts = [r["true_score"] for r in R if r.get("true_score") is not None]
        L.append(f"| {n} | {ok}/{len(R)} [{lo:.2f}, {hi:.2f}] | " + " | ".join(map(str, cnt)) +
                 f" | {other} | {np.mean(ts):.3f} (n = {len(ts)}) |")
    L.append("")
    # Cochran's Q on validity (paired binary)
    X = np.array([[int(r["ok"]) for r in res[n]] for n in names]).T      # obs x paraphrases
    k = X.shape[1]
    G, Rw = X.sum(0), X.sum(1)
    num = (k - 1) * (k * (G ** 2).sum() - G.sum() ** 2)
    den = k * Rw.sum() - (Rw ** 2).sum()
    if den > 0:
        Q = num / den
        L.append(f"- **valid-action rate**: Cochran's Q = {Q:.2f}, df = {k - 1}, p = {stats.chi2.sf(Q, k - 1):.3g}.")
    else:
        L.append("- **valid-action rate**: identical across paraphrases on every observation; no test.")
    T = np.array(table)
    T = T[:, T.sum(0) > 0]
    if T.shape[1] > 1:
        chi2, p, dof, _ = stats.chi2_contingency(T)
        L.append(f"- **action-type mix**: chi-square = {chi2:.2f}, df = {dof}, p = {p:.3g} (small counts: read as indicative).")
    act = {n: [tuple(r["action"]) if r.get("action") else None for r in res[n]] for n in names}
    agree = np.array([[act[u][i] == act[v][i] for (u, v) in itertools.combinations(names, 2)] for i in range(a.obs)])
    per_obs = agree.mean(1)
    rng = np.random.default_rng(0)
    boots = [per_obs[rng.integers(a.obs, size=a.obs)].mean() for _ in range(5000)]
    L.append(f"- **exact agreement** (same action, same ids) between two paraphrases on the same observation: "
             f"{per_obs.mean():.2f} [bootstrap 95 % CI {np.percentile(boots, 2.5):.2f}, {np.percentile(boots, 97.5):.2f}].")
    both = [i for i in range(a.obs) if all(res[n][i].get("true_score") is not None for n in names)]
    if len(both) >= 3:
        M = np.array([[res[n][i]["true_score"] for n in names] for i in both])
        if np.allclose(M, M[:, :1]):
            L.append(f"- **chosen-pair quality**: identical across paraphrases on all {len(both)} paired observations.")
        else:
            F, p = stats.friedmanchisquare(*M.T)
            L.append(f"- **chosen-pair quality** (paired, n = {len(both)} observations where every paraphrase chose a fit/snap): "
                     f"Friedman χ² = {F:.2f}, p = {p:.3g}.")
    Path(a.out).write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
