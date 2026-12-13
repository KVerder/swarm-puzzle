"""[H] Export a run log to a self-contained HTML replay viewer (one file, open in a browser).

Replays the log to recover every placement pose, embeds the shard meshes (local frames,
per-triangle glaze colours) and the event timeline as JSON, and writes viewer HTML that
uses three.js from a CDN. Slider = tick; colour modes: glaze, owner, correct/wrong.

Usage: uv run python scripts/export_viewer.py runs/<run>.jsonl build/p30_h0_s1 out.html
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np

from swarm.asset import load_puzzle
from swarm.runlog import read_log, replay
from swarm.scoring import pose_ok

TEMPLATE = Path(__file__).with_name("viewer_template.html")


def export(log_path, puzzle_dir, out_html):
    pz = load_puzzle(puzzle_dir)
    recs = read_log(log_path)
    hdr = recs[0]
    # replay tick by tick, diffing placements to get events with poses
    from swarm.engine import EngineConfig, World
    import networkx as nx
    g = nx.Graph()
    g.add_nodes_from(range(hdr["n_agents"]))
    g.add_edges_from(tuple(e) for e in hdr["edges"])
    w = World(pz, g, EngineConfig(**hdr["engine"]), ownership={int(k): v for k, v in hdr["ownership"].items()})
    pending = {}
    for r in recs[1:]:
        if r["type"] == "action":
            pending.setdefault(r["tick"], []).append(r)
    end = max(r["tick"] for r in recs if r["type"] in ("tick", "final"))
    events = []
    placed = {sid: None for sid in w.placed()}
    for t in range(end):
        for a in pending.get(t, []):
            if "message" in a:
                w.submit_message(a["agent"], a["message"]["to"], a["message"]["text"])
            else:
                w.submit(a["agent"], tuple(a["action"]))
        w.step()
        now = set(w.placed())
        for sid in sorted(now - set(placed)):
            P = w.shards[sid].pose
            events.append({"t": t, "s": sid, "pose": np.round(P, 7).T.reshape(-1).tolist(),
                           "owner": w.shards[sid].owner,
                           "ok": bool(pose_ok(P, pz.shards[sid].true_pose))})
            placed[sid] = True
        for sid in sorted(set(placed) - now):
            events.append({"t": t, "s": sid, "pose": None})
            placed.pop(sid)
    shards = []
    for s in pz.shards:
        V = s.mesh.vertices[s.mesh.faces].reshape(-1, 3).astype(np.float32)
        C = np.repeat(s.face_colours.astype(np.uint8), 3, axis=0)
        shards.append({"id": s.id, "v": base64.b64encode(V.tobytes()).decode(),
                       "c": base64.b64encode(C.tobytes()).decode(),
                       "anchor": s.id in pz.anchors,
                       "anchor_pose": np.round(s.true_pose, 7).T.reshape(-1).tolist() if s.id in pz.anchors else None})
    data = {"meta": {"log": str(log_path), "puzzle": str(puzzle_dir), "n_agents": hdr["n_agents"],
                     "ticks": end, "engine": hdr["engine"], "final": recs[-1].get("scores", {})},
            "shards": shards, "events": events}
    html = TEMPLATE.read_text().replace("/*__DATA__*/null", json.dumps(data))
    Path(out_html).write_text(html)
    print(f"{out_html}: {len(events)} events, {end} ticks, {len(shards)} shards, {len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    export(*sys.argv[1:4])
