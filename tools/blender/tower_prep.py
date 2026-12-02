"""Scale a user tower to real height, origin = ground centre, report the main tower's axis, export GLB + 4 straight-on templates for ChatGPT."""
import bpy, sys, math, os, json
from mathutils import Vector
src, name, height, sink, out, tdir = sys.argv[sys.argv.index("--") + 1:]; height, sink = float(height), float(sink)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
M = [o for o in bpy.data.objects if o.type == "MESH"]; bpy.ops.object.select_all(action="DESELECT")
for o in M: o.select_set(True)
bpy.context.view_layer.objects.active = M[0]
if len(M) > 1: bpy.ops.object.join()
o = bpy.context.view_layer.objects.active; bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
V = [v.co for v in o.data.vertices]; z0, z1 = min(v.z for v in V), max(v.z for v in V); hi = [v for v in V if z0 + .62 * (z1 - z0) < v.z < z0 + .85 * (z1 - z0)]
s = height / (z1 - z0); cx, cy = (min(v.x for v in V) + max(v.x for v in V)) / 2, (min(v.y for v in V) + max(v.y for v in V)) / 2
for v in o.data.vertices: v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - z0) * s - sink))
o.name = name; o.data.name = name
ax = [((min(v.x for v in hi) + max(v.x for v in hi)) / 2 - 0) , ((min(v.y for v in hi) + max(v.y for v in hi)) / 2)]
H = [v.co for v in o.data.vertices]; hi = [v for v in H if height * .62 < v.z < height * .85]; ax = [(min(v.x for v in hi) + max(v.x for v in hi)) / 2, (min(v.y for v in hi) + max(v.y for v in hi)) / 2]
size = [max(v[i] for v in H) - min(v[i] for v in H) for i in range(3)]
bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_image_quality=92)
for m in bpy.data.materials:                                         # flat colour for the templates (no lighting)
    t = m.node_tree; b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b and b.inputs["Base Color"].links:
        e = t.nodes.new("ShaderNodeEmission"); t.links.new(b.inputs["Base Color"].links[0].from_socket, e.inputs[0]); t.links.new(e.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"; sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = False; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
c = Vector((0, 0, size[2] / 2 - sink)); info = {}
for k, d, wd in (("front", Vector((0, -1, 0)), size[0]), ("right", Vector((1, 0, 0)), size[1]), ("back", Vector((0, 1, 0)), size[0]), ("left", Vector((-1, 0, 0)), size[1])):
    land = wd > size[2]; rx, ry = (1536, 1024) if land else (1024, 1536); sc.render.resolution_x, sc.render.resolution_y = rx, ry
    scale = max(wd * 1.03 / min(1, rx / max(rx, ry)), size[2] * 1.03 / min(1, ry / max(rx, ry)))
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = scale; cam.data.clip_end = 5000
    cam.location = c + d * 1500; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler(); sc.render.filepath = f"{tdir}/{name}_{k}.png"; bpy.ops.render.render(write_still=True); info[k] = dict(scale=scale, res=[rx, ry], centre=list(c))
print("PREP", json.dumps(dict(name=name, size=[round(x, 1) for x in size], axis=[round(x, 1) for x in ax], views=info)))
