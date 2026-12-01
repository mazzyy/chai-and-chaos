"""Mazar-e-Quaid mausoleum (refs 37/38/39): square white-marble body with BATTERED walls (splayed out at
the base, ~80 deg not vertical), a small tiled/brick marble surface, FOUR tall sharp lancet gates with dark
maroon jaali interiors, raised corner piers, a drum with small arched windows, smooth dome.
Tile + maroon baked into one atlas for clean Unreal export."""
import bpy, bmesh, math, mathutils, sys
out = sys.argv[sys.argv.index("--") + 1:][0]
ATLAS = 4096   # crisper tiles on the big marble surfaces
BASE_W = 30.0; BASE_H = 20.0
BATTER_DEG = 7.0                                  # lean of the wall from vertical (subtle splay, like the real one)
F_TOP = (BASE_W / 2 - BASE_H * math.tan(math.radians(BATTER_DEG))) / (BASE_W / 2)   # top/bottom width ratio
bpy.ops.wm.read_factory_settings(use_empty=True)

def addbox(w, d, h, z, name, cx=0.0, cy=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, z + h / 2))
    o = bpy.context.active_object; o.name = name
    o.scale = (w, d, h); bpy.ops.object.transform_apply(scale=True)
    return o

def taper(o):
    """Splay the walls: scale x,y inward as z rises (battered wall). Local coords, origin at base centre."""
    for v in o.data.vertices:
        z = max(0.0, min(v.co.z, BASE_H)); f = 1.0 - (z / BASE_H) * (1.0 - F_TOP)
        v.co.x *= f; v.co.y *= f
    o.data.update()

base = addbox(BASE_W, BASE_W, BASE_H, 0.0, "base")

# ---- tall sharp pointed arch (proper construction: widest at the base, curving INWARD to the apex) ----
# Each arc is centred on the far side so it PASSES THROUGH its own springline corner and sweeps inward to a
# sharp apex -- no outward bulge, so the opening is a clean pointed arch with no marble "shoulders".
def pointed_profile(W, z0, spring, sharp=2.2):
    cx = sharp * W; R = cx + W                      # centre of the LEFT arc at (+cx, spring); passes (-W, spring)
    ay = math.sqrt(R * R - cx * cx)                 # apex height above the springline
    ang0 = math.pi; ang1 = math.atan2(ay, -cx); N = 18
    left = []
    for i in range(1, N + 1):
        t = i / N; ang = ang0 + t * (ang1 - ang0)
        left.append((cx + R * math.cos(ang), spring + R * math.sin(ang)))
    right = [(-x, z) for (x, z) in reversed(left[:-1])]
    return [(-W, z0), (-W, spring)] + left + right + [(W, spring), (W, z0)]

def lancet_profile():
    return pointed_profile(W=3.2, z0=1.0, spring=6.0, sharp=2.2)
PROF = lancet_profile()
# three small sub-arches along the bottom of each gate (the real gate has them inside the jaali)
SUBPROF = pointed_profile(W=0.72, z0=0.0, spring=1.1, sharp=2.0)

def arch_cutter(rot_deg):
    yface = BASE_W / 2 - 1.3   # shallower recess: the gate reads as a flush opening, not a deep framed niche
    bm = bmesh.new()
    vs = [bm.verts.new((x, yface, z)) for (x, z) in PROF]
    bm.faces.new(vs); bm.normal_update()
    me = bpy.data.meshes.new("arch"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("arch", me); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 6.0, 0)})
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.rotation_euler = (0, 0, math.radians(rot_deg)); bpy.ops.object.transform_apply(rotation=True)
    return o

for rot in (0, 90, 180, 270):
    cut = arch_cutter(rot)
    m = base.modifiers.new("b", 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; m.object = cut
    bpy.context.view_layer.objects.active = base; bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cut, do_unlink=True)

# maroon jaali panels filling each opening + three small dark sub-arches at the bottom
maroon_parts = []; dark_parts = []
def panel(prof, xscale, y, rot, xoff=0.0, name="p"):
    bm = bmesh.new()
    vs = [bm.verts.new((x * xscale + xoff, y, z)) for (x, z) in prof]
    bm.faces.new(vs); bm.normal_update()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (0, 0, math.radians(rot)); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.transform_apply(rotation=True)
    return o
for rot in (0, 90, 180, 270):
    maroon_parts.append(panel(PROF, 0.96, BASE_W / 2 - 1.2, rot, name="jaali"))
    for xoff in (-1.55, 0.0, 1.55):     # 3 sub-arch doorways, slightly in front of the jaali
        dark_parts.append(panel(SUBPROF, 1.0, BASE_W / 2 - 1.1, rot, xoff=xoff, name="door"))

