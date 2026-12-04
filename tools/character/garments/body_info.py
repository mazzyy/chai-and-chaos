"""Inspect the exported MetaHuman body FBX in Blender: frame, scale, bones, landmarks.

blender -b -P body_info.py -- <body.fbx> <out.json>
"""
import sys, json
import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src, automatic_bone_orientation=False, ignore_leaf_bones=False)
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
body = max(meshes, key=lambda o: len(o.data.vertices))
dg = bpy.context.evaluated_depsgraph_get()
ev = body.evaluated_get(dg)
me = ev.to_mesh()
V = np.array([body.matrix_world @ v.co for v in me.vertices])
bones = {b.name: [list(arm.matrix_world @ b.head_local), list(arm.matrix_world @ b.tail_local)] for b in arm.data.bones}
info = {
    "objects": [(o.name, o.type, list(o.scale), o.parent.name if o.parent else None) for o in bpy.context.scene.objects],
    "body": body.name, "n_verts": len(V), "bbox_min": V.min(0).tolist(), "bbox_max": V.max(0).tolist(),
    "vgroups": len(body.vertex_groups), "uv_layers": [u.name for u in body.data.uv_layers],
    "materials": [m.name for m in body.data.materials if m],
    "n_bones": len(bones),
    "key_bones": {k: bones[k] for k in bones if k in (
        "root", "pelvis", "spine_01", "spine_03", "spine_05", "neck_01", "head", "clavicle_l", "upperarm_l",
        "lowerarm_l", "hand_l", "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "upperarm_r", "hand_r")},
}
json.dump(info, open(out, "w"), indent=1)
print(json.dumps({k: info[k] for k in ("objects", "body", "n_verts", "bbox_min", "bbox_max", "n_bones")}, indent=1))
