# Work log

Chronological log of what was built, tested and decided. Newest at the bottom.

## 2026-12-09

- Repo initialised. Python 3.13 via `uv`; deps: numpy, scipy, trimesh, manifold3d, networkx, pillow, pytest.
- **Asset check.** The GLB in the folder is Poly Haven `antique_ceramic_vase_01` by James Ray Cock (blue floral transferware pattern, i.e. the vase the session summary means). License CC0, verified on [polyhaven.com/a/antique_ceramic_vase_01](https://polyhaven.com/a/antique_ceramic_vase_01) and [polyhaven.com/license](https://polyhaven.com/license), so committing it to a public repo is allowed. Mesh: 5024 verts / 9408 tris, one material, 2048² base-colour texture. Bounds 25.5 × 44.0 × 25.5 cm (Y up).
  - Not watertight as loaded, because UV seams split vertices. After merging vertices ignoring UV/normals: 4706 verts, watertight, consistent winding, Euler 2, one component → a valid closed volume. **No Blender repair or solidify needed.**
  - Hollow, open-top vessel. Wall thickness by ray cast from the axis: ~11 mm (y=5 cm), 15 mm (y=15, 25 cm), 13 mm (y=35 cm), 9 mm (rim). Floor ~27 mm thick.