# apply the batter to the wall-plane pieces (base + maroon + doors) so they stay aligned
taper(base)
for o in maroon_parts + dark_parts: taper(o)
TOPW = BASE_W * F_TOP   # width of the battered top

# ---- plinth (wide base), cornice (matches battered top), corner piers ----
plinth = addbox(BASE_W + 3, BASE_W + 3, 2.0, -0.2, "plinth")
cornice = addbox(TOPW + 1.6, TOPW + 1.6, 1.3, BASE_H - 0.1, "cornice")
piers = []
pc = TOPW / 2 - 1.6
for sx in (-1, 1):
    for sy in (-1, 1):
        piers.append(addbox(4.4, 4.4, 3.4, BASE_H - 0.8, f"pier{sx}{sy}", cx=sx * pc, cy=sy * pc))

# ---- drum + grouped arched windows + dome-base ring + dome + finial ----
DRUM_R = 10.0; DRUM_Z = BASE_H + 0.3; DRUM_H = 6.0
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=DRUM_R, depth=DRUM_H, location=(0, 0, DRUM_Z + DRUM_H / 2))
drum = bpy.context.active_object; drum.name = "drum"

def small_arch_prof(W=0.78, z0=0.0, spring=1.5, Rr=2.6 * 0.78):
    ay = math.sqrt(Rr * Rr - W * W); ang0 = math.pi; ang1 = math.atan2(ay, -W); N = 10
    left = []
    for i in range(1, N + 1):
        t = i / N; ang = ang0 + t * (ang1 - ang0); left.append((W + Rr * math.cos(ang), spring + Rr * math.sin(ang)))
    right = [(-x, z) for (x, z) in reversed(left[:-1])]
    return [(-W, z0), (-W, spring)] + left + right + [(W, spring), (W, z0)]
WPROF = small_arch_prof()
drum_windows = []
wz = DRUM_Z + 1.3                       # window sill on the drum
for A in (0, 90, 180, 270):
    for off in (-1, 0, 1):              # three grouped arched windows per face
        ang = math.radians(A) + off * math.radians(13)
        bm = bmesh.new()
        vs = [bm.verts.new((x, DRUM_R + 0.06, z + wz)) for (x, z) in WPROF]
        bm.faces.new(vs); bm.normal_update()
        me = bpy.data.meshes.new("dw"); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("dw", me); bpy.context.scene.collection.objects.link(o)
        o.rotation_euler = (0, 0, ang - math.radians(90))
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(rotation=True)
        drum_windows.append(o)

RING_Z = DRUM_Z + DRUM_H
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=DRUM_R + 0.5, depth=0.9, location=(0, 0, RING_Z))
ring = bpy.context.active_object; ring.name = "ring"

DOME_R = 10.0   # same radius as the drum so the dome sits cleanly on top without hiding the windows
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=DOME_R, location=(0, 0, RING_Z + 0.4))
dome = bpy.context.active_object; dome.name = "dome"
bm = bmesh.new(); bm.from_mesh(dome.data)
for v in [v for v in bm.verts if v.co.z < 0.0]: bm.verts.remove(v)
bm.to_mesh(dome.data); bm.free()
dome.scale = (1, 1, 1.05); bpy.ops.object.select_all(action='DESELECT'); dome.select_set(True)
bpy.context.view_layer.objects.active = dome; bpy.ops.object.transform_apply(scale=True); bpy.ops.object.shade_smooth()
# no finial: the real dome has no spire (user, 2026-12-01)

# ---- marble: tile pattern baked onto the MARBLE PARTS ONLY (so maroon/dark can never bleed onto the dome) ----
marble = bpy.data.materials.new("marble"); marble.use_nodes = True
nt = marble.node_tree; nodes = nt.nodes
for n in list(nodes):
    if n.type != 'OUTPUT_MATERIAL': nodes.remove(n)
outn = nodes.get("Material Output") or nodes.new("ShaderNodeOutputMaterial")
emit = nodes.new("ShaderNodeEmission")
brick = nodes.new("ShaderNodeTexBrick")
brick.inputs['Color1'].default_value = (0.95, 0.95, 0.93, 1); brick.inputs['Color2'].default_value = (0.89, 0.89, 0.86, 1)
brick.inputs['Mortar'].default_value = (0.60, 0.60, 0.58, 1)
brick.inputs['Scale'].default_value = 3.0; brick.inputs['Mortar Size'].default_value = 0.018
brick.inputs['Brick Width'].default_value = 0.40; brick.inputs['Row Height'].default_value = 0.20
texco = nodes.new("ShaderNodeTexCoord")
brickmap = nodes.new("ShaderNodeMapping"); brickmap.inputs['Scale'].default_value = (22.0, 22.0, 22.0)
nt.links.new(texco.outputs['UV'], brickmap.inputs['Vector']); nt.links.new(brickmap.outputs['Vector'], brick.inputs['Vector'])
nt.links.new(brick.outputs['Color'], emit.inputs['Color']); nt.links.new(emit.outputs['Emission'], outn.inputs['Surface'])

