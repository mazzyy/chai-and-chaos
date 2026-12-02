import bpy, sys, math, os
from mathutils import Vector
src, out = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
M = [o for o in bpy.data.objects if o.type == "MESH"]; P = [o.matrix_world @ Vector(c) for o in M for c in o.bound_box]
mn = Vector([min(p[i] for p in P) for i in range(3)]); mx = Vector([max(p[i] for p in P) for i in range(3)]); sz = mx - mn; c = (mn + mx) / 2
print("TOWER", os.path.basename(src), "size", [round(x, 3) for x in sz], "tris", sum(len(p.vertices) - 2 for o in M for p in o.data.polygons), "mats", [m.name for m in bpy.data.materials], "imgs", [(i.name, tuple(i.size)) for i in bpy.data.images if i.size[0]], "uv", [len(o.data.uv_layers) for o in M])
s = bpy.context.scene; s.render.engine = "BLENDER_EEVEE"; s.render.resolution_x = s.render.resolution_y = 700; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[1].default_value = 1.0; w.node_tree.nodes["Background"].inputs[0].default_value = (.8, .85, .9, 1)
bpy.ops.object.light_add(type="SUN"); bpy.context.object.data.energy = 2.2; bpy.context.object.rotation_euler = (.8, .1, .5)
for n, d in (("a", Vector((.75, -1, .35))), ("b", Vector((-.75, 1, .35))), ("f", Vector((0, -1, 0))), ("r", Vector((1, 0, 0)))):
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; d.normalize()
    if n in "fr": cam.data.type = "ORTHO"; cam.data.ortho_scale = max(sz) * 1.02
    else: cam.data.lens = 50
    cam.location = c + d * max(sz) * 2.1; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{out}_{n}.png"; bpy.ops.render.render(write_still=True)
