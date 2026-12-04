"""Blender preview of the forest valley from one or more cameras (valley-local metres).
blender -b -P tools/city/valley_render.py -- <out prefix> cam=x,z,h:tx,tz,th[:lens] [cam=...]
Loads terrain tiles near the cameras, water, the wooden kit and the plants of build/city/valley/plants.json near the
cameras (grass only close by), with the scanned / project textures. Saves nothing else."""
import bpy, sys, json, math, os
import numpy as np
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
out = a[0]
cams = []
for c in a[1:]:
    p = c.split("=", 1)[1].split(":")
    cams.append(dict(pos=[float(v) for v in p[0].split(",")], target=[float(v) for v in p[1].split(",")], lens=float(p[2]) if len(p) > 2 else 24))
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
V = os.path.join(ROOT, "build/city/valley")
M = json.load(open(os.path.join(V, "valley.json")))
MATS = {}
for f in ("build/city/forest/materials.json", "build/city/valley/materials.json"):
    MATS.update(json.load(open(os.path.join(ROOT, f))))
CX, CZ = M["centre"]
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = int(os.environ.get("JR_SAMPLES", 40)); s.cycles.use_denoising = True
s.render.resolution_x, s.render.resolution_y = 1280, 720
s.render.use_simplify = True; s.cycles.texture_limit_render = os.environ.get("JR_TEXLIMIT", "1024")
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = True
    s.cycles.device = "GPU"
except Exception as e: print(e)
w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; wt = w.node_tree
sky = wt.nodes.new("ShaderNodeTexSky")
try: sky.sky_type = "NISHITA"; sky.sun_elevation = math.radians(28); sky.sun_rotation = math.radians(200); sky.air_density = 1.4; sky.dust_density = 2.5
except Exception: pass
bgn = wt.nodes["Background"]; wt.links.new(sky.outputs[0], bgn.inputs[0]); bgn.inputs[1].default_value = .35
if os.environ.get("JR_HAZE", "1") == "1":                    # valley haze in a bounded box (a world volume blocks the sun)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 60)); hz = bpy.context.object; hz.scale = (2400, 2400, 160)
    hm = bpy.data.materials.new("haze"); hm.use_nodes = True; nt = hm.node_tree; nt.nodes.clear()
    vo = nt.nodes.new("ShaderNodeVolumeScatter"); vo.inputs["Density"].default_value = .00045; vo.inputs["Color"].default_value = (.82, .88, .95, 1)
    oo = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(vo.outputs[0], oo.inputs["Volume"]); hz.data.materials.append(hm)
bpy.ops.object.light_add(type="SUN"); q = bpy.context.object; q.data.energy = 3.8; q.data.color = (1, .94, .84); q.data.angle = .03
q.rotation_euler = (math.radians(62), 0, math.radians(200))
s.view_settings.view_transform = "AgX"; s.view_settings.exposure = -.2
IMG = {}
def img(p, non=False):
    if not p: return None
    k = (p, non)
    if k not in IMG:
        IMG[k] = bpy.data.images.load(os.path.join(ROOT, p), check_existing=True)
        if non: IMG[k].colorspace_settings.name = "Non-Color"
    return IMG[k]
def scan_mat(m, spec, tint=None):
    m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); t.links.new(b.outputs[0], o.inputs[0])
    def tex(p, non=False):
        im = img(p, non)
        if im is None: return None
        n = t.nodes.new("ShaderNodeTexImage"); n.image = im; return n
    c = tex(spec["diff"])
    if c:
        mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
        t.links.new(c.outputs[0], mu.inputs[6]); mu.inputs[7].default_value = (*(tint or spec["tint"]), 1); t.links.new(mu.outputs[2], b.inputs["Base Color"])
    arm = tex(spec.get("arm"), True)
    if arm:
        sp = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(arm.outputs[0], sp.inputs[0]); t.links.new(sp.outputs[1], b.inputs["Roughness"])
    nm_ = tex(spec.get("nor"), True)
    if nm_ and not spec.get("alpha"):
        nm = t.nodes.new("ShaderNodeNormalMap"); t.links.new(nm_.outputs[0], nm.inputs[1]); t.links.new(nm.outputs[0], b.inputs["Normal"])
    al = tex(spec.get("alpha"), True)
    if al: t.links.new(al.outputs[0], b.inputs["Alpha"])