white_parts = [base, plinth, cornice, drum, ring, dome] + piers
for o in white_parts:
    o.data.materials.clear(); o.data.materials.append(marble)
# join ONLY the marble parts, unwrap, bake the tiles to marble's own image (no maroon in this bake)
bpy.ops.object.select_all(action='DESELECT')
for o in white_parts: o.select_set(True)
bpy.context.view_layer.objects.active = base
bpy.ops.object.join(); marble_obj = bpy.context.view_layer.objects.active
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004); bpy.ops.object.mode_set(mode='OBJECT')
bimg = bpy.data.images.new("marble_tiles", ATLAS, ATLAS)
bt = marble.node_tree.nodes.new("ShaderNodeTexImage"); bt.image = bimg; marble.node_tree.nodes.active = bt
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 2; sc.cycles.use_denoising = False
try: sc.cycles.device = 'GPU'
except Exception: pass
bpy.ops.object.select_all(action='DESELECT'); marble_obj.select_set(True); bpy.context.view_layer.objects.active = marble_obj
bpy.ops.object.bake(type='EMIT')
mfin = bpy.data.materials.new("marble"); mfin.use_nodes = True
m2 = mfin.node_tree
for n in list(m2.nodes):
    if n.type != 'OUTPUT_MATERIAL': m2.nodes.remove(n)
mo2 = m2.nodes.get("Material Output") or m2.nodes.new("ShaderNodeOutputMaterial")
mb2 = m2.nodes.new("ShaderNodeBsdfPrincipled"); mb2.inputs['Roughness'].default_value = 0.32
mi2 = m2.nodes.new("ShaderNodeTexImage"); mi2.image = bimg
m2.links.new(mi2.outputs['Color'], mb2.inputs['Base Color']); m2.links.new(mb2.outputs['BSDF'], mo2.inputs['Surface'])
bimg.pack()
marble_obj.data.materials.clear(); marble_obj.data.materials.append(mfin)

# maroon (gates/windows) + dark (sub-arch doorways): SOLID materials, never baked -> no bleed anywhere
def pbr(name, col, r):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = r
    return m
maroon = pbr("maroon", (0.33, 0.07, 0.05), 0.5)
dark = pbr("dark", (0.03, 0.02, 0.02), 0.6)
for o in maroon_parts + drum_windows:
    o.data.materials.clear(); o.data.materials.append(maroon)
for o in dark_parts:
    o.data.materials.clear(); o.data.materials.append(dark)

bpy.ops.object.select_all(action='DESELECT')
allp = [marble_obj] + maroon_parts + drum_windows + dark_parts
for o in allp: o.select_set(True)
bpy.context.view_layer.objects.active = marble_obj
bpy.ops.object.join(); maus = bpy.context.view_layer.objects.active; maus.name = "mausoleum"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')

def bnds(o):
    mn = mathutils.Vector((1e9,) * 3); mx = -mn
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c); mn = mathutils.Vector(map(min, mn, w)); mx = mathutils.Vector(map(max, mx, w))
    return mn, mx
mn, mx = bnds(maus); sz = mx - mn; print(f"MAUS-PROC OK size={sz.x:.1f}x{sz.y:.1f}x{sz.z:.1f}m batter={BATTER_DEG}deg top/bot={F_TOP:.2f}")
sc.render.engine = 'BLENDER_EEVEE'
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[1].default_value = 1.4
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy = 3.0; bpy.context.object.rotation_euler = (0.95, 0.1, 0.5)
ctr = (mn + mx) / 2; R = max(sz)
for name, dv in (("3q", mathutils.Vector((0.6, -1.0, 0.33))), ("front", mathutils.Vector((0.03, -1.0, 0.1)))):
    cd = bpy.data.cameras.new("c"); cd.lens = 48; cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
    d = dv.normalized(); cam.location = ctr + d * R * 1.85
    cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Z').to_euler()
    sc.render.resolution_x = 620; sc.render.resolution_y = 650
    sc.render.filepath = out.replace(".glb", f"_{name}.png"); bpy.ops.render.render(write_still=True)
