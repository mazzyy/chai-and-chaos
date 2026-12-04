"""Blender: read one character file (FBX or .blend) and report what it is made of, for the NPC pipeline.
  Blender -b -P tools/character/npc_inspect.py -- <file> <out.json>
Reports triangles, meshes, materials, textures found, the armature (bone count, names, skeleton family), height in
metres, rest pose (T or A by the arm angle) and any baked animations."""
import json
import math
import sys
from pathlib import Path
import bpy

args = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(args[0]), Path(args[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
if src.suffix.lower() == ".fbx":
    bpy.ops.import_scene.fbx(filepath=str(src), use_anim=True, automatic_bone_orientation=False)
elif src.suffix.lower() == ".blend":
    with bpy.data.libraries.load(str(src), link=False) as (src_data, dst):
        dst.objects = list(src_data.objects)
    for o in dst.objects:
        if o is not None:
            bpy.context.scene.collection.objects.link(o)
else:
    bpy.ops.import_scene.gltf(filepath=str(src))
dg = bpy.context.evaluated_depsgraph_get()
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
tris = 0
lo = [1e9] * 3
hi = [-1e9] * 3
for o in meshes:
    me = o.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    tris += len(me.loop_triangles)
    for v in me.vertices:
        w = o.matrix_world @ v.co
        for k in range(3):
            lo[k] = min(lo[k], w[k]); hi[k] = max(hi[k], w[k])
    o.evaluated_get(dg).to_mesh_clear()
mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
imgs = [i for i in bpy.data.images if i.source == "FILE"]
found = sum(1 for i in imgs if i.filepath and Path(bpy.path.abspath(i.filepath)).exists() or i.packed_file)


def family(names):
    s = set(names)
    if any(n.startswith("mixamorig") for n in s):
        return "mixamo"
    if any(n.startswith("CC_Base") for n in s):
        return "cc"
    if {"Hips", "Spine", "LeftUpLeg", "LeftArm"} <= s:
        return "mixamo-noprefix"
    if {"pelvis", "spine_01", "thigh_l"} <= s:
        return "ue"
    return "other"


arm_info = []
for a in arms:
    names = [b.name for b in a.data.bones]
    pose = "?"
    up = next((b for b in a.data.bones if b.name.split(":")[-1] in ("LeftArm", "CC_Base_L_Upperarm", "upperarm_l")), None)
    if up:
        d = (up.tail_local - up.head_local).normalized()
        ang = math.degrees(math.asin(max(-1, min(1, -d.z))))      # 0 = arms level (T pose), ~45 = A pose
        pose = f"{'T' if ang < 20 else 'A'} ({ang:.0f} deg below level)"
    arm_info.append(dict(name=a.name, bones=len(names), family=family([n.split(':')[-1] if n.startswith('mixamorig') else n for n in names] + names),
                         first=names[:12], scale=[round(x, 4) for x in a.scale], pose=pose))
acts = [dict(name=a.name, frames=[int(a.frame_range[0]), int(a.frame_range[1])]) for a in bpy.data.actions]
res = dict(file=str(src), tris=tris, meshes=len(meshes), materials=mats, textures=len(imgs), textures_found=found,
           height_m=round(hi[2] - lo[2], 3), width_m=round(hi[0] - lo[0], 3), armatures=arm_info, actions=acts[:6])
out.write_text(json.dumps(res, indent=1))
print("[npc-inspect]", json.dumps(dict(tris=tris, h=res["height_m"], arms=[(a["family"], a["bones"], a["pose"]) for a in arm_info], acts=len(acts))))
