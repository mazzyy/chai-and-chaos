"""Blender preview of a hero street: blender -b -P preview.py -- <build dir> <out prefix> [shot...]"""
import bpy, sys, json, math, glob, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; D, out = a[0], a[1]
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "staging", "hero", "tex")
SIG = os.path.join(T, "..", "..", "..", "game", "textures", "signs.jpg")
bpy.ops.wm.read_factory_settings(use_empty=True)
for f in sorted(glob.glob(D + "/*.glb")): bpy.ops.import_scene.gltf(filepath=f)
TILE = dict(plaster=4, plasterold=4, stone=3, concrete=4, metal=1.5, shutter=2.2, wood=1.2, fabric=1.5, slabs=3, road=8, goods=1, signs=1, kerb=2, paint=2.5, dust=4, roof=8, cwhite=4, cwhite2=4, cgrey=3, ccream=3.3, cslab=2.4, cwood=1.6, cjaali=1.2, verge=3, cmarble=2.4, poster=1, led=1, htile=2, hbrick=1.6, hstack=1.2, hfloor=1.2)
TEX = dict(kerb="plasterold", led="poster3", poster="poster3")
def build(m):
    n = m.name.split(".")[0]; m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); t.links.new(b.outputs[0], o.inputs[0])
    vc = t.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Color"
    b.inputs["Roughness"].default_value = .85
    if n == "tubelight": b.inputs["Emission Color"].default_value = (.85, .95, 1, 1); b.inputs["Emission Strength"].default_value = 14; return
    if n in ("glow",): b.inputs["Emission Color"].default_value = (1, .92, .8, 1); b.inputs["Emission Strength"].default_value = 3; t.links.new(vc.outputs[0], b.inputs["Base Color"]); return
    if n in ("frond", "bark"): b.inputs["Base Color"].default_value = (.10, .17, .05, 1) if n == "frond" else (.22, .17, .12, 1); b.inputs["Roughness"].default_value = .8; return
    if n in ("foliage", "petal", "decal", "conoc", "bougain"):
        x = t.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(os.path.join(T, {"decal": "decals.png", "conoc": "conoc.png", "bougain": "bougain.png"}.get(n, "leaf.png")), check_existing=True)
        if n in ("conoc", "bougain"): mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; t.links.new(x.outputs[0], mu.inputs[6]); t.links.new(vc.outputs[0], mu.inputs[7]); t.links.new(mu.outputs[2], b.inputs["Base Color"])
        elif n == "foliage": mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = .6; t.links.new(x.outputs[0], mu.inputs[6]); t.links.new(vc.outputs[0], mu.inputs[7]); t.links.new(mu.outputs[2], b.inputs["Base Color"])
        elif n == "petal": bw = t.nodes.new("ShaderNodeRGBToBW"); t.links.new(x.outputs[0], bw.inputs[0]); mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; t.links.new(vc.outputs[0], mu.inputs[6]); t.links.new(bw.outputs[0], mu.inputs[7]); mm = t.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = 2.2; t.links.new(mu.outputs[2], b.inputs["Base Color"])
        else: t.links.new(x.outputs[0], b.inputs["Base Color"])
        t.links.new(x.outputs[1], b.inputs["Alpha"]); return
    if n == "solar": t.links.new(vc.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .15; return
    if n == "glass":
        g_ = t.nodes.new("ShaderNodeMix"); g_.data_type = "RGBA"; g_.blend_type = "MULTIPLY"; g_.inputs[0].default_value = 1; t.links.new(vc.outputs[0], g_.inputs[6]); g_.inputs[7].default_value = (.32, .38, .42, 1)
        g_.inputs[7].default_value = (.75, .85, .9, 1); t.links.new(g_.outputs[2], b.inputs["Base Color"]); b.inputs["Transmission Weight"].default_value = .85; b.inputs["Roughness"].default_value = .03; b.inputs["IOR"].default_value = 1.45; return
    if n not in TILE: t.links.new(vc.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .4 if n in ("plastic", "ceramic") else .7; return
    uv = t.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; mp = t.nodes.new("ShaderNodeMapping"); s = 1 / TILE[n]; mp.inputs["Scale"].default_value = (s, s, s)
    t.links.new(uv.outputs[0], mp.inputs[0])
    def tex(sfx, non=True):
        p = SIG if n == "signs" else f"{T}/{TEX.get(n, n)}_{sfx}"
        if not os.path.exists(p): return None
        x = t.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(p, check_existing=True)
        if non: x.image.colorspace_settings.name = "Non-Color"
        t.links.new(mp.outputs[0], x.inputs[0]); return x
    c = tex("c.jpg", False)
    if n in ("signs", "goods", "poster", "led"):
        t.links.new(c.outputs[0], b.inputs["Base Color"])
        if n == "led": t.links.new(c.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 2.5
        return
    mm, nn = tex("m.png"), tex("n.jpg"); sp = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(mm.outputs[0], sp.inputs[0])
    mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; t.links.new(sp.outputs[1], mu.inputs[0]); t.links.new(c.outputs[0], mu.inputs[6]); t.links.new(vc.outputs[0], mu.inputs[7])
    mu2 = t.nodes.new("ShaderNodeMix"); mu2.data_type = "RGBA"; mu2.blend_type = "MULTIPLY"; mu2.inputs[0].default_value = 1
    ma = t.nodes.new("ShaderNodeMapRange"); ma.inputs[3].default_value = .42; t.links.new(vc.outputs[1], ma.inputs[0]); t.links.new(mu.outputs[2], mu2.inputs[6]); t.links.new(ma.outputs[0], mu2.inputs[7])
    t.links.new(mu2.outputs[2], b.inputs["Base Color"]); t.links.new(sp.outputs[0], b.inputs["Roughness"])
    nm = t.nodes.new("ShaderNodeNormalMap"); nm.inputs[0].default_value = .8; t.links.new(nn.outputs[0], nm.inputs[1]); t.links.new(nm.outputs[0], b.inputs["Normal"])
for m in bpy.data.materials: build(m)
L = json.load(open(D + "/layout.json")); O = L["origin"]; line = [(x - O[0], -(y - O[1])) for x, y in L["line"]]   # blender x=east y=north
for tw in L.get("preview_towers", []):                       # landmark towers in view (not part of the street's meshes)
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=tw["glb"])
    for ob in set(bpy.data.objects) - before:
        if ob.parent is None: ob.location = (tw["e"] - O[0], -(tw["s"] - O[1]), 0); ob.rotation_euler = (0, 0, -math.radians(tw["yaw"]))
if L.get("preview_ground"):                                   # flat ground under everything (gaps between map chunks)
    bpy.ops.mesh.primitive_plane_add(size=6000, location=(0, 0, -.06)); gp = bpy.context.object
    gm = bpy.data.materials.new("ground"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.32, .29, .24, 1); gp.data.materials.append(gm)
s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = 40; s.cycles.use_denoising = True; s.render.resolution_x, s.render.resolution_y = 1280, 720
if os.environ.get("JR_TEXLIMIT"):                             # opt-in: cap texture size in the render (memory on the 16 GB Mac)
    s.render.use_simplify = True; s.cycles.texture_limit_render = os.environ["JR_TEXLIMIT"]
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = True
    s.cycles.device = "GPU"
except Exception as e: print(e)
w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.78, .84, .92, 1); bg.inputs[1].default_value = .75
bpy.ops.object.light_add(type="SUN"); q = bpy.context.object; q.data.energy = 3.4; q.data.color = (1, .91, .78); q.data.angle = .02; q.rotation_euler = (math.radians(52), 0, math.radians(70))
s.view_settings.view_transform = "AgX"; s.view_settings.exposure = -.1
def at(d):
    acc = 0
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        l = math.hypot(x1 - x0, y1 - y0)
        if acc + l >= d: t = (d - acc) / l; return Vector((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)), Vector(((x1 - x0) / l, (y1 - y0) / l))
        acc += l
    return Vector(line[-1]), Vector((0, -1))
SH = {"street": (30, 1.5, 1.75, 30, 0, 4.2, 24), "street2": (150, -2.5, 1.75, 30, 0, 4.5, 24), "front": (95, 5.2, 2.2, 8, -9, 6.5, 20), "shops": (60, -2.2, 1.7, 5, 7.5, 2.4, 28), "walk": (190, 6.4, 1.75, 16, 5.6, 2.6, 24), "top": (120, -28, 42, 40, 10, 2, 24)}
inst = {}
for it in L.get("instances", []):                           # instanced models (trees, props): one copy in memory, many placements
    if it["glb"] not in inst:
        col = bpy.data.collections.new(os.path.basename(it["glb"])); before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=it["glb"])
        for ob in set(bpy.data.objects) - before:
            for c_ in list(ob.users_collection): c_.objects.unlink(ob)
            col.objects.link(ob)
        inst[it["glb"]] = col
    e = bpy.data.objects.new("i", None); e.instance_type = "COLLECTION"; e.instance_collection = inst[it["glb"]]; s.collection.objects.link(e)
    e.location = (it["e"] - O[0], -(it["s"] - O[1]), it.get("y", 0)); e.rotation_euler = (0, 0, math.radians(it.get("yaw", 0))); e.scale = (it.get("scale", 1),) * 3