def flat_mat(m, col, rough=.8, vc=False):
    m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = rough
    if vc:
        v = t.nodes.new("ShaderNodeVertexColor"); v.layer_name = "Color"
        mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
        t.links.new(v.outputs[0], mu.inputs[6]); mu.inputs[7].default_value = (*col, 1); t.links.new(mu.outputs[2], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*col, 1)
GT = "assets/raw/forest/green/tex/"
TERR = [GT + "forrest_ground_01/forrest_ground_01_diff_2k.jpg", GT + "forest_leaves_02/forest_leaves_02_diffuse_2k.jpg",
        GT + "mossy_rock/mossy_rock_diff_2k.jpg", GT + "rocky_trail/rocky_trail_diff_2k.jpg", GT + "brown_mud_03/brown_mud_03_diff_2k.jpg"]
def terrain_mat(m):
    m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); t.links.new(b.outputs[0], o.inputs[0]); b.inputs["Roughness"].default_value = .9
    uv = t.nodes.new("ShaderNodeUVMap"); vc = t.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Color"
    sp = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(vc.outputs[0], sp.inputs[0])
    texs = []
    for p, sc in zip(TERR, (.25, .3, .12, .3, .3)):
        mp = t.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (sc, sc, sc); t.links.new(uv.outputs[0], mp.inputs[0])
        n = t.nodes.new("ShaderNodeTexImage"); n.image = img(p); t.links.new(mp.outputs[0], n.inputs[0]); texs.append(n)
    cur = texs[0].outputs[0]
    for k, fac in ((1, vc.outputs[1]), (3, sp.outputs[1]), (4, sp.outputs[2]), (2, sp.outputs[0])):   # forest(A), dirt(G), mud(B), rock(R)
        mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; t.links.new(fac, mx.inputs[0]); t.links.new(cur, mx.inputs[6]); t.links.new(texs[k].outputs[0], mx.inputs[7]); cur = mx.outputs[2]
    gt = t.nodes.new("ShaderNodeMix"); gt.data_type = "RGBA"; gt.blend_type = "MULTIPLY"; gt.inputs[0].default_value = 1
    t.links.new(cur, gt.inputs[6]); gt.inputs[7].default_value = (.62, .9, .42, 1)      # lush meadow tint (rock / path keep most of their colour)
    mx2 = t.nodes.new("ShaderNodeMix"); mx2.data_type = "RGBA"; mx = t.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    t.links.new(sp.outputs[0], mx.inputs[0]); t.links.new(sp.outputs[1], mx.inputs[1])
    t.links.new(mx.outputs[0], mx2.inputs[0]); t.links.new(gt.outputs[2], mx2.inputs[6]); t.links.new(cur, mx2.inputs[7])
    t.links.new(mx2.outputs[2], b.inputs["Base Color"])
def water_mat(m):
    m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.03, .08, .09, 1); b.inputs["Roughness"].default_value = .03
    nz = t.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60; bm = t.nodes.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = .05
    t.links.new(nz.outputs[0], bm.inputs["Height"]); t.links.new(bm.outputs[0], b.inputs["Normal"])
def wood_mat(m):
    m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .85
    n = t.nodes.new("ShaderNodeTexImage"); n.image = img("assets/staging/hero/tex/wood_c.jpg")
    v = t.nodes.new("ShaderNodeVertexColor"); v.layer_name = "Color"
    mu = t.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
    t.links.new(n.outputs[0], mu.inputs[6]); t.links.new(v.outputs[0], mu.inputs[7]); t.links.new(mu.outputs[2], b.inputs["Base Color"])
