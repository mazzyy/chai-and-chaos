"""Blender: the owner's downloaded vehicles + the Sindh policeman -> clean static GLBs for Unreal (parked props).
Each model: import, join, length along +X (the longest side), real size, wheels on the ground, pivot at the centre
of its footprint, textures kept (GLB embeds them).  Lengths are real-world values for that kind of vehicle.
  Blender -b -P tools/hero/vehicles_owner.py -- <out dir>"""
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

OUT = Path(sys.argv[sys.argv.index("--") + 1:][0]); OUT.mkdir(parents=True, exist_ok=True)
DL = Path.home() / "Downloads" / "vehicles "
RAW = Path("/Volumes/CrucialSSD/GTA Pakistan data/moved-2026-12-04/veh-raw")
NC = Path.home() / "Downloads" / "new charactors"
# id: (file, size metres, 'L' = length along the longest side | 'H' = height)
ITEMS = {
    "VO_PoliceCar": (RAW / "police-car/source/Ford Crown Victoria Police Interceptor.blend", 5.4, "L"),
    "VO_Bike": (RAW / "red-motorcycle/base.obj", 1.95, "L"),
    "VO_DecoBus": (RAW / "decorative-pakistani-bus-with-passengers/base.obj", 3.1, "H"),
    "VO_DecoTruck": (RAW / "colorful-decorated-truck/base.obj", 9.5, "L"),
    "VO_Truck": (next((DL / "pakistani-truck-models/source").glob("*.glb")), 9.0, "L"),
    "VO_OldCar": (next((DL / "old-rusty-car/source").glob("*.*"), None), 4.1, "L"),
    "VO_Police": (NC / "pakistani-police-man-sindh-game-optimized/source/Dodi Exported 0.fbx", 1.76, "H"),
}
info = {}
for vid, (src, size, how) in ITEMS.items():
    if src is None or not Path(src).exists():
        info[vid] = "missing"; continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = str(src); ext = Path(s).suffix.lower()
    try:
        if ext == ".blend":
            with bpy.data.libraries.load(s, link=False) as (a, b):
                b.objects = list(a.objects)
            for o in b.objects:
                if o is not None and o.type == "MESH":
                    bpy.context.scene.collection.objects.link(o)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=s)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=s)
        elif ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=s)
        else:
            info[vid] = f"unknown type {ext}"; continue
    except Exception as e:
        info[vid] = f"import failed {e}"; continue
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if ext == ".obj":                                                # Tripo OBJ: the mtl names no texture
        tex = Path(s).parent / "texture_diffuse.png"
        m = bpy.data.materials.new(vid); m.use_nodes = True
        t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(tex))
        m.node_tree.links.new(t.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
        for o in ms:
            o.data.materials.clear(); o.data.materials.append(m)
    if ext == ".blend":                                              # relink the textures shipped beside the .blend
        tdir = Path(s).parent.parent / "textures"
        for im in bpy.data.images:
            cand = tdir / Path(im.filepath.replace("\\", "/")).name
            if cand.exists():
                im.filepath = str(cand); im.reload()
    if not ms:
        info[vid] = "no mesh"; continue
    for o in bpy.context.scene.objects:
        o.select_set(o in ms)
    bpy.context.view_layer.objects.active = ms[0]
    for o in ms:                                                     # bake parent transforms, drop armatures
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
        for m in list(o.modifiers):
            if m.type == "ARMATURE":
                o.modifiers.remove(m)
    if len(ms) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    pts = [v.co.copy() for v in o.data.vertices]
    lo = Vector([min(p[k] for p in pts) for k in range(3)]); hi = Vector([max(p[k] for p in pts) for k in range(3)])
    ext3 = hi - lo
    if ext3.y > ext3.x:                               # longest side along X (Unreal forward)
        o.rotation_euler = (0, 0, math.radians(90)); bpy.ops.object.transform_apply(rotation=True)
        pts = [v.co.copy() for v in o.data.vertices]
        lo = Vector([min(p[k] for p in pts) for k in range(3)]); hi = Vector([max(p[k] for p in pts) for k in range(3)])
        ext3 = hi - lo
    k = size / (ext3.x if how == "L" else ext3.z)
    o.location = (-(lo.x + hi.x) / 2 * k, -(lo.y + hi.y) / 2 * k, -lo.z * k)
    o.scale = (k, k, k)
    bpy.ops.object.transform_apply(location=True, scale=True)
    o.name = vid
    n = len(o.data.polygons)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{vid}.glb"), export_format="GLB", use_selection=True, export_apply=True)
    info[vid] = dict(src=s, faces=n, size_m=[round(ext3.x * k, 2), round(ext3.y * k, 2), round(ext3.z * k, 2)])
(OUT / "vehicles.json").write_text(json.dumps(info, indent=1))
print("[veh-owner]", json.dumps(info))