for m_ in bpy.data.materials:                                 # palms / trees brought in as instances: give them their colours too
    if m_.name.split(".")[0] in ("frond", "bark"): build(m_)
print("instances", len(L.get("instances", [])), "of", len(inst), "models")
SH.update({k: tuple(v) for k, v in L.get("shots", {}).items()})
for cm in L.get("cams", []):                                  # fixed cameras (world metres: east, south, height)
    if a[2:] and cm["name"] not in a[2:]: continue
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(c); s.camera = c; c.data.lens = cm.get("lens", 24); c.data.clip_end = 2000
    P_ = lambda q: Vector((q[0] - O[0], -(q[1] - O[1]), q[2]))
    c.location = P_(cm["pos"]); c.rotation_euler = (P_(cm["target"]) - c.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = f"{out}_{cm['name']}.jpg"; s.render.image_settings.file_format = "JPEG"; bpy.ops.render.render(write_still=True)
for k in [k for k in (a[2:] or (list(L.get("shots") or SH) if not L.get("cams") else [])) if k in SH]:
    d, off, h, ahead, tof, th, lens = SH[k]; p, t = at(d); r = Vector((t.y, -t.x)); p2, t2 = at(d + ahead); r2 = Vector((t2.y, -t2.x))
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(c); s.camera = c; c.data.lens = lens; c.data.clip_end = 1500
    c.location = Vector((*(p + r * off), h)); tgt = Vector((*(p2 + r2 * tof), th)); c.rotation_euler = (tgt - c.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = f"{out}_{k}.jpg"; s.render.image_settings.file_format = "JPEG"; bpy.ops.render.render(write_still=True)
