"""Plots and statistics for a sweep of timed physical runs (scripts/physical_sweep.py).

Reads <sweep>/summary.jsonl and every run's log; writes PNG figures and a markdown table of
statistics to --out (default docs/figures/<sweep name>/).

Time series are built per run on a 1-second grid from the logs alone:
- correct / wrong shards physically on the vase (eval "landed" lines),
- cumulative message tokens, messages per second, actions per second by type,
- thinking tokens (cognition lines; LLM runs only).
Across seeds: mean and 95 % confidence interval of the mean (t distribution). Cumulative curves
hold their last value after a run ends (the team is done); rates are averaged over runs still
running and drawn only while at least 3 are.

Tests: Kruskal-Wallis across graphs, pairwise Mann-Whitney U with Holm correction and Cliff's
delta; Spearman correlation with a bootstrap 95 % CI. Times to 50/90/100 % correct are
right-censored at the cap; censored runs enter the rank tests at the cap (conservative) and
are counted in the table.

Usage: uv run python scripts/plot_results.py runs/physical_sweep
"""
import argparse
import itertools
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
import numpy as np
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from swarm.analysis import placement_events
from swarm.runlog import read_log  # noqa: E402

ORDER = ["empty", "ring", "smallworld", "lattice4", "watts_strogatz", "barabasi_albert", "scale_free",
         "erdos_renyi", "random", "star", "complete"]
# validated categorical palette (dataviz reference, light mode): 8 slots, assigned in fixed order
# to the graphs present in a sweep, never cycled; more than 8 graphs -> split the plot
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
DASHES = ["-", "--", "-.", ":", (0, (5, 1, 1, 1)), (0, (8, 2)), (0, (3, 1, 1, 1, 1, 1)), (0, (1, 1))]
COLOUR, STYLE = {}, {}
LABEL = {"empty": "no communication", "ring": "ring (2)", "smallworld": "small world (2)",
         "lattice4": "lattice (4)", "watts_strogatz": "Watts-Strogatz (4)", "barabasi_albert": "Barabási-Albert",
         "scale_free": "scale-free", "erdos_renyi": "Erdős-Rényi", "random": "random regular (4)",
         "star": "star", "complete": "complete"}
ACTIONS = ["fit", "snap", "request_compare", "accept_compare", "give", "remove"]
TEXT, GRID = "#1f1f1f", "#e6e6e6"


def series(log_path, cap_s):
    recs = read_log(log_path)
    tick_s = recs[0]["meta"].get("physics", {}).get("tick_s", 0.1)
    T = int(np.ceil(cap_s)) + 1
    end = max(r["tick"] for r in recs if r["type"] in ("tick", "final")) * tick_s
    sec = lambda tick: min(int(tick * tick_s), T - 1)  # noqa: E731
    correct, wrong = np.zeros(T), np.zeros(T)
    tokens, msgs = np.zeros(T), np.zeros(T)
    think = np.zeros(T)
    acts = {a: np.zeros(T) for a in ACTIONS}
    placed = {}
    for event in placement_events(recs):
        sid, second = event["shard"], sec(event["tick"])
        if sid in placed:
            (correct if placed.pop(sid) else wrong)[second] -= 1
        if event["event"] == "placed":
            placed[sid] = event["correct"]
            (correct if event["correct"] else wrong)[second] += 1
    for r in recs:
        t = r["type"]
        if t == "action" and "message" in r and r["result"].get("ok"):
            tokens[sec(r["tick"])] += r["result"]["cost"]
            msgs[sec(r["tick"])] += 1
        elif t == "action" and "action" in r and r["result"].get("ok") and r["action"][0] in acts:
            acts[r["action"][0]][sec(r["tick"])] += 1
        elif t == "cognition":
            think[sec(r["tick"])] += r["cognition"].get("thinking_tokens_est", 0) or 0
    return dict(end=end, correct=np.cumsum(correct), wrong=np.cumsum(wrong), tokens=np.cumsum(tokens),
                msgs=msgs, think=np.cumsum(think), acts=acts, n_msgs=msgs.sum(), n_tokens=tokens.sum())


def mean_ci(X, axis=0):
    """Mean and 95 % t-interval half-width over axis (NaNs ignored)."""
    X = np.asarray(X, float)
    n = np.sum(~np.isnan(X), axis=axis)
    m = np.nanmean(X, axis=axis)
    sd = np.nanstd(X, axis=axis, ddof=1) if X.shape[axis] > 1 else np.zeros_like(m)
    with np.errstate(invalid="ignore", divide="ignore"):
        h = stats.t.ppf(0.975, np.maximum(n - 1, 1)) * sd / np.sqrt(n)
    return m, np.where(n > 1, h, np.nan), n


