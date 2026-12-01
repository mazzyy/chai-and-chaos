"""Combine the Mazar-e-Quaid: the user's grand marble terrace (platform GLB, image 35) with the marble
mausoleum centred on top (image 36 placement). Scales both to a real-world size, seats the mausoleum on
the terrace, re-centres the whole thing with its base at z=0, joins and exports one GLB + a preview."""
import bpy, sys, mathutils
a = sys.argv[sys.argv.index("--") + 1:]
plat_glb, maus_glb, out = a[0], a[1], a[2]
MAUS_BASE_W = float(a[3]) if len(a) > 3 else 30.0   # mausoleum base width in metres
RATIO = float(a[4]) if len(a) > 4 else 0.42         # mausoleum base width / terrace width

bpy.ops.wm.read_factory_settings(use_empty=True)

def import_join(glb, name):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in bpy.context.scene.objects if o not in before and o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in new: o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob

def bounds(o):
    mn = mathutils.Vector((1e9,) * 3); mx = -mn
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        mn = mathutils.Vector(map(min, mn, w)); mx = mathutils.Vector(map(max, mx, w))
    return mn, mx

def apply(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)

plat = import_join(plat_glb, "platform")
maus = import_join(maus_glb, "mausoleum")

# 1) scale terrace so its width = MAUS_BASE_W / RATIO
pmn, pmx = bounds(plat); pw = max((pmx - pmn).x, (pmx - pmn).y)
plat_target = MAUS_BASE_W / RATIO
plat.scale = (plat_target / pw,) * 3; apply(plat)
pmn, pmx = bounds(plat); pctr = (pmn + pmx) / 2; ptop = pmx.z

# 2) scale mausoleum so its base width = MAUS_BASE_W
mmn, mmx = bounds(maus); mw = max((mmx - mmn).x, (mmx - mmn).y)
maus.scale = (MAUS_BASE_W / mw,) * 3; apply(maus)
mmn, mmx = bounds(maus)

# 3) seat the mausoleum centred on the terrace, base resting on the terrace top
mctr = (mmn + mmx) / 2
# The platform's bounding-box top is its flower urns, NOT the deck: seating on that left the tomb ~4 m in the air.
# Ray-cast the deck under the footprint and sink the plinth slightly below the lowest sample.
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromObject(plat, bpy.context.evaluated_depsgraph_get())
hw = MAUS_BASE_W / 2
hits = []
for i in range(-6, 7):
    for j in range(-6, 7):
        h = bvh.ray_cast(mathutils.Vector((pctr.x + i / 6 * hw, pctr.y + j / 6 * hw, pmx.z + 5)), mathutils.Vector((0, 0, -1)))
        if h[0] is not None: hits.append(h[0].z)
hits.sort()
deck = hits[len(hits) // 2]
low = hits[int(len(hits) * 0.03)]
print(f"MAZAR-DECK samples={len(hits)}/169 min={hits[0]:.2f} p3={low:.2f} median={deck:.2f} max={hits[-1]:.2f} bbox_top={ptop:.2f}")
seat = min(deck, low) - 0.15
maus.location = (pctr.x - mctr.x, pctr.y - mctr.y, seat - mmn.z)
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

# 4) re-centre whole assembly: base at z=0, centred on origin in x/y
amn = mathutils.Vector((1e9,) * 3); amx = -amn
for o in (plat, maus):
    mn, mx = bounds(o); amn = mathutils.Vector(map(min, amn, mn)); amx = mathutils.Vector(map(max, amx, mx))
actr = (amn + amx) / 2
for o in (plat, maus):
    o.location = (o.location.x - actr.x, o.location.y - actr.y, o.location.z - amn.z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

# 5) join + export
bpy.ops.object.select_all(action='DESELECT')
for o in (plat, maus): o.select_set(True)
bpy.context.view_layer.objects.active = plat
bpy.ops.object.join(); comb = bpy.context.view_layer.objects.active

# force JPEG textures: the platform GLB shipped WEBP (EXT_texture_webp), which Unreal's glTF importer rejects.
# (No brightening here any more: the mausoleum already carries its baked marble-tile + maroon atlas, and
# screen-blending it toward white would wash the tiles out.)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_image_format='JPEG')
mn, mx = bounds(comb); sz = mx - mn
print(f"MAZAR-FULL OK  terrace_w={plat_target:.1f}m  maus_base={MAUS_BASE_W:.1f}m  total={sz.x:.1f}x{sz.y:.1f}x{sz.z:.1f}m")

# preview (3/4 from above, like the reference)
sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x = 720; sc.render.resolution_y = 480
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[1].default_value = 1.3
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy = 3.2; bpy.context.object.rotation_euler = (0.9, 0.15, 0.6)
ctr = (mn + mx) / 2; R = max(sz)
cd = bpy.data.cameras.new("c"); cd.lens = 42
cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
dv = mathutils.Vector((0.75, -1.0, 0.55)).normalized(); cam.location = ctr + dv * R * 1.7
cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Z').to_euler()
sc.render.filepath = out.replace(".glb", "_prev.png"); bpy.ops.render.render(write_still=True)