def import_glb(path):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path); return list(set(bpy.data.objects) - before)
P = lambda x, z, y: Vector((x, -z, y))
# terrain + water + kit
cp = np.array([[c["pos"][0], c["pos"][1]] for c in cams])
for tl in M["tiles"]:
    lx, lz = tl["east"] - CX, tl["south"] - CZ
    big = tl["name"].startswith("VR")
    size = 1024 if big else 256
    if not big and np.min(np.hypot(cp[:, 0] - (lx + size / 2), cp[:, 1] - (lz + size / 2))) > 900:
        continue
    for ob in import_glb(os.path.join(V, "terrain", tl["name"] + ".glb")):
        if ob.parent is None: ob.location = P(lx, lz, 0)
for f in sorted(os.listdir(os.path.join(V, "water"))) + ["KIT:" + f for f in sorted(os.listdir(os.path.join(V, "kit")))]:
    path = os.path.join(V, "kit", f[4:]) if f.startswith("KIT:") else os.path.join(V, "water", f)
    import_glb(path)
# plants near the cameras
PL = json.load(open(os.path.join(V, "plants.json")))["items"]
SRC = {"TR": "build/hero/vegetation", "NT": "build/hero/nature", "NG": "build/hero/nature", "VG": "build/city/valley/meshes", "FR": "build/city/forest/meshes"}
RAD = {"VG_grass": 38, "NG": 55, "VG_fern": 80, "VG_flower": 70, "VG_bush": 220, "VG_rock": 420, "TR": 900, "NT": 600, "VG_stump": 200, "FR": 200, "VG_boulder": 300}
col = {}
def collection(key, look):
    k = (key, look)
    if k in col: return col[k]
    st, name = key.split(":")
    if st == "NT" and name.startswith("NT_Tree"):
        col[k] = None; return None                           # trunks only outside Unreal (twigs are added there)
    c = bpy.data.collections.new(f"{name}{look}")
    for ob in import_glb(os.path.join(ROOT, SRC[st], name + ".glb")):
        for c_ in list(ob.users_collection): c_.objects.unlink(ob)
        c.objects.link(ob)
        for slot in getattr(ob, "material_slots", []):
            mm = slot.material
            if mm is None: continue
            nm = mm.name.split(".")[0]
            new = mm.copy(); slot.material = new
            if nm in MATS:
                tint = {"blue": (.45, .6, 1.4), "pink": (1.4, .6, .9)}.get(look) if look else None
                scan_mat(new, MATS[nm], tint)
            elif nm == "blade":
                flat_mat(new, (.55, .42, .14) if look == "gold" else (.12, .3, .05), .7)
            elif "foliage" in nm and look == "pink":
                nt = new.node_tree; bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bs is not None:
                    src = bs.inputs["Base Color"].links[0].from_socket if bs.inputs["Base Color"].links else None
                    mu = nt.nodes.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
                    if src: nt.links.new(src, mu.inputs[6])
                    mu.inputs[7].default_value = (2.2, .55, 1.1, 1); nt.links.new(mu.outputs[2], bs.inputs["Base Color"])
    col[k] = c; return c
n_inst = 0
for key, x, z, y, yaw, sc, look in PL:
    st, name = key.split(":")
    rk = next((v for k_, v in RAD.items() if name.startswith(k_) or st == k_), 300)
    if np.min(np.hypot(cp[:, 0] - x, cp[:, 1] - z)) > rk:
        continue
    c = collection(key, look)
    if c is None: continue
    e = bpy.data.objects.new("i", None); e.instance_type = "COLLECTION"; e.instance_collection = c; s.collection.objects.link(e)
    e.location = P(x, z, y); e.rotation_euler = (0, 0, yaw); e.scale = (sc,) * 3
    n_inst += 1
for m in bpy.data.materials:
    n = m.name.split(".")[0]
    if n == "vterrain": terrain_mat(m)
    elif n == "water": water_mat(m)
    elif n == "wood": wood_mat(m)
print("valley render:", n_inst, "plants")
for k, cm in enumerate(cams):
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(c); s.camera = c; c.data.lens = cm["lens"]; c.data.clip_end = 6000
    c.location = P(*cm["pos"][:2], cm["pos"][2]); c.rotation_euler = (P(*cm["target"][:2], cm["target"][2]) - c.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = f"{out}_{k}.jpg"; s.render.image_settings.file_format = "JPEG"; bpy.ops.render.render(write_still=True)
