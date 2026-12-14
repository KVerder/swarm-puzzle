"""Plot logical solve times and render the last trial in the standard 3D table scene."""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from swarm.full_actions import pose_matrix, pose_list
from swarm.engine import count_tokens
from swarm.events import completed_actions
from swarm.physics import PhysicsConfig, _path_point, _slerp, minjerk_s
from swarm.physrun import encode_snapshots


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def playback_clock(seconds, fps):
    speed = max(1.0, seconds / 30)
    count = max(1, math.ceil(min(seconds, 30) * fps))
    times = np.arange(count) * (speed / fps)
    # Show the terminal state in the last encoded frame, including sub-frame trials.
    times[-1] = seconds
    return times, speed


def snapshots(header, records, final, n_frames=None, speed=1.0, wall_total=0.0, *, fps=60):
    controller = (header.get("manifest") or {}).get("policy", "Mistral 7B")
    poses = {int(shard): np.array(pose) for shard, pose in header["poses"].items()}
    hands = {int(agent): np.array(point) for agent, point in header["hands"].items()}
    actions = sorted(completed_actions(header, records), key=lambda row: row["start"])
    motions = [row for row in actions if "motion" in row]
    interrupted = {row["event_id"] for row in records if row["type"] == "interrupted"}
    motions.extend(row for row in records if row["type"] == "scheduled" and
                   row.get("event_id") in interrupted and "motion" in row)
    motions.sort(key=lambda row: row["start"])
    messages = [row for row in actions if row["kind"] == "message"]
    fits = [row for row in actions if row["kind"] == "fit"]
    comparisons = [row for row in actions if row["kind"] in ("fit", "accept_compare")]
    collaboration = [row for row in actions if row["kind"] == "request_collaboration"]
    followed = [row for row in actions if row["kind"] in ("follow_request", "wait_for_update")]
    saved = []
    settled = {}
    last_event = max((row["end"] for row in actions), default=0)
    seconds = max(final["elapsed_sim_seconds"], last_event)
    if n_frames is None:
        times, speed = playback_clock(seconds, fps)
    else:
        times = np.linspace(0, seconds, n_frames)
    for now in times:
        frame_poses = {shard: pose.copy() for shard, pose in poses.items()}
        frame_hands = hands.copy()
        correct = 0
        for row in motions:
            if row["start"] > now:
                break
            shard = row["shard"] if "shard" in row else int(row["pair"][0].split(".")[0])
            mover = row.get("mover", row["agent"])
            key = id(row)
            if key in settled:
                moved, frame_hands[mover], gained = settled[key]
                frame_poses.update(moved)
                correct += gained
                continue
            offset = now - row["start"]
            current = frame_poses[shard]
            hand = frame_hands[mover]
            for segment in row["motion"]["segments"]:
                seconds = segment["duration"]
                fraction = minjerk_s(offset / seconds) if seconds else 1.0
                points = np.array(segment["points"])
                hand = _path_point(points, fraction) if len(points) > 1 else points[0]
                if "rotation" in segment:
                    q0, q1 = segment["rotation"]
                    current = np.concatenate((hand, _slerp(q0, q1, fraction)))
                if offset < seconds:
                    break
                offset -= seconds
            frame_poses[shard] = current
            frame_hands[mover] = hand
            for member, relative in row.get("followers", {}).items():
                frame_poses[int(member)] = pose_list(pose_matrix(current) @ relative)
            if now >= row["end"]:
                gained = (1 + len(row.get("followers", {}))) if row["kind"] == "snap" and row["result"] is True else 0
                correct += gained
                # Cache only shard motion. A hand-only inspection cannot pin a piece that another actor moves.
                moved = ({s: frame_poses[s] for s in [shard, *map(int, row.get("followers", {}))]}
                         if any("rotation" in seg for seg in row["motion"]["segments"]) else {})
                settled[key] = moved, hand, gained
        delivered = [row for row in messages if row["end"] <= now]
        beads = [
            (row["agent"], recipient, (now - row["end"]) / (0.4 * speed))
            for row in delivered
            if now - row["end"] <= 0.4 * speed
            for recipient in row["recipients"]
        ]
        for row in actions:
            if (
                "recipient" in row
                and row["kind"].startswith("request_")
                and 0 <= now - row["end"] <= 0.4 * speed
            ):
                beads.append((row["agent"], row["recipient"], (now - row["end"]) / (0.4 * speed)))
        for row in comparisons:
            if row["kind"] == "accept_compare" and 0 <= now - row["end"] <= 0.4 * speed:
                beads.append((row["agent"], row["requester"], (now - row["end"]) / (0.4 * speed)))
        helped = sum(row["end"] <= now and row["kind"] == "accept_compare" for row in actions)
        gifts = sum(row["end"] <= now and row["kind"] in ("give", "accept_transfer") for row in actions)
        checked = [r for r in actions if r["kind"] == "snap" and r["end"] <= now]
        missed = sum(r["result"] is False for r in checked)
        requested = sum(r["end"] <= now and r["kind"] == "request_compare" for r in actions)
        iterations = final.get("series_count", 10)
        clock_line = (
            f"t = {now:5.1f} s  |  trial wall time {final['wall_seconds']:.1f} s"
            f"  |  series active wall {wall_total:.1f} s ({iterations} iterations)"
        )
        if "compute_seconds" in final:
            clock_line = (
                f"Puzzle clock {now:.2f} s   |   trial compute {final['compute_seconds']:.1f} s"
                f"   |   {iterations} trial(s) compute {wall_total:.1f} s"
            )
        exact_tokens = "assembly_revision" in (header.get("manifest") or {}) and all("message_tokens" in row for row in delivered)
        token_sum = sum(row["message_tokens"] if exact_tokens else count_tokens(row["text"]) for row in delivered)
        lines = [
            f"{controller} | logical trial {header['trial']} ({speed:.2g}x playback)",
            clock_line,
            f"on the vase: {correct} of {final['total']}   |   snap checks {len(checked)}   wrong snaps {missed}",
            f"fits {sum(row['end'] <= now for row in fits)}   help requests {requested}   accepted {helped}   gives {gifts}",
            f"messages {len(delivered)}  ({'' if exact_tokens else 'about '}{token_sum} message tokens)",
        ]
        if "total_tokens" in final:
            lines.append(
                f"Model tokens, whole trial {final['total_tokens']:,}   |   group to date {final['cumulative_tokens']:,}"
            )
        if (header.get("manifest") or {}).get("verified_memory", 0) >= 7 and (collaboration or followed):
            sent = [row for row in collaboration if row["end"] <= now]
            reminders = sum(bool(row.get("reminder")) for row in sent)
            lines.append(f"Collaboration proposals {len(sent) - reminders}   reminders {reminders}"
                         f"   local follows {sum(row['end'] <= now for row in followed)}")
        active = [row for row in comparisons if row["start"] <= now < row["end"]]
        last = max((row for row in comparisons if row["end"] <= now), key=lambda r: r["end"], default=None)
        if active:
            lines.append(
                "Comparing faces   "
                + "   ".join(f"A{r['agent']}  {r['pair'][0]} / {r['pair'][1]}" for r in active)
            )
        if last:
            lines.append(
                f"Last reading   A{last['agent']}   {last['pair'][0]} / {last['pair'][1]}   {last['result']:.3f}"
            )
        saved.append(
            {
                "poses": np.array([frame_poses[s] for s in sorted(frame_poses)], np.float32),
                "hands": np.array([frame_hands[a] for a in sorted(frame_hands)], np.float32),
                "lines": lines,
                "beads": beads,
                "comparing": [(r["agent"], r["pair"]) for r in active],
            }
        )
    return saved


