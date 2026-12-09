"""Render the final state of a logged run (replayed from its JSONL) to a PNG and a GLB.

Correctly placed shards keep their glaze colours; wrongly placed shards are tinted red;
anchors are tinted green. Held (unplaced) shards are not drawn.

Usage: uv run python scripts/render_run.py runs/calibration/<run>.jsonl build/p30_h0_s1 out.png
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

from swarm.asset import load_puzzle
from swarm.geometry import apply
from swarm.render import contact_sheet, rasterise
from swarm.runlog import replay
from swarm.scoring import pose_ok, score_state


def main(log, puzzle_dir, out_png):
    pz = load_puzzle(puzzle_dir)
    w, ok, problems = replay(log, pz)
    if not ok:
        print("WARNING replay mismatch:", problems[:3])
    tris, cols, meshes = [], [], []
    for sid, P in w.poses().items():
        s = pz.shards[sid]
        V = apply(P, s.mesh.vertices)
        c = s.face_colours.astype(float)
        if sid in pz.anchors:
            c = 0.6 * c + 0.4 * np.array([60, 200, 60])
        elif not pose_ok(P, s.true_pose):
            c = 0.4 * c + 0.6 * np.array([230, 30, 30])
        tris.append(V[s.mesh.faces])
        cols.append(c)
        m = trimesh.Trimesh(V, s.mesh.faces, process=False)
        m.visual.face_colors = np.column_stack([c.astype(np.uint8), np.full(len(c), 255, np.uint8)])
        meshes.append(m)
    tris, cols = np.concatenate(tris), np.concatenate(cols)
    views = [(0, 10), (90, 10), (180, 10), (270, 10), (45, 60)]
    imgs = [rasterise(tris, cols, v, 256)[0] for v in views]
    from PIL import Image
    Image.fromarray(np.clip(contact_sheet(imgs), 0, 255).astype(np.uint8)).save(out_png)
    trimesh.Scene(meshes).export(str(Path(out_png).with_suffix(".glb")))
    print(score_state(pz, w.poses()), "->", out_png)


if __name__ == "__main__":
    main(*sys.argv[1:4])
