"""Paint the user's ChatGPT elevations back onto a tower model.
blender -b -P tower_project.py -- <in.glb> <out.glb> <user dir> <name> <sink> <tex size>
Bakes every texel's 3D position + normal, then takes its colour from the elevation that faces it (front / right / back / left;
back = front and left = right when there is no image of that side). Roofs, undersides and anything no picture covers keep the
model's own texture. Must use the same framing as tower_prep.py."""
import bpy, sys, os
import numpy as np
from mathutils import Vector

src, out, udir, name, sink, S = sys.argv[sys.argv.index("--") + 1:]
sink, S = float(sink), int(S)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
o = next(x for x in bpy.data.objects if x.type == "MESH")
bpy.context.view_layer.objects.active = o
mw = o.matrix_world
V = np.array([mw @ v.co for v in o.data.vertices])
lo, hi = V.min(0), V.max(0)
size, mid = hi - lo, (lo + hi) / 2
c = np.array([mid[0], mid[1], size[2] / 2 - sink])
print("PROJ", name, "size", size.round(1), "mid", mid.round(2), "centre", c.round(2))

orig_mat = o.data.materials[0]
base = None
for n in orig_mat.node_tree.nodes:
    if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].links:
        base = n.inputs["Base Color"].links[0].from_node.image
W0, H0 = base.size
print("base", base.name, W0, H0)


def bake(kind):
    img = bpy.data.images.new(kind, S, S, alpha=True, float_buffer=True)
    img.generated_color = (0, 0, 0, 0)
    m = bpy.data.materials.new("bake_" + kind)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    outn = t.nodes.new("ShaderNodeOutputMaterial")
    em = t.nodes.new("ShaderNodeEmission")
    geo = t.nodes.new("ShaderNodeNewGeometry")
    vm = t.nodes.new("ShaderNodeVectorMath")
    if kind == "pos":
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = tuple(1 / max(s, 1e-3) for s in size)
        vm.inputs[2].default_value = tuple(-l / max(s, 1e-3) for l, s in zip(lo, size))
        t.links.new(geo.outputs["Position"], vm.inputs[0])
    else:
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = (.5, .5, .5)
        vm.inputs[2].default_value = (.5, .5, .5)
        t.links.new(geo.outputs["True Normal"], vm.inputs[0])
    t.links.new(vm.outputs[0], em.inputs[0])
    t.links.new(em.outputs[0], outn.inputs[0])
    tex = t.nodes.new("ShaderNodeTexImage")
    tex.image = img
    t.nodes.active = tex
    for i in range(len(o.data.materials)):
        o.data.materials[i] = m
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 1
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "METAL"
        p.get_devices()
        for d in p.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception as e:
        print(e)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.bake(type="EMIT", margin=3, use_clear=True)
    a = np.empty(S * S * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(S, S, 4)


P4, N4 = bake("pos"), bake("nrm")
for i in range(len(o.data.materials)):
    o.data.materials[i] = orig_mat
used = P4[..., 3] > .5
pos = lo + P4[..., :3][used] * size
nrm = N4[..., :3][used] * 2 - 1
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-6
print("texels used", int(used.sum()))


def load(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[..., :3]
    valid = (a.min(-1) < .92) | ((a.max(-1) - a.min(-1)) > .07)
    return a, valid


Z = np.array([0, 0, 1.0])
views = []
for k, f, right, wd, fallback in (("front", (0, 1, 0), (1, 0, 0), size[0], None), ("right", (-1, 0, 0), (0, 1, 0), size[1], None),
                                  ("back", (0, -1, 0), (-1, 0, 0), size[0], "front"), ("left", (1, 0, 0), (0, -1, 0), size[1], "right")):
    p = os.path.join(udir, f"{name}_{k}_new.png")
    mirror = False
    if not os.path.exists(p):
        p = os.path.join(udir, f"{name}_{fallback}_new.png")
        mirror = True                                              # project the opposite face's picture straight through
        if not os.path.exists(p):
            continue
    img, valid = load(p)
    land = wd > size[2]
    rx, ry = (1536, 1024) if land else (1024, 1536)
    scale = max(wd * 1.03 / (rx / max(rx, ry)), size[2] * 1.03 / (ry / max(rx, ry)))
    Wm, Hm = scale * rx / max(rx, ry), scale * ry / max(rx, ry)
    f, right = np.array(f, float), np.array(right, float)
    if mirror:                                                     # same picture, seen from behind: right axis flips with the view
        right = -right if k in ("back", "left") else right
        right = np.array({"back": (1, 0, 0), "left": (0, 1, 0)}[k], float)
    views.append((k, f, right, Wm, Hm, img, valid, mirror))
    print("view", k, "from", os.path.basename(p), "mirror" if mirror else "", "W,H m", round(Wm, 1), round(Hm, 1))

acc = np.zeros((len(pos), 3), np.float32)
wsum = np.zeros(len(pos), np.float32)
rel = pos - c
for k, f, right, Wm, Hm, img, valid, mirror in views:
    h, w = valid.shape
    u = .5 + rel @ right / Wm
    v = .5 + rel @ Z / Hm
    inside = (u > 0) & (u < 1) & (v > 0) & (v < 1)
    xi = np.clip((u * w).astype(int), 0, w - 1)
    yi = np.clip((v * h).astype(int), 0, h - 1)            # blender pixels: row 0 = bottom
    face = np.clip(nrm @ -f, 0, 1)
    wgt = face ** 3 * inside * valid[yi, xi] * (.7 if mirror else 1.0)
    acc += img[yi, xi] * wgt[:, None]
    wsum += wgt
a = np.empty(W0 * H0 * 4, np.float32)
base.pixels.foreach_get(a)
old = a.reshape(H0, W0, 4)
# baked maps are S x S; the base texture is W0 x H0 (same UV space)
yy, xx = np.nonzero(used)
by = np.clip((yy * H0 / S).astype(int), 0, H0 - 1)
bx = np.clip((xx * W0 / S).astype(int), 0, W0 - 1)
oldc = old[by, bx, :3]
new = acc / np.maximum(wsum, 1e-6)[:, None]
up = np.clip((np.abs(nrm[:, 2]) - .55) * 4, 0, 1)                 # roofs and soffits keep their own look
k_ = np.clip(wsum * 4, 0, 1) * (1 - up)
col = oldc * (1 - k_[:, None]) + new * k_[:, None]
print("covered by pictures:", round(float((k_ > .5).mean()) * 100, 1), "%")
res = np.zeros((S, S, 4), np.float32)
res[..., 3] = 1
if (W0, H0) != (S, S):
    o2 = np.empty(W0 * H0 * 4, np.float32); base.pixels.foreach_get(o2); o2 = o2.reshape(H0, W0, 4)
    iy = (np.arange(S) * H0 / S).astype(int); ix = (np.arange(S) * W0 / S).astype(int)
    res[..., :3] = o2[iy][:, ix, :3]
else:
    res[..., :3] = old[..., :3]
res[yy, xx, :3] = col
out_img = bpy.data.images.new(name + "_painted", S, S, alpha=False)
out_img.pixels.foreach_set(res.ravel())
out_img.pack()
for n in orig_mat.node_tree.nodes:
    if n.type == "TEX_IMAGE" and n.image == base:
        n.image = out_img
bpy.ops.object.select_all(action="DESELECT")
o.select_set(True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_image_quality=92)
prev = out.replace(".glb", "_tex.jpg")
out_img.filepath_raw = prev
out_img.file_format = "JPEG"
out_img.save()
print("PROJ DONE", out)
