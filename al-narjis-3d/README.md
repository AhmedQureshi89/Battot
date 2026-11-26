# Villa Al Narjis · Basement Living Area in 3D

A concept 3D visual of the **Living Area (الصالة بجوار المسبح)**, traced from the PDF of sheet **B-02**, built in three.js and rendered with three different engines.

> **Not for construction.** Dimensions are traced from a PDF, the ceiling height is assumed, and the stair, lift and
> the rest of the basement are not modelled. The architect reviewed it on 2026-11-26 and found the measurements
> do not match the design. Execution is built only from the architect's Revit model and issued drawings.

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
| Real furniture models | see below | Khronos glTF Sample Assets |

Coordinates: metres, origin at the inside north-west corner of the living area, +X east, +Z south (toward the pool), +Y up.

## Files

| Path | What it is |
|---|---|
| `index.html` | The interactive model. Real-time (three.js WebGL) and path-traced (three-gpu-pathtracer) modes, day/evening light, camera views, dimensions. Open it in Chrome, Edge, Safari or Firefox. |
| `tools/capture.cjs` | Headless capture: screenshots, path-traced stills, and GLB export. |
| `blender/render_cycles.py` | Renders the exported GLB with Blender Cycles (the `bpy` pip package). |
| `models/` | Real furniture models as glTF: `<name>.json` (geometry embedded) + `.webp` textures, 1024 px max. |
| `tools/optimize-model.mjs`, `tools/gltf-to-web.mjs` | Shrink a model, then split it into web-host-friendly `.json` + `.webp` files. |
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

## Real furniture models

The page has a **Furniture** switch: *Real models* (default) or *Simple blocks* (the exact S1 / T1 boxes).
The models load from `models/`, so open the page through a web server (`npx serve .`), not by double-clicking the file.

| Model | Used as | Size in scene | Licence |
|---|---|---|---|
| GlamVelvetSofa | S1 sofa ×2, recoloured ivory | stretched to 3000 × 950 (model is 2188 × 1023) | © 2021 Wayfair LLC, Eric Chadwick, CC BY 4.0 |
| SpecularSilkPouf | floor pouf ×2, recoloured terracotta | real size Ø610 × 200 | © 2023 Wayfair LLC, Eric Chadwick, CC BY 4.0 |
| IridescenceLamp | table lamp ×2 | real size Ø300 × 476 | © Wayfair LLC, Eric Chadwick, CC BY 4.0 |
| IridescentDishWithOlives | dish on T1 | real size Ø460 | © Wayfair LLC, Eric Chadwick, CC BY 4.0 |
| DiffuseTransmissionPlant | potted plant, SE corner | real size | mesh CC0 (Rico Cilliers), materials © Darmstadt Graphics Group, CC BY 4.0 |
| GlassVaseFlowers | vases on credenza | real size | CC0 (Eric Chadwick, Rico Cilliers) |

Source: https://github.com/KhronosGroup/glTF-Sample-Assets. Cushions on the real sofas are placed by ray-casting onto the sofa's back and seat.

## Rebuilding from the architect's BIM model (IFC)

A Revit `.rvt` file can't be read without Revit: its geometry is stored in undocumented, compressed Autodesk
streams. The open **IFC** export carries the same 3D model (walls, doors, windows, stairs, slabs, rooms, levels)
with exact sizes, and `tools/ifc_to_web.py` turns it into a GLB for this page plus a measurement report.

```bash
pip install ifcopenshell trimesh numpy
python tools/ifc_to_web.py model.ifc out --list                 # storeys + element counts
python tools/ifc_to_web.py model.ifc out --storey "Basement"    # -> out/basement.glb + out/basement.json
```

Tested on a public Revit-exported IFC (doors 0.91 × 2.11 m, windows, walls and storey heights came through exactly).

**Revit export settings:** File → Export → IFC → *IFC 2x3 Coordination View 2.0* (or *IFC4 Reference View*) →
Modify setup → tick *Export base quantities* and *Export rooms*; detail level *Medium*.
