"""Blender render of forest assets / a forest patch with the scanned textures (alpha leaves, dusty tint).
blender -b -P tools/city/forest_render.py -- <layout.json> <out prefix>
layout.json: {"ground": [half, r, g, b], "glbs": [glb paths to import as-is], "instances": [{"glb", "e", "s", "y", "yaw", "scale"}],
              "cams": [{"name", "pos": [e, s, h], "target": [e, s, h], "lens"}], "origin": [e, s]}   (world metres east, south)"""
import bpy, sys, json, math, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
L = json.load(open(a[0])); out = a[1]
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MATS = json.load(open(os.path.join(ROOT, "build/city/forest/materials.json")))
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = int(os.environ.get("JR_SAMPLES", 48)); s.cycles.use_denoising = True
s.render.resolution_x, s.render.resolution_y = 1280, 720
s.render.use_simplify = True; s.cycles.texture_limit_render = os.environ.get("JR_TEXLIMIT", "1024")
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = True
    s.cycles.device = "GPU"
except Exception as e: print(e)
w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.80, .82, .84, 1); bg.inputs[1].default_value = .85
bpy.ops.object.light_add(type="SUN"); q = bpy.context.object; q.data.energy = 3.6; q.data.color = (1, .92, .8); q.data.angle = .03; q.rotation_euler = (math.radians(48), 0, math.radians(60))
s.view_settings.view_transform = "AgX"; s.view_settings.exposure = -.15
IMG = {}
def img(p, non=False):
    if not p: return None
    k = (p, non)
    if k not in IMG:
        IMG[k] = bpy.data.images.load(os.path.join(ROOT, p), check_existing=True)
        if non: IMG[k].colorspace_settings.name = "Non-Color"
    return IMG[k]
def build(m, spec):
    m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); t.links.new(b.outputs[0], o.inputs[0])
    def tex(p, non=False):
        im = img(p, non)
        if im is None: return None
        n = t.nodes.new("ShaderNodeTexImage"); n.image = im; return n
    c = tex(spec["diff"])
    if c:
        mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
        t.links.new(c.outputs[0], mu.inputs[6]); mu.inputs[7].default_value = (*spec["tint"], 1); t.links.new(mu.outputs[2], b.inputs["Base Color"])
    arm = tex(spec["arm"], True)
    if arm:
        sp = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(arm.outputs[0], sp.inputs[0]); t.links.new(sp.outputs[1], b.inputs["Roughness"])
    nm_ = tex(spec["nor"], True)
    if nm_ and not spec.get("alpha"):
        nm = t.nodes.new("ShaderNodeNormalMap"); t.links.new(nm_.outputs[0], nm.inputs[1]); t.links.new(nm.outputs[0], b.inputs["Normal"])
    al = tex(spec.get("alpha"), True)
    if al:
        t.links.new(al.outputs[0], b.inputs["Alpha"])
        b.inputs["Subsurface Weight"].default_value = .0
        try: b.inputs["Transmission Weight"].default_value = .0
        except Exception: pass
        try: m.surface_render_method = "DITHERED"
        except Exception: pass
for p in L.get("glbs", []):
    bpy.ops.import_scene.gltf(filepath=p)
O = L.get("origin", [0, 0])
col, inst = {}, L.get("instances", [])
for it in inst:
    g = it["glb"]
    if g not in col:
        c = bpy.data.collections.new(os.path.basename(g)); before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=g)
        for ob in set(bpy.data.objects) - before:
            for c_ in list(ob.users_collection): c_.objects.unlink(ob)
            c.objects.link(ob)
        col[g] = c
    e = bpy.data.objects.new("i", None); e.instance_type = "COLLECTION"; e.instance_collection = col[g]; s.collection.objects.link(e)
    e.location = (it["e"] - O[0], -(it["s"] - O[1]), it.get("y", 0)); e.rotation_euler = (0, 0, math.radians(it.get("yaw", 0))); e.scale = (it.get("scale", 1),) * 3
def ground_mat(m, textured):
    m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); t.links.new(b.outputs[0], o.inputs[0]); b.inputs["Roughness"].default_value = .95
    vc = t.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Color"
    if textured:
        tx = t.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(ROOT, "assets/staging/hero/tex/dust_c.jpg"), check_existing=True)
        uv = t.nodes.new("ShaderNodeUVMap"); mp = t.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.25, .25, .25)
        t.links.new(uv.outputs[0], mp.inputs[0]); t.links.new(mp.outputs[0], tx.inputs[0])
        mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
        t.links.new(tx.outputs[0], mu.inputs[6]); t.links.new(vc.outputs[0], mu.inputs[7]); t.links.new(mu.outputs[2], b.inputs["Base Color"])
    else:
        t.links.new(vc.outputs[0], b.inputs["Base Color"])
for m in bpy.data.materials:
    n = m.name.split(".")[0]
    if n in MATS: build(m, MATS[n])
    elif n in ("dust", "dirt"): ground_mat(m, n == "dust")
if L.get("ground"):
    h, r, g_, b_ = L["ground"]
    bpy.ops.mesh.primitive_plane_add(size=2 * h, location=(0, 0, -.01)); gp = bpy.context.object
    gm = bpy.data.materials.new("ground"); gm.use_nodes = True; nt = gm.node_tree; bs = nt.nodes["Principled BSDF"]; bs.inputs["Roughness"].default_value = .95
    gt = os.path.join(ROOT, "assets/staging/hero/tex/dust_c.jpg")
    if os.path.exists(gt):
        tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(gt); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (h / 2, h / 2, 1)
        tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["UV"], mp.inputs[0]); nt.links.new(mp.outputs[0], tx.inputs[0])
        mu = nt.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
        nt.links.new(tx.outputs[0], mu.inputs[6]); mu.inputs[7].default_value = (r, g_, b_, 1); nt.links.new(mu.outputs[2], bs.inputs["Base Color"])
    else:
        bs.inputs["Base Color"].default_value = (r, g_, b_, 1)
    gp.data.materials.append(gm)
P_ = lambda q: Vector((q[0] - O[0], -(q[1] - O[1]), q[2]))
for cm in L["cams"]:
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(c); s.camera = c; c.data.lens = cm.get("lens", 30); c.data.clip_end = 3000
    c.location = P_(cm["pos"]); c.rotation_euler = (P_(cm["target"]) - c.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = f"{out}_{cm['name']}.jpg"; s.render.image_settings.file_format = "JPEG"; bpy.ops.render.render(write_still=True)
print("forest render done", len(inst), "instances")
