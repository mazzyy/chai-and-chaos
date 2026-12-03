"""Blender bridge for the hero face fit.

dump:  blender -b -P blender_fbx_io.py -- dump  <in.fbx> <out.npz>
       Writes world-space vertex positions (rest pose) and triangles of the biggest mesh.
write: blender -b -P blender_fbx_io.py -- write <in.fbx> <verts.npy> <out.fbx>
       Loads the same FBX, replaces vertex positions (same order, same world frame),
       drops the armature and exports the mesh alone as a static-mesh FBX (UVs kept).
Import and export use the same axis settings, so a round trip lands back in Unreal's frame.
"""
import sys
import bpy
import numpy as np
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
mode, src = argv[0], argv[1]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src, automatic_bone_orientation=False, ignore_leaf_bones=False)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
mesh = max(meshes, key=lambda o: len(o.data.vertices))
# rest pose: disable armature deformation
for m in mesh.modifiers:
    if m.type == "ARMATURE":
        m.show_viewport = False
mw = mesh.matrix_world.copy()
n = len(mesh.data.vertices)

if mode == "dump":
    co = np.empty(n * 3, dtype=np.float64)
    mesh.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    M = np.array(mw)
    world = co @ M[:3, :3].T + M[:3, 3]
    mesh.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in mesh.data.loop_triangles], dtype=np.int32)
    np.savez(argv[2], verts=world, tris=tris, matrix_world=M, name=mesh.name)
    print(f"[fbx_io] dumped {mesh.name}: {n} verts, {len(tris)} tris, {len(meshes)} meshes in file")

elif mode == "write":
    world = np.load(argv[2])
    assert world.shape == (n, 3), (world.shape, n)
    M = np.array(mw)
    Minv = np.linalg.inv(M)
    local = world @ Minv[:3, :3].T + Minv[:3, 3]
    mesh.data.vertices.foreach_set("co", local.astype(np.float32).ravel())
    mesh.data.update()
    for m in list(mesh.modifiers):
        mesh.modifiers.remove(m)
    # unparent but keep the world transform, then delete everything else
    mesh.parent = None
    mesh.matrix_world = mw
    for o in list(bpy.context.scene.objects):
        if o != mesh:
            bpy.data.objects.remove(o, do_unlink=True)
    mesh.vertex_groups.clear()
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.export_scene.fbx(filepath=argv[3], use_selection=True, object_types={"MESH"},
                             add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE")
    print(f"[fbx_io] wrote {argv[3]} ({n} verts)")
