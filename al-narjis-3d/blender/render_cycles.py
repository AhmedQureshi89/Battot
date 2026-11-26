"""Render the Al Narjis living area GLB with Blender Cycles (offline path tracing).

Usage (with the `bpy` pip package, Blender 5.3):
    python render_cycles.py --glb living-area.glb --spec scene.json --out render.png \
        [--view hero] [--light day] [--samples 128] [--res 1600x900]

The GLB and scene.json come from `tools/capture.cjs glb` (exported from the three.js page),
so the geometry, materials, camera views and light positions are the same in every engine.
"""
import argparse
import json
import math
import time

import bpy
from mathutils import Matrix, Quaternion, Vector

ap = argparse.ArgumentParser()
ap.add_argument("--glb", required=True)
ap.add_argument("--spec", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--view", default="hero")
ap.add_argument("--light", default="day", choices=["day", "eve"])
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--res", default="1600x900")
ap.add_argument("--exposure", type=float, default=None)
ap.add_argument("--view-transform", dest="view_transform", default="Khronos PBR Neutral")
args = ap.parse_args()

spec = json.load(open(args.spec))
DAY = args.light == "day"

# three.js is Y-up, Blender is Z-up: (x, y, z) -> (x, -z, y)
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def bv(v):
    return Vector((v[0], -v[2], v[1]))


def look_rot(pos, target):
    return (target - pos).to_track_quat("-Z", "Y")


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args.glb)
scene = bpy.context.scene

# ---------------------------------------------------------------- materials
for mat in bpy.data.materials:
    if not mat.use_nodes:
        continue
    nt = mat.node_tree
    name = mat.name.lower()
    if name.startswith("glass"):
        # Arch-viz glass: transparent for light paths (no caustic blocking) + Fresnel reflection.
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        fres = nt.nodes.new("ShaderNodeFresnel")
        fres.inputs["IOR"].default_value = 1.5
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.0
        nt.links.new(fres.outputs["Fac"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(gl.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        continue
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        continue
    # practical lights: emission set per light scene
    emit = {"led_3000k": (2.0, 14.0), "downlight_lens": (0.0, 30.0), "linen_shade": (0.0, 2.5)}
    if name in emit:
        bsdf.inputs["Emission Strength"].default_value = emit[name][0 if DAY else 1]
    if name.startswith("olive_leaf") or name.startswith("grass"):
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
        # thin-leaf translucency: mix in a translucent BSDF
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.25
        trn = nt.nodes.new("ShaderNodeBsdfTranslucent")
        trn.inputs["Color"].default_value = (0.35, 0.42, 0.18, 1)
        nt.links.new(bsdf.outputs[0], mix.inputs[1])
        nt.links.new(trn.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])

for ob in scene.objects:
    if ob.type == "MESH" and ob.name.lower().startswith("glass"):
        ob.visible_shadow = False

# ---------------------------------------------------------------- world sky
world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
wn = world.node_tree
bg = wn.nodes["Background"]
sun_spec = next(l for l in spec["lights"] if l["type"] == "DirectionalLight")
sun_dir = (bv(sun_spec["pos"]) - bv(sun_spec["target"])).normalized()  # toward the sun
if DAY:
    sky = wn.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t
            break
        except TypeError:
            continue
    try:
        sky.sun_disc = False
        sky.sun_elevation = math.asin(sun_dir.z)
        sky.sun_rotation = math.atan2(sun_dir.x, sun_dir.y)
        sky.altitude = 600
    except AttributeError:
        pass
    wn.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.35
else:
    bg.inputs[0].default_value = (0.012, 0.016, 0.035, 1)
    bg.inputs[1].default_value = 1.0

# ---------------------------------------------------------------- lights
def add_light(kind, name, loc, rot=None, **props):
    data = bpy.data.lights.new(name, kind)
    for k, v in props.items():
        setattr(data, k, v)
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = loc
    if rot is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rot
    return ob


def hexcol(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


for l in spec["lights"]:
    if l["rasterOnly"]:
        continue
    col = hexcol(l["color"])
    pos = bv(l["pos"])
    role = l["role"]
    if l["type"] == "DirectionalLight":
        if DAY:
            add_light("SUN", "sun", pos, look_rot(pos, bv(l["target"])), energy=4.5, color=col, angle=math.radians(1.2))
    elif l["type"] == "SpotLight":
        if DAY and role in ("L1", "uplight"):
            continue
        energy = 45 if role == "L1" else 90
        add_light("SPOT", l["name"], pos, look_rot(pos, bv(l["target"])), energy=energy, color=col,
                  spot_size=2 * l["angle"], spot_blend=l["penumbra"], shadow_soft_size=0.03)
    elif l["type"] == "RectAreaLight":
        q3 = Quaternion((l["quaternion"][3], l["quaternion"][0], l["quaternion"][1], l["quaternion"][2]))
        rot = (C @ q3.to_matrix() @ C.inverted()).to_quaternion()
        area = l["width"] * l["height"]
        energy = (6 if DAY else 40) * area / 0.5
        add_light("AREA", l["name"], pos, rot, energy=energy, color=col, shape="RECTANGLE",
                  size=l["width"], size_y=l["height"])
    elif l["type"] == "PointLight":
        if not DAY:
            add_light("POINT", l["name"], pos, energy=18, color=col, shadow_soft_size=0.04)

# Portal over the glazing: guides sky sampling through the glass (less noise, no extra light).
fill = next((l for l in spec["lights"] if l["name"] == "window_fill"), None)
if fill:
    q3 = Quaternion((fill["quaternion"][3], fill["quaternion"][0], fill["quaternion"][1], fill["quaternion"][2]))
    rot = (C @ q3.to_matrix() @ C.inverted()).to_quaternion() @ Quaternion((0, 1, 0), math.pi)  # face the courtyard
    p = add_light("AREA", "glazing_portal", bv(fill["pos"]) + Vector((0, -0.08, 0)), rot, shape="RECTANGLE",
                  size=fill["width"] + 0.4, size_y=fill["height"] + 0.2)
    p.data.cycles.is_portal = True

# ---------------------------------------------------------------- camera
v = spec["views"][args.view]
cam_data = bpy.data.cameras.new("cam")
cam_data.sensor_fit = "VERTICAL"
cam_data.angle_y = math.radians(v["fov"])
cam_data.clip_start = 0.05
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
cam.location = bv(v["pos"])
cam.rotation_mode = "QUATERNION"
cam.rotation_quaternion = look_rot(bv(v["pos"]), bv(v["target"]))
scene.camera = cam

# ---------------------------------------------------------------- render settings
rx, ry = (int(x) for x in args.res.split("x"))
r = scene.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y, r.resolution_percentage = rx, ry, 100
r.image_settings.file_format = "PNG"
r.filepath = args.out
cy = scene.cycles
cy.device = "CPU"
cy.samples = args.samples
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.02
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 10, 5, 4
cy.transmission_bounces, cy.transparent_max_bounces = 8, 12
cy.sample_clamp_indirect = 8.0
cy.blur_glossy = 1.0
ap_view = args.view_transform
try:
    scene.view_settings.view_transform = ap_view
    if ap_view == "AgX":
        scene.view_settings.look = "AgX - Punchy"
except TypeError:
    scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = args.exposure if args.exposure is not None else (1.5 if DAY else 0.7)

t0 = time.time()
bpy.ops.render.render(write_still=True)
print(f"Rendered {args.view}/{args.light} {rx}x{ry} @ {args.samples} spp in {time.time() - t0:.0f}s -> {args.out}")
