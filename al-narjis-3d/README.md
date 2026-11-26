# Villa Al Narjis · Basement Living Area in 3D

A measured 3D model of the **Living Area (الصالة بجوار المسبح)** from sheet **B-02**, built in three.js and rendered with three different engines.

| Item | Value | Source |
|---|---|---|
| Room | 7.95 × 5.89 m (46.8 m²) | B-02 dimensions |
| Ceiling | 3.00 m finished, 3.25 m soffit | **Assumed** (B-04: heights depend on MEP coordination) |
| S1 sofa ×2 | 3000 × 950 | B-02 schedule |
| T1 coffee table ×2 | Ø900 | B-02 schedule |
| L1 downlights ×6 | 2700 c/c, 3000 K | B-04 |
| L2 cove light | N, E, W slots, 3000 K | B-04 |
| F1 floor | porcelain, limestone look, 600 × 1200 | B-03 |
| Pool | 8.10 × 2.80 m, P1 mosaic | B-02 / B-03 |
| Rug, credenza, oak fin screen, decor | new proposals | this model |

Coordinates: metres, origin at the inside north-west corner of the living area, +X east, +Z south (toward the pool), +Y up.

## Files

| Path | What it is |
|---|---|
| `index.html` | The interactive model. Real-time (three.js WebGL) and path-traced (three-gpu-pathtracer) modes, day/evening light, camera views, dimensions. Open it in Chrome, Edge, Safari or Firefox. |
| `tools/capture.cjs` | Headless capture: screenshots, path-traced stills, and GLB export. |
| `blender/render_cycles.py` | Renders the exported GLB with Blender Cycles (the `bpy` pip package). |
| `renders/` | Output images used in the "Compare render engines" panel. |

## Pipeline

```
three.js scene (index.html, measured)
   ├── real-time WebGL ............ in the browser, 60 fps
   ├── three-gpu-pathtracer ....... in the browser, progressive "photo mode"
   └── GLB export ─► Blender Cycles ... offline hero renders (AI denoised)
```

### Re-render

```bash
# 1. local copies of the CDN libraries (the page loads them from jsDelivr)
npm i three@0.187.0 three-mesh-bvh@0.9.18 three-gpu-pathtracer@0.0.28 --prefix /tmp/libs
export LIB_DIR=/tmp/libs/node_modules OUT_DIR=out

# 2. screenshots / path-traced still / GLB
node tools/capture.cjs shots hero:day,hero:eve
node tools/capture.cjs pt 256 hero day
node tools/capture.cjs glb                     # -> out/living-area.glb + out/scene.json

# 3. Blender Cycles
pip install bpy==5.3.0
python blender/render_cycles.py --glb out/living-area.glb --spec out/scene.json \
       --out out/cycles-hero-day.png --view hero --light day --samples 128 --res 1600x900
```

Views: `hero` (toward pool), `lounge` (toward credenza), `corner`, `plan`. Lights: `day`, `eve`.