def plot_solve_times(folder, scores):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    trials = [row["trial"] for row in scores]
    solved = [row for row in scores if row["stop"] == "solved"]
    fig, panels = plt.subplots(2, 1, figsize=(8.2, 5.8), sharex=True, layout="constrained")
    for ax, key, label, color in [
        (panels[0], "elapsed_sim_seconds", "Simulated elapsed time (s)", "#226b89"),
        (
            panels[1],
            "compute_seconds" if "compute_seconds" in scores[0] else "wall_seconds",
            "Trial compute time (s)",
            "#a65534",
        ),
    ]:
        values = [
            row.get("solve_seconds", row[key]) if key == "elapsed_sim_seconds" else row[key] for row in solved
        ]
        ax.plot([row["trial"] for row in solved], values, "o-", color=color)
        if scores[-1].get("scored"):
            ax.axvline(scores[-1]["trial"], color="#92651a", alpha=0.35, linestyle=":")
        unsolved = [row for row in scores if row["stop"] != "solved"]
        if unsolved:
            ax.scatter(
                [row["trial"] for row in unsolved],
                [row[key] for row in unsolved],
                marker="x",
                color="#777777",
                label="Stopped before solving",
            )
            ax.legend()
        ax.set_ylabel(label)
        ax.grid(axis="y", alpha=0.25)
    panels[-1].set(xlabel="Iteration", xticks=trials)
    fig.suptitle(f"{folder.name} · {len(solved)} of {len(scores)} trials solved")
    fig.savefig(folder / "solve-times.png", dpi=200)
    plt.close(fig)


def render(folder, asset, workers):
    scores = read_rows(folder / "scores.jsonl")
    plot_solve_times(folder, scores)
    records = read_rows(folder / f"trial-{scores[-1]['trial']:02}.jsonl")
    header, final = records[0], {**records[-1], **scores[-1]}
    final["series_count"] = len(scores)
    fps = 60
    world_seed = (header.get("manifest") or {}).get("world_seed", header["trial"] - 1)
    scene = {
        "puzzle_dir": str(asset),
        "vase_path": "polyhaven-antique-ceramic-vase-01.glb",
        "n_agents": header["agents"],
        "edges": header["edges"],
        "seed": world_seed,
        "ownership": {int(k): v for k, v in header["ownership"].items()},
        "physics": vars(PhysicsConfig(seed=world_seed)),
        "size": (960, 432),
    }
    frames = snapshots(
        header,
        records,
        final,
        wall_total=sum(row.get("compute_seconds", row["wall_seconds"]) for row in scores),
        fps=fps,
    )
    encode_snapshots(folder / "final-trial.mp4", scene, fps, workers, frames)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--asset", type=Path, default=Path("build/p30_h0_s1"))
    parser.add_argument("--workers", type=int, default=5)
    options = parser.parse_args()
    render(options.folder, options.asset, options.workers)
