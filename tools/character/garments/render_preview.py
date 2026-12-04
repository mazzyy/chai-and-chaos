"""Render front / side / back / three-quarter previews of drape.blend (body + garments).

blender -b <out>/drape.blend -P render_preview.py -- <out_dir> [--fabric fabric.png] [--res 1024]
Writes <out>/preview_{front,side,back,threequarter}.png and preview_sheet.png.
"""
import sys, os, math, argparse
import bpy
import numpy as np
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--fabric", default=""); ap.add_argument("--res", type=int, default=1024)
ap.add_argument("--tile-cm", type=float, default=14.0)
ap.add_argument("--hide", default="", help="comma list of name prefixes to leave out")
ap.add_argument("--views", default="front,side,back,threequarter")
ap.add_argument("--tag", default="")
a = ap.parse_args(argv)

sc = bpy.context.scene
body = bpy.data.objects["BodyCollider"]
arm = next(o for o in sc.objects if o.type == "ARMATURE")
garments = [o for o in sc.objects if o.type == "MESH" and (o.name in ("shalwar", "kameez", "collar", "placket", "yoke") or o.name.startswith(("cuff_", "button_", "pleat_", "facing_")))]
for o in [o for o in garments if a.hide and o.name.startswith(tuple(a.hide.split(",")))]:
    o.hide_render = True
garments = [o for o in garments if not (a.hide and o.name.startswith(tuple(a.hide.split(","))))]
for o in garments:
    o.hide_render = False
    for m in list(o.modifiers):
        if m.type == "COLLISION":
            o.modifiers.remove(m)
for m in list(body.modifiers):
    body.modifiers.remove(m)
body.hide_render = False

V = np.array([v.co for v in body.data.vertices])
zmin, zmax = V[:, 2].min(), V[:, 2].max(); CM = 0.01; H = 178 * CM; zmax = zmin + H
ua = lambda n: np.array(arm.matrix_world @ arm.data.bones[n].head_local)
LEFT = ua("upperarm_l") - ua("upperarm_r"); LEFT[2] = 0; LEFT /= np.linalg.norm(LEFT)
FWD = np.cross(LEFT, [0, 0, 1.0])
if (ua("ball_l") - ua("foot_l")) @ FWD < 0:
    FWD = -FWD
ctr = np.array([V[:, 0].mean(), V[:, 1].mean(), (zmin + zmax) / 2])


def mat_skin():
    m = bpy.data.materials.new("skin"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.25, 0.17, 1)
    b.inputs["Roughness"].default_value = 0.55
    return m


def mat_fabric():
    m = bpy.data.materials.new("fabric"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.9
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.3
    if a.fabric and os.path.exists(a.fabric):
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        s = 1.0 / (a.tile_cm * CM); mp.inputs["Scale"].default_value = (s, s, s)
        im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(a.fabric)
        im.projection = "BOX"; im.projection_blend = 0.3
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], im.inputs["Vector"])
        nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.05 * CM
        nt.links.new(im.outputs["Color"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    else:
        b.inputs["Base Color"].default_value = (0.82, 0.78, 0.68, 1)
    return m


body.data.materials.clear(); body.data.materials.append(mat_skin())
fab = mat_fabric()
btn = bpy.data.materials.new("button"); btn.use_nodes = True
bb = btn.node_tree.nodes["Principled BSDF"]; bb.inputs["Base Color"].default_value = (0.85, 0.82, 0.74, 1); bb.inputs["Roughness"].default_value = 0.3
for o in garments:
    o.data.materials.clear(); o.data.materials.append(btn if o.name.startswith("button_") else fab)
    if o.name.startswith("button_"):
        continue
    sol = o.modifiers.new("thick", "SOLIDIFY"); sol.thickness = (0.45 if o.name in ("collar", "placket", "yoke") or o.name.startswith(("pleat_", "facing_")) else 0.25) * CM; sol.offset = 0.0
    o.modifiers.new("sub", "SUBSURF").levels = 1
    for p in o.data.polygons:
        p.use_smooth = True
for p in body.data.polygons:
    p.use_smooth = True

# lights: key, fill, rim, grey world
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.56, 0.58, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6


def sun(name, dirv, energy):
    l = bpy.data.lights.new(name, "SUN"); l.energy = energy; l.angle = math.radians(8)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o)
    o.rotation_euler = Vector(dirv).to_track_quat("-Z", "Y").to_euler()


sun("key", -(FWD * 0.8 + LEFT * 0.5 + np.array([0, 0, 0.9])), 3.5)
sun("fill", -(FWD * 0.6 - LEFT * 0.8 + np.array([0, 0, 0.2])), 1.0)
sun("rim", -(-FWD * 0.9 + np.array([0, 0, 0.5])), 1.5)

try:
    sc.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError:
    sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x = int(a.res * 0.75); sc.render.resolution_y = a.res
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"

cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"; cam_d.ortho_scale = H * 1.08
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
views = {"front": FWD, "side": LEFT, "back": -FWD, "threequarter": (FWD + LEFT) / np.linalg.norm(FWD + LEFT)}
paths = []
for name, d in [(k, v) for k, v in views.items() if k in a.views.split(",")]:
    pos = ctr + d * H * 3
    cam.location = Vector(pos)
    cam.rotation_euler = Vector(-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(a.out, f"preview_{name}{a.tag}.png")
    bpy.ops.render.render(write_still=True)
    paths.append(sc.render.filepath)
print("[render] done", paths, flush=True)
