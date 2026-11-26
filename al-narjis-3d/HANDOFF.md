# Handoff: rebuild the basement from the Revit model (run on a Windows laptop with Revit)

This note is for the next Claude Code session, running **on the owner's laptop**. The cloud session that built
this folder could not open the Revit file (Revit only runs on Windows), so the next step moves here.

## Where things stand

| Done | Where |
|---|---|
| 3D model of the **Living Area** (7.95 × 5.89 m) from the PDF drawings B-00 to B-06 | `index.html` |
| Real furniture (Wayfair glTF models, CC BY 4.0) with a switch to simple S1/T1 blocks | `models/`, `index.html` |
| Real-time (three.js 0.187 WebGL) + path traced (three-gpu-pathtracer 0.0.28, **beta**) | `index.html` |
| Blender Cycles render pipeline (GLB export → `bpy` 5.3) | `blender/render_cycles.py`, `tools/capture.cjs` |
| **IFC → GLB converter** with a measurement report, tested on a Revit-exported sample | `tools/ifc_to_web.py` |
| Published page (private artifact): https://claude.ai/artifact/9tqLVFkz448mWwa3YcnPgU | |

Read `README.md` for the full file map, coordinates and licences.

### Known facts from the Revit file (names only, read from its internal streams)
- Revit **2025** model, about 194 MB. Levels: Basement (القبو), Ground floor, Level 1, Level 2, Roof.
- Views exist named `01 A BASEMENT FLOOR PLAN`, `08 B Basement Floor 2`, `16 STAIR 3D VIEW`.
- Families include `Series 9950 Sliding Glass Door` (probably the pool glazing), a curtain wall,
  6-16-4-16-6 double glazing, a cast-in-place concrete stair + handrail, a hydraulic home lift, rooflight domes.
- Geometry and measurements are **not** readable without Revit or Autodesk's cloud.

### Assumptions in the current model that the Revit data should replace
- Ceiling height 3.00 m (finished) and slab soffit 3.25 m: **guessed**.
- Glazing panel widths, pier positions, wall thicknesses (0.24 m), courtyard wall heights: scaled from the PDF.
- West side of the living area (oak fin screens) and the services cabinet: interpreted from thin lines on B-02.

## Next steps on the laptop

1. **Get the Revit file.** The owner will give you the Google Drive link in chat (it is not stored in this repo
   on purpose: it is a client's construction model). Save it as `al-narjis-3d/private/model.rvt`
   (`private/` is git-ignored).
2. **Export IFC from Revit 2025+.** Either ask the owner to click, or automate:
   File → Export → IFC → *IFC 2x3 Coordination View 2.0* → Modify setup → tick *Export base quantities*,
   *Export rooms*; detail *Medium*; whole model (not only the current view).
   Save as `al-narjis-3d/private/model.ifc`.
   Automation options if wanted: pyRevit CLI (`pyrevit run <script> <model>`) or a Revit journal file.
   Ask the owner before installing anything.
3. **Convert:**
   ```bash
   pip install ifcopenshell trimesh numpy
   python al-narjis-3d/tools/ifc_to_web.py al-narjis-3d/private/model.ifc al-narjis-3d/private/out --list
   python al-narjis-3d/tools/ifc_to_web.py al-narjis-3d/private/model.ifc al-narjis-3d/private/out --storey "<basement storey name>"
   ```
   Output: `<storey>.glb` (metres, Y-up, one node per element `IfcClass|Name|GlobalId`) and `<storey>.json`
   (door/window sizes, rooms, stairs, storey elevations).
4. **Rebuild in `index.html`.** Replace the procedural architecture (`buildArchitecture`, `buildCeilingAndLights`
   geometry, `buildCourtyard` walls/pool) with the IFC basement. Keep furniture, finishes, lights and UI.
   - Align: the page's origin is the inside north-west corner of the living area (+X east, +Z south to the pool).
     Find that corner in the IFC (the living room space / walls) and offset the GLB to match.
   - Restyle by IFC class: walls → lime plaster, floors → F1 porcelain, windows/curtain wall glass → glass material,
     stairs → limestone, keep the courtyard limestone.
   - Update `D` (dimensions) and the dimension labels from the IFC report, including the real ceiling height.
   - Ship the geometry the same way as `models/`: `.json` + `.webp` (see `tools/gltf-to-web.mjs`), because the
     artifact host does not serve `.glb`. Keep the IFC, RVT and raw GLB in `private/` (never commit them).
5. **Compare old vs new.** Render the same `hero` / `plan` views before and after (`tools/capture.cjs`) and list what changed
   (sizes, windows, stairs, lift, ceiling height).
6. **Publish** an update to the same artifact URL above, then commit and push.

## Running things locally
```bash
npx serve al-narjis-3d          # open http://localhost:3000 (models need a web server, not file://)
# headless captures need local copies of the CDN libraries:
npm i three@0.187.0 three-mesh-bvh@0.9.18 three-gpu-pathtracer@0.0.28 --prefix ../libs
LIB_DIR=../libs/node_modules node al-narjis-3d/tools/capture.cjs shots hero:day,plan:day
```
On a laptop with a real GPU, also check the **Path traced** mode: in the cloud it was only tested on a software
renderer, where colours came out scrambled after the real furniture was added (most likely memory limits).
