"""Blender preview of a hero street: blender -b -P preview.py -- <build dir> <out prefix> [shot...]"""
import bpy, sys, json, math, glob, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; D, out = a[0], a[1]
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "staging", "hero", "tex")
SIG = os.path.join(T, "..", "..", "..", "game", "textures", "signs.jpg")
bpy.ops.wm.read_factory_settings(use_empty=True)
for f in sorted(glob.glob(D + "/*.glb")): bpy.ops.import_scene.gltf(filepath=f)
TILE = dict(plaster=4, plasterold=4, stone=3, concrete=4, metal=1.5, shutter=2.2, wood=1.2, fabric=1.5, slabs=3, road=8, goods=1, signs=1, kerb=2)
TEX = dict(kerb="plasterold")
def build(m):
    n = m.name.split(".")[0]; m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); t.links.new(b.outputs[0], o.inputs[0])
    vc = t.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Color"
    b.inputs["Roughness"].default_value = .85
    if n == "tubelight": b.inputs["Emission Color"].default_value = (.85, .95, 1, 1); b.inputs["Emission Strength"].default_value = 14; return
    if n == "glass": b.inputs["Base Color"].default_value = (.02, .025, .03, 1); b.inputs["Roughness"].default_value = .12; return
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
    if n in ("signs", "goods"): t.links.new(c.outputs[0], b.inputs["Base Color"]); return
    mm, nn = tex("m.png"), tex("n.jpg"); sp = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(mm.outputs[0], sp.inputs[0])
    mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; t.links.new(sp.outputs[1], mu.inputs[0]); t.links.new(c.outputs[0], mu.inputs[6]); t.links.new(vc.outputs[0], mu.inputs[7])
    mu2 = t.nodes.new("ShaderNodeMix"); mu2.data_type = "RGBA"; mu2.blend_type = "MULTIPLY"; mu2.inputs[0].default_value = 1
    ma = t.nodes.new("ShaderNodeMapRange"); ma.inputs[3].default_value = .42; t.links.new(vc.outputs[1], ma.inputs[0]); t.links.new(mu.outputs[2], mu2.inputs[6]); t.links.new(ma.outputs[0], mu2.inputs[7])
    t.links.new(mu2.outputs[2], b.inputs["Base Color"]); t.links.new(sp.outputs[0], b.inputs["Roughness"])
    nm = t.nodes.new("ShaderNodeNormalMap"); nm.inputs[0].default_value = .8; t.links.new(nn.outputs[0], nm.inputs[1]); t.links.new(nm.outputs[0], b.inputs["Normal"])
for m in bpy.data.materials: build(m)
L = json.load(open(D + "/layout.json")); O = L["origin"]; line = [(x - O[0], -(y - O[1])) for x, y in L["line"]]   # blender x=east y=north
s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = 40; s.cycles.use_denoising = True; s.render.resolution_x, s.render.resolution_y = 1280, 720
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
for k in (a[2:] or SH):
    d, off, h, ahead, tof, th, lens = SH[k]; p, t = at(d); r = Vector((t.y, -t.x)); p2, t2 = at(d + ahead); r2 = Vector((t2.y, -t2.x))
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(c); s.camera = c; c.data.lens = lens; c.data.clip_end = 1500
    c.location = Vector((*(p + r * off), h)); tgt = Vector((*(p2 + r2 * tof), th)); c.rotation_euler = (tgt - c.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = f"{out}_{k}.jpg"; s.render.image_settings.file_format = "JPEG"; bpy.ops.render.render(write_still=True)
