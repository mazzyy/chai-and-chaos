"""Blender: give a skeleton-less character (the Tripo policeman) the Avaturn skeleton of an already prepared NPC:
scale that armature to the new body's height, centre it, bind with automatic weights, export FBX for npc_prep.py.
  Blender -b -P tools/character/npc_rig_from.py -- <mesh file> <donor prep .blend> <out.fbx>"""
import sys
import bpy
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(a[1], link=False) as (s, d):
    d.objects = list(s.objects)
arm = next(o for o in d.objects if o and o.type == "ARMATURE")
bpy.context.scene.collection.objects.link(arm)
bpy.ops.import_scene.fbx(filepath=a[0])
body = [o for o in bpy.context.scene.objects if o.type == "MESH"]
for o in body:
    o.parent = None
bpy.context.view_layer.objects.active = body[0]
for o in bpy.context.scene.objects:
    o.select_set(o in body)
if len(body) > 1:
    bpy.ops.object.join()
b = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
zs = [(b.matrix_world @ v.co) for v in b.data.vertices]
lo = min(v.z for v in zs); hi = max(v.z for v in zs); cx = sum(v.x for v in zs) / len(zs); cy = sum(v.y for v in zs) / len(zs)
head = max(bb.head_local.z for bb in arm.data.bones) + 0.12              # donor top of head (approx)
k = (hi - lo) / head
arm.scale = (k, k, k); arm.location = (cx, cy, lo)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
b.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
ok = sum(1 for v in b.data.vertices if v.groups)
print(f"[rig-from] scale {k:.3f}, {ok}/{len(b.data.vertices)} vertices weighted")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.export_scene.fbx(filepath=a[2], use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", path_mode="COPY", embed_textures=True)
