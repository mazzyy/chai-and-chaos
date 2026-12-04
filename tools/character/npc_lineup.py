"""Blender: line-up render of the prepared NPCs (build/npc/prep/<name>/<name>.blend from npc_prep.py) for the owner's
approval. Front and three-quarter view, names written under each person; also reports each person's height and
triangles per part.
  Blender -b -P tools/character/npc_lineup.py -- <prep dir> <out prefix>"""
import json
import math
import sys
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view

a = sys.argv[sys.argv.index("--") + 1:]
PREP, OUT = Path(a[0]), a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
names = sorted(p.name for p in PREP.iterdir() if (p / f"{p.name}.blend").exists())
GAP = 0.95
rows = []
for k, n in enumerate(names):
    with bpy.data.libraries.load(str(PREP / n / f"{n}.blend"), link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None]
    x = (k - (len(names) - 1) / 2) * GAP
    arm = next(o for o in objs if o.type == "ARMATURE")
    for o in objs:
        sc.collection.objects.link(o)
    arm.location.x += x
    parts = {o.name.rsplit("_", 1)[-1]: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.type == "MESH"}
    z1 = max((o.matrix_world @ v.co).z for o in objs if o.type == "MESH" for v in o.data.vertices) if False else None
    rows.append(dict(name=n, x=x, parts=parts))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
for r in rows:                                                 # height from the posed (evaluated) meshes
    zs = []
    for o in sc.objects:
        if o.type == "MESH" and o.name.startswith(r["name"] + "_"):
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            zs += [(o.matrix_world @ v.co).z for v in me.vertices]
            ev.to_mesh_clear()
    r["height_m"] = round(max(zs) - min(zs), 2) if zs else 0
sc.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception:
    pass
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 2600, 900
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.6, 0.66, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
bpy.ops.mesh.primitive_plane_add(size=60)
g = bpy.context.active_object; gm = bpy.data.materials.new("ground"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.33, 0.3, 1); g.data.materials.append(gm)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 3.2; sun.rotation_euler = (math.radians(50), 0, math.radians(-30)); sun.data.angle = math.radians(3)
span = (len(names) - 1) * GAP + 1.2
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"
shots = {"front": ((0, -12, 1.0), (math.radians(90), 0, 0)), "quarter": ((-6.5, -10.5, 1.2), (math.radians(87), 0, math.radians(-32)))}
out = {}
for shot, (loc, rot) in shots.items():
    cam.location = loc; cam.rotation_euler = rot
    cam.data.ortho_scale = span * (1.0 if shot == "front" else 1.05)
    sc.render.filepath = f"{OUT}_{shot}.png"
    bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.update()
    out[shot] = [(r["name"], *world_to_camera_view(sc, cam, __import__("mathutils").Vector((r["x"], 0, 0)))[:2]) for r in rows]
Path(f"{OUT}.json").write_text(json.dumps(dict(rows=rows, labels=out), indent=1))
print("[npc-lineup]", json.dumps([(r["name"], r["height_m"], r["parts"]) for r in rows]))
