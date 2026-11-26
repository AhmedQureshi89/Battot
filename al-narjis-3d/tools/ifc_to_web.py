"""Convert an IFC model (e.g. exported from Revit) into a web-ready GLB plus a measurement report.

Usage:
    python tools/ifc_to_web.py model.ifc out_dir [--storey "Basement"] [--list]

    --list      print storeys and element counts, then stop
    --storey    keep only elements contained in storeys whose name contains this text
                (case-insensitive; repeat the flag for several storeys)

Writes:
    out_dir/<storey-slug>.glb   meshes in metres, Y-up (three.js / glTF convention),
                                one node per element named "IfcClass|Name|GlobalId"
    out_dir/<storey-slug>.json  report: storey elevations, doors/windows with sizes,
                                stairs, rooms (IfcSpace) and wall lengths, all in metres

Needs: pip install ifcopenshell trimesh numpy
"""
import argparse
import collections
import json
import multiprocessing
import os
import re

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
import ifcopenshell.util.unit as uu
import numpy as np
import trimesh

SKIP = {"IfcOpeningElement", "IfcDistributionPort", "IfcAnnotation", "IfcGrid", "IfcVirtualElement",
        "IfcSite", "IfcBuilding", "IfcBuildingStorey", "IfcProject"}


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "model"


def storey_of(el):
    c = ue.get_container(el)
    while c is not None and not c.is_a("IfcBuildingStorey"):
        c = ue.get_aggregate(c) or ue.get_container(c)
    return c


def colour(m):
    d = getattr(m, "diffuse", None)
    if d is None:
        return [0.8, 0.8, 0.8, 1.0]
    rgb = [d.r(), d.g(), d.b()] if hasattr(d, "r") else list(d)[:3]
    a = 1.0 - (getattr(m, "transparency", 0.0) or 0.0)
    return [float(rgb[0]), float(rgb[1]), float(rgb[2]), float(a if a == a else 1.0)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ifc")
    ap.add_argument("out", nargs="?", default="out")
    ap.add_argument("--storey", action="append", default=[])
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    f = ifcopenshell.open(a.ifc)
    scale = uu.calculate_unit_scale(f)  # project length unit -> metres
    storeys = sorted(f.by_type("IfcBuildingStorey"), key=lambda s: (s.Elevation or 0))
    if a.list or not a.storey:
        print(f"schema {f.schema}, length unit scale {scale}")
        for s in storeys:
            n = collections.Counter(e.is_a() for e in ue.get_decomposition(s) if e.is_a("IfcProduct"))
            print(f"  storey {s.Name!r:30} elevation {(s.Elevation or 0) * scale:8.2f} m  "
                  + ", ".join(f"{k.replace('Ifc', '')} {v}" for k, v in n.most_common(8)))
        if a.list:
            return

    want = [w.lower() for w in a.storey]
    picked = [s for s in storeys if not want or any(w in (s.Name or "").lower() for w in want)]
    elements = [e for s in picked for e in ue.get_decomposition(s)
                if e.is_a("IfcProduct") and e.is_a() not in SKIP and getattr(e, "Representation", None)]
    print(f"{len(elements)} elements in {[s.Name for s in picked]}")

    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    settings.set("apply-default-materials", True)
    it = ifcopenshell.geom.iterator(settings, f, multiprocessing.cpu_count(), include=elements)
    scene = trimesh.Scene()
    mats = {}
    report = collections.defaultdict(list)
    if it.initialize():
        while True:
            sh = it.get()
            el = f.by_id(sh.id)
            g = sh.geometry
            v = np.array(g.verts, dtype=np.float64).reshape(-1, 3)
            v = np.column_stack([v[:, 0], v[:, 2], -v[:, 1]])  # IFC Z-up -> glTF Y-up
            fa = np.array(g.faces, dtype=np.int64).reshape(-1, 3)
            mids = np.array(g.material_ids, dtype=np.int64) if len(g.material_ids) else np.zeros(len(fa), int)
            node = f"{el.is_a()}|{el.Name or ''}|{el.GlobalId}"
            for mi in np.unique(mids):
                sel = fa[mids == mi]
                if not len(sel):
                    continue
                m = g.materials[mi] if 0 <= mi < len(g.materials) else None
                key = (m.name if m is not None else "default")
                if key not in mats:
                    c = colour(m) if m is not None else [0.8, 0.8, 0.8, 1]
                    mats[key] = trimesh.visual.material.PBRMaterial(
                        name=key, baseColorFactor=[int(x * 255) for x in c], metallicFactor=0.0,
                        roughnessFactor=0.8, alphaMode="BLEND" if c[3] < 0.99 else "OPAQUE", doubleSided=True)
                used = np.unique(sel)
                remap = -np.ones(len(v), dtype=np.int64)
                remap[used] = np.arange(len(used))
                mesh = trimesh.Trimesh(v[used], remap[sel], process=False)
                mesh.visual = trimesh.visual.TextureVisuals(material=mats[key])
                scene.add_geometry(mesh, node_name=f"{node}|{key}", geom_name=f"{node}|{key}")
            # report
            lo, hi = v.min(0), v.max(0)
            item = {"name": el.Name, "type": getattr(ue.get_type(el), "Name", None), "id": el.GlobalId,
                    "center": [round(x, 3) for x in ((lo + hi) / 2)], "size": [round(x, 3) for x in (hi - lo)]}
            if el.is_a("IfcDoor") or el.is_a("IfcWindow"):
                item["overall_width"] = round((el.OverallWidth or 0) * scale, 3)
                item["overall_height"] = round((el.OverallHeight or 0) * scale, 3)
            if el.is_a("IfcSpace"):
                item["long_name"] = el.LongName
            report[el.is_a()].append(item)
            if not it.next():
                break

    os.makedirs(a.out, exist_ok=True)
    base = os.path.join(a.out, slug("-".join(s.Name or "storey" for s in picked)))
    scene.export(base + ".glb")
    summary = {
        "source": os.path.basename(a.ifc), "schema": f.schema,
        "storeys": [{"name": s.Name, "elevation_m": round((s.Elevation or 0) * scale, 3)} for s in storeys],
        "picked": [s.Name for s in picked],
        "counts": {k: len(v) for k, v in sorted(report.items())},
        "elements": report,
    }
    json.dump(summary, open(base + ".json", "w"), indent=1, ensure_ascii=False)
    print(f"wrote {base}.glb ({os.path.getsize(base + '.glb') / 1e6:.1f} MB) and {base}.json")
    print("counts:", summary["counts"])


if __name__ == "__main__":
    main()