def rolling(x, w=5):
    return np.convolve(x, np.ones(w) / w, mode="same")


def first_reach(cum, target):
    idx = np.where(cum >= target)[0]
    return float(idx[0]) if len(idx) else np.nan


def cliffs_delta(a, b):
    a, b = np.asarray(a), np.asarray(b)
    gt = sum((x > y) for x in a for y in b)
    lt = sum((x < y) for x in a for y in b)
    return (gt - lt) / (len(a) * len(b))


def holm(pvals):
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    run = 0.0
    for k, i in enumerate(order):
        run = max(run, (m - k) * pvals[i])
        adj[i] = min(1.0, run)
    return adj


def style_axes(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=10, color=TEXT, loc="left")
    ax.set_xlabel(xlabel, fontsize=9, color=TEXT)
    ax.set_ylabel(ylabel, fontsize=9, color=TEXT)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.tick_params(colors=TEXT, labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bdbdbd")


def band(ax, x, m, h, topo, label=True):
    ax.plot(x, m, color=COLOUR[topo], linestyle=STYLE[topo], linewidth=1.8, label=LABEL[topo] if label else None)
    ax.fill_between(x, np.maximum(m - h, 0), m + h, color=COLOUR[topo], alpha=0.15, linewidth=0)  # counts >= 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sweep")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    sweep = Path(a.sweep)
    out = Path(a.out or f"docs/figures/{sweep.name}")
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in open(sweep / "summary.jsonl") if l.strip()]
    cap = max(r.get("seconds_cap", 600) if "seconds_cap" in r else 600 for r in rows)
    n_free = int(rows[0]["n_free"])
    data = defaultdict(list)                       # (noise, topo) -> list of series
    for r in rows:
        s = series(r["log"], cap)
        s.update(r=r)
        data[(r["noise"], r["topo"])].append(s)
    noises = sorted({k[0] for k in data})
    topos = [t for t in ORDER if any(k[1] == t for k in data)]
    if len(topos) > len(PALETTE):
        raise SystemExit(f"{len(topos)} graphs in one plot; the palette has {len(PALETTE)} validated colours. "
                         "Plot a subset (split the sweep) instead of inventing colours.")
    COLOUR.update(zip(topos, PALETTE))
    STYLE.update(zip(topos, DASHES))
    x = np.arange(int(np.ceil(cap)) + 1)

    def panels(nrows=1, h=3.2, sharex=True):
        fig, axes = plt.subplots(nrows, len(noises), figsize=(5.2 * len(noises), h * nrows), squeeze=False,
                                 sharex=sharex)
        return fig, axes

    # ---- 1. correct pieces on the vase over time
    fig, axes = panels()
    for j, nz in enumerate(noises):
        ax = axes[0, j]
        for t in topos:
            m, h, _ = mean_ci([s["correct"] for s in data[(nz, t)]])
            band(ax, x, m, h, t)
        style_axes(ax, f"Correct shards on the vase, noise σ = {nz}", "physical time (s)", f"correct (of {n_free})")
        ax.set_ylim(0, n_free + 1)
    axes[0, 0].legend(fontsize=7, frameon=False, loc="lower right")
    fig.text(0.01, 0.01, f"Mean over seeds; band = 95 % CI. n = {len(data[(noises[0], topos[0])])} seeds per line.",
             fontsize=7, color="#6b6b6b")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "correct_over_time.png", dpi=150)
    plt.close(fig)

    # ---- 2. token spend over time (messages; + thinking if any)
    any_think = any(s["think"][-1] > 0 for v in data.values() for s in v)
    keys = [("tokens", "Message tokens, cumulative")] + ([("think", "Thinking tokens (est.), cumulative")] if any_think else [])
    fig, axes = panels(len(keys))
    for i, (k, title) in enumerate(keys):
        for j, nz in enumerate(noises):
            ax = axes[i, j]
            for t in topos:
                m, h, _ = mean_ci([s[k] for s in data[(nz, t)]])
                band(ax, x, m, h, t)
            style_axes(ax, f"{title}, σ = {nz}", "physical time (s)", "tokens")
    axes[0, 0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.text(0.01, 0.01, "Mean over seeds; band = 95 % CI. Rule-based agents: tokens are message tokens only.",
             fontsize=7, color="#6b6b6b")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "tokens_over_time.png", dpi=150)
    plt.close(fig)

    def active_rate(seq, nz, t, key):
        """Rate per second averaged over runs still running at each second."""
        M = np.full((len(seq), len(x)), np.nan)
        for i, s in enumerate(seq):
            e = int(s["end"])
            v = rolling(key(s), 5)
            M[i, : e + 1] = v[: e + 1]
        m, h, n = mean_ci(M)
        keep = n >= 3
        return np.where(keep, m, np.nan), np.where(keep, h, np.nan)

    # ---- 3. messages per second over time
    fig, axes = panels()
    for j, nz in enumerate(noises):
        ax = axes[0, j]
        for t in topos:
            if t == "empty":
                continue
            m, h = active_rate(data[(nz, t)], nz, t, lambda s: s["msgs"])
            band(ax, x, m, h, t)
        style_axes(ax, f"Messages per second (5 s window), σ = {nz}", "physical time (s)", "messages / s")
    axes[0, 0].legend(fontsize=7, frameon=False, loc="upper right")
    fig.text(0.01, 0.01, "Mean over runs still running (drawn while ≥ 3); band = 95 % CI.", fontsize=7, color="#6b6b6b")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "messages_per_second.png", dpi=150)
    plt.close(fig)

    # ---- 4. actions over time, by type
    used = [ac for ac in ACTIONS if any(s["acts"][ac].sum() > 0 for v in data.values() for s in v)]
    fig, axes = panels(len(used), h=2.4)
    for i, ac in enumerate(used):
        for j, nz in enumerate(noises):
            ax = axes[i, j]
            for t in topos:
                m, h = active_rate(data[(nz, t)], nz, t, lambda s, ac=ac: s["acts"][ac])
                band(ax, x, m, h, t)
            style_axes(ax, f"{ac} per second, σ = {nz}", "physical time (s)" if i == len(used) - 1 else "", "per s")
    axes[0, 0].legend(fontsize=7, frameon=False, loc="upper right")
    fig.text(0.01, 0.005, "5 s window; mean over runs still running (≥ 3); band = 95 % CI.", fontsize=7, color="#6b6b6b")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(out / "actions_over_time.png", dpi=150)
    plt.close(fig)

    # ---- per-run scalars
    per = []
    for (nz, t), seq in data.items():
        for s in seq:
            dur = max(s["end"], 1.0)
            per.append(dict(noise=nz, topo=t, seed=s["r"]["seed"], correct=s["correct"][-1], wrong=s["wrong"][-1],
                            end=s["end"], tokens=s["n_tokens"], msgs=s["n_msgs"],
                            msg_rate=s["n_msgs"] / dur, success_rate=60 * s["correct"][-1] / dur,
                            t50=first_reach(s["correct"], 0.5 * n_free), t90=first_reach(s["correct"], 0.9 * n_free),
                            t100=first_reach(s["correct"], n_free)))

    # ---- 5. communication rate vs success rate
    fig, axes = panels(sharex=False)
    corr = {}
    rng = np.random.default_rng(0)
    for j, nz in enumerate(noises):
        ax = axes[0, j]
        P = [p for p in per if p["noise"] == nz and p["topo"] != "empty"]
        for t in topos:
            if t == "empty":
                continue
            Q = [p for p in P if p["topo"] == t]
            ax.scatter([p["success_rate"] for p in Q], [p["msg_rate"] for p in Q], s=28, color=COLOUR[t],
                       edgecolors="white", linewidths=1.0, label=LABEL[t], zorder=3)
        xs = np.array([p["success_rate"] for p in P])
        ys = np.array([p["msg_rate"] for p in P])
        rho, pv = stats.spearmanr(xs, ys)
        boots = []
        for _ in range(2000):
            idx = rng.integers(len(xs), size=len(xs))
            if len(set(xs[idx])) > 1 and len(set(ys[idx])) > 1:
                boots.append(stats.spearmanr(xs[idx], ys[idx])[0])
        lo, hi = np.percentile(boots, [2.5, 97.5])
        corr[nz] = (rho, lo, hi, pv, len(xs))
        style_axes(ax, f"Communication rate vs success rate, σ = {nz}", "correct shards per minute of run",
                   "messages / s (run mean)")
        ax.text(0.98, 0.03, f"Spearman ρ = {rho:.2f} [95 % CI {lo:.2f}, {hi:.2f}], p = {pv:.3g}, n = {len(xs)}",
                transform=ax.transAxes, fontsize=7, color=TEXT, va="bottom", ha="right")
    axes[0, 0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.text(0.01, 0.01, "One dot per run. Runs without communication omitted.", fontsize=7, color="#6b6b6b")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "communication_vs_success.png", dpi=150)
    plt.close(fig)

    # ---- 6. time to 50 % / 90 % / 100 % correct (censored at cap)
    fig, axes = plt.subplots(1, len(noises), figsize=(5.2 * len(noises), 3.4), squeeze=False)
    for j, nz in enumerate(noises):
        ax = axes[0, j]
        for k, (key, off) in enumerate([("t50", -0.22), ("t90", 0.0), ("t100", 0.22)]):
            for i, t in enumerate(topos):
                vals = [p[key] for p in per if p["noise"] == nz and p["topo"] == t]
                done = [v for v in vals if not np.isnan(v)]
                cens = len(vals) - len(done)
                xx = np.full(len(done), i + off) + rng.uniform(-0.05, 0.05, len(done))
                ax.scatter(xx, done, s=14, color=COLOUR[t], marker=["o", "s", "D"][k], edgecolors="white",
                           linewidths=0.6, zorder=3)
                if cens:
                    ax.scatter([i + off], [cap], s=30, color=COLOUR[t], marker="^", zorder=3)
                    ax.text(i + off, cap * 1.02, f"{cens}", fontsize=6, ha="center", color=TEXT)
        ax.set_xticks(range(len(topos)), [LABEL[t] for t in topos], rotation=25, ha="right", fontsize=7)
        style_axes(ax, f"Time to 50 % (●), 90 % (■), 100 % (◆) correct, σ = {nz}", "", "physical time (s)")
        ax.set_ylim(0, cap * 1.08)
    fig.text(0.01, 0.01, f"▲ at {cap:.0f} s with a count = runs that did not reach the level (censored).",
             fontsize=7, color="#6b6b6b")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "time_to_correct.png", dpi=150)
    plt.close(fig)

    # ---- statistics table
    L = [f"# Statistics: {sweep.name}", "",
         f"{len(rows)} runs; {n_free} free shards; cap {cap:.0f} s physical time. Means with 95 % t-intervals over seeds. "
         "Rank tests: Kruskal-Wallis across graphs; pairwise Mann-Whitney U (two-sided), Holm-corrected; "
         "effect size Cliff's δ (positive = first graph larger). Times to a level are censored at the cap "
         "(entered as the cap in rank tests).", ""]
    for nz in noises:
        L += [f"## Noise σ = {nz}", "", "| graph | n | correct at end | wrong | solved | median time to 100 % (s) | "
              "message tokens | messages / s |", "|---|---|---|---|---|---|---|---|"]
        for t in topos:
            P = [p for p in per if p["noise"] == nz and p["topo"] == t]
            def mc(key):
                m, h, _ = mean_ci([p[key] for p in P])
                return f"{m:.1f} ± {h:.1f}" if not np.isnan(h) else f"{m:.1f}"
            t100 = [p["t100"] for p in P]
            solved = sum(not np.isnan(v) for v in t100)
            med = np.median([v if not np.isnan(v) else np.inf for v in t100])
            L.append(f"| {LABEL[t]} | {len(P)} | {mc('correct')} | {mc('wrong')} | {solved}/{len(P)} | "
                     f"{'>' + str(int(cap)) if np.isinf(med) else f'{med:.0f}'} | {mc('tokens')} | {mc('msg_rate')} |")
        L.append("")
        for key, name in [("correct", "correct at end"), ("t50", "time to 50 %"), ("t100", "time to 100 %"),
                          ("tokens", "message tokens")]:
            groups = {t: np.array([p[key] if not np.isnan(p[key]) else cap for p in per
                                   if p["noise"] == nz and p["topo"] == t]) for t in topos}
            valid = [g for g in groups.values() if len(g)]
            if key == "tokens":
                groups = {t: g for t, g in groups.items() if t != "empty"}
                valid = list(groups.values())
            if all(np.all(g == valid[0][0]) for g in valid):
                L.append(f"- **{name}**: identical in all runs; no test.")
                continue
            H, pk = stats.kruskal(*valid)
            pairs = list(itertools.combinations(groups, 2))
            ps, ds = [], []
            for u, v in pairs:
                if np.all(groups[u] == groups[v][0]) and np.all(groups[v] == groups[v][0]):
                    ps.append(1.0)
                else:
                    ps.append(stats.mannwhitneyu(groups[u], groups[v], alternative="two-sided").pvalue)
                ds.append(cliffs_delta(groups[u], groups[v]))
            adj = holm(np.array(ps))
            sig = [f"{LABEL[u]} vs {LABEL[v]}: δ = {d:+.2f}, p_adj = {pa:.3g}"
                   for (u, v), d, pa in zip(pairs, ds, adj) if pa < 0.05]
            L.append(f"- **{name}**: Kruskal-Wallis H = {H:.1f}, p = {pk:.3g}. "
                     + (f"Significant pairs (Holm p < 0.05): {'; '.join(sig)}." if sig else "No pair significant after Holm correction."))
        rho, lo, hi, pv, n = corr[nz]
        L += [f"- **communication rate vs success rate** (runs with communication): Spearman ρ = {rho:.2f} "
              f"[bootstrap 95 % CI {lo:.2f}, {hi:.2f}], p = {pv:.3g}, n = {n}.", ""]
    (out / "stats.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print("figures:", sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
