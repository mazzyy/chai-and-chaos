"""Blender: turn one downloaded character into a light game NPC (the owner's models in ~/Downloads/charactors).
  Blender -b -P tools/character/npc_prep.py -- <source.fbx> <name> <out dir>
Steps
  1. import, scale to a real height if the file is off (one CC export is 0.43 m tall), apply transforms
  2. drop parts a street NPC never shows and that need costly see-through shading: cornea, tear line, eye occlusion,
     teeth, tongue
  3. join everything under the armature; every material gets a tile in one of two atlases, sized by its surface
     (faces x3): body.png 2048 (opaque: skin, eyes, clothes, shoes) and hair.png 1024 RGBA (hair, lashes, beard,
     glasses: alpha-tested). The colours are baked from the original textures (emission bake, so lighting and
     metal settings don't leak in). ~12-30 materials -> 2 per person.
  4. decimate the opaque part to <= 32k triangles, protecting the head; shape keys removed
  5. export FBX (armature object named 'root' -> Unreal root bone at the feet) + info.json"""
import json
import math
import sys
from pathlib import Path
import bmesh
import bpy

a = sys.argv[sys.argv.index("--") + 1:]
SRC, NAME, OUT = Path(a[0]), a[1], Path(a[2])
OUT.mkdir(parents=True, exist_ok=True)
import os
BODY_PX, HAIR_PX = 2048, 1024
BODY_TRIS = int(os.environ.get("NPC_TRIS", "0"))                # 0 = keep the full mesh (Unreal makes the LODs)
DROP = ("cornea", "occlusion", "tearline", "tongue", "teeth")
MASK_HINT = ("hair", "lash", "beard", "moustache", "brow", "scalp", "transparen", "eyewear", "glasses", "haircut")
FACE_HINT = ("head", "face", "eye", "skin_head")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SRC), use_anim=False, automatic_bone_orientation=False)
sc = bpy.context.scene
arms = [o for o in sc.objects if o.type == "ARMATURE"]
if len(arms) != 1:
    raise SystemExit(f"[npc-prep] {NAME}: {len(arms)} armatures, need 1")
arm = arms[0]
for act in list(bpy.data.actions):
    bpy.data.actions.remove(act)
if arm.animation_data:
    arm.animation_data_clear()
from mathutils import Matrix
for pb in arm.pose.bones:                                     # the file's last pose (one CC export is posed 0.43 m tall)
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == "MESH"]
# rigid parts parented to a bone: give them a full-weight group so they survive the join
for o in meshes:
    if o.parent == arm and o.parent_type == "BONE" and o.parent_bone:
        mw = o.matrix_world.copy()
        g = o.vertex_groups.new(name=o.parent_bone)
        g.add(range(len(o.data.vertices)), 1.0, "REPLACE")
        o.parent = arm; o.parent_type = "OBJECT"; o.matrix_world = mw
        if not any(m.type == "ARMATURE" for m in o.modifiers):
            o.modifiers.new("Armature", "ARMATURE").object = arm
meshes = [o for o in meshes if any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers)]
for o in meshes:
    if o.data.shape_keys:
        o.shape_key_clear()
    o.animation_data_clear()


def height():
    dg = bpy.context.evaluated_depsgraph_get()
    z0, z1 = 1e9, -1e9
    for o in meshes:
        for v in o.data.vertices:
            z = (o.matrix_world @ v.co).z
            z0, z1 = min(z0, z), max(z1, z)
    return z0, z1


z0, z1 = height()
h = z1 - z0
fix = 1.0
if h < 1.3 or h > 2.15:
    fix = 1.8 / h
    arm.scale = [s * fix for s in arm.scale]
    for o in meshes:
        if o.parent != arm:
            o.scale = [s * fix for s in o.scale]
bpy.ops.object.select_all(action="DESELECT")
for o in [arm] + meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
z0, z1 = height()
arm.location.z -= z0                                          # feet on the ground
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

# ---------------------------------------------------------------- join and sort the materials
for o in meshes:                                              # same UV layer name everywhere, or the join loses UVs
    uvs = o.data.uv_layers
    if not len(uvs):
        uvs.new(name="src")
    for uv in list(uvs)[1:]:
        uvs.remove(uv)
    uvs[0].name = "src"
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
body.name = f"{NAME}_mesh"
me = body.data
for i, uvl in enumerate(list(me.uv_layers)):
    if i > 0:
        me.uv_layers.remove(uvl)
src_uv = me.uv_layers[0]; src_uv.name = "src"


def principled(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.use_nodes else None


def see_through(img):
    """True if a real share of the image is transparent (skin maps often carry a full-white alpha)"""
    import numpy as np
    if img is None or not img.has_data and not img.size[0]:
        return False
    px = np.empty(img.size[0] * img.size[1] * img.channels, np.float32)
    img.pixels.foreach_get(px)
    a = px.reshape(-1, img.channels)[:, 3 if img.channels == 4 else 0]
    return float((a < .5).mean()) > .03


def masked(m):
    if m is None:
        return False
    nm = m.name.lower()
    if any(k in nm for k in MASK_HINT):
        return True
    p = principled(m)
    if p is None:
        return False
    al = p.inputs["Alpha"]
    if al.is_linked:
        n = al.links[0].from_node
        return n.type == "TEX_IMAGE" and see_through(n.image)
    return al.default_value < .6


mats = list(me.materials)
kind = []
for m in mats:
    nm = (m.name if m else "").lower()
    kind.append("drop" if any(k in nm for k in DROP) else ("hair" if masked(m) else "body"))
bm = bmesh.new(); bm.from_mesh(me)
gone = [f for f in bm.faces if kind[f.material_index] == "drop"]
bmesh.ops.delete(bm, geom=gone, context="FACES")
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
# per material: surface area (faces weighted x3) and the bounding box of its source UVs
uvl = bm.loops.layers.uv["src"]
area, box = {}, {}
for f in bm.faces:
    i = f.material_index
    w = 3.0 if any(k in (mats[i].name.lower() if mats[i] else "") for k in FACE_HINT) else 1.0
    area[i] = area.get(i, 0) + f.calc_area() * w
    for l in f.loops:
        box.setdefault(i, []).append(tuple(l[uvl].uv))
import numpy as np
for i, uv in box.items():                                     # robust range: a few stray UVs must not shrink the rest
    q = np.asarray(uv)
    lo_, hi_ = np.percentile(q, .5, axis=0), np.percentile(q, 99.5, axis=0)
    box[i] = [lo_[0], lo_[1], hi_[0], hi_[1]]


def pack(ids):
    """square tiles (side ~ sqrt(area)) shelf-packed into the unit square; returns {id: (x, y, side)}"""
    ids = sorted(ids, key=lambda i: -area[i])
    tot = sum(area[i] for i in ids) or 1.0
    lo, hi, best = 0.05, 2.0, None
    for _ in range(40):
        k = (lo + hi) / 2
        x = y = rowh = 0.0
        out, ok = {}, True
        for i in ids:
            s = max(k * math.sqrt(area[i] / tot), 0.03)
            if x + s > 1.0:
                x, y, rowh = 0.0, y + rowh, 0.0
            if y + s > 1.0 or s > 1.0:
                ok = False; break
            out[i] = (x, y, s); x += s; rowh = max(rowh, s)
        if ok:
            best, lo = out, k
        else:
            hi = k
    return best


tiles = {"body": pack([i for i in area if kind[i] == "body"]), "hair": pack([i for i in area if kind[i] == "hair"]) if any(kind[i] == "hair" for i in area) else {}}
atl = bm.loops.layers.uv.new("atlas")
for f in bm.faces:
    i = f.material_index
    t = tiles[kind[i]].get(i)
    b = box[i]
    du, dv = max(b[2] - b[0], 1e-6), max(b[3] - b[1], 1e-6)
    x, y, s = t
    px = 4.0 / (BODY_PX if kind[i] == "body" else HAIR_PX)
    for l in f.loops:
        u, v = l[uvl].uv
        fu, fv = min(max((u - b[0]) / du, 0.0), 1.0), min(max((v - b[1]) / dv, 0.0), 1.0)
        l[atl].uv = (x + px + fu * (s - 2 * px), y + px + fv * (s - 2 * px))
bm.to_mesh(me); bm.free()
me.uv_layers["atlas"].active = True
me.uv_layers["src"].active_render = True

# ---------------------------------------------------------------- bake the two atlases
sc.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception:
    pass
sc.cycles.samples = 4
sc.render.bake.margin = 6
sc.render.bake.use_clear = True
img = {"body": bpy.data.images.new(f"T_{NAME}_body", BODY_PX, BODY_PX, alpha=False),
       "hair": bpy.data.images.new(f"T_{NAME}_hair", HAIR_PX, HAIR_PX, alpha=True)}
img_a = bpy.data.images.new(f"T_{NAME}_hair_a", HAIR_PX, HAIR_PX, alpha=False)


def source(m, which):
    """socket (or constant) that feeds base colour / alpha"""
    if m is None or not m.use_nodes:
        return None, (0.5, 0.5, 0.5, 1) if which == "color" else 1.0
    p = principled(m)
    nt = m.node_tree
    if which == "alpha":
        if p is not None and p.inputs["Alpha"].is_linked:
            return p.inputs["Alpha"].links[0].from_socket, None
        op = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "opac" in n.image.name.lower()), None)
        if op:
            return op.outputs["Color"], None
        return None, p.inputs["Alpha"].default_value if p else 1.0
    if p is not None:
        bc = p.inputs["Base Color"]
        return (bc.links[0].from_socket, None) if bc.is_linked else (None, tuple(bc.default_value))
    t = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    return (t.outputs["Color"], None) if t else (None, (0.5, 0.5, 0.5, 1))


DUMMY = bpy.data.images.new("bake_dummy", 64, 64)


def bake_pass(which_kind, which, target):
    keep, any_ = [], False
    seen = set()
    for idx, m in enumerate(me.materials):
        if m is None or m.name in seen:
            continue
        seen.add(m.name)
        if not m.use_nodes:
            m.use_nodes = True
        nt = m.node_tree
        if kind[idx] != which_kind:                              # other materials: write into a throw-away image
            tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = DUMMY
            for n in nt.nodes:
                n.select = False
            tn.select = True; nt.nodes.active = tn
            keep.append((nt, tn))
            continue
        any_ = True
        for n in nt.nodes:                                       # textures read the original UVs
            if n.type == "TEX_IMAGE" and not n.inputs["Vector"].is_linked:
                uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "src"
                nt.links.new(uvn.outputs["UV"], n.inputs["Vector"]); keep.append((nt, uvn))
        outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]
        out = next((n for n in outs if n.is_active_output), outs[0] if outs else None) or nt.nodes.new("ShaderNodeOutputMaterial")
        old = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None
        em = nt.nodes.new("ShaderNodeEmission")
        sock, const = source(m, which)
        if sock is not None:
            nt.links.new(sock, em.inputs["Color"])
        elif which == "color":
            em.inputs["Color"].default_value = const
        else:
            em.inputs["Color"].default_value = (const, const, const, 1)
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = target
        for n in nt.nodes:
            n.select = False
        tn.select = True; nt.nodes.active = tn
        keep.append((nt, em)); keep.append((nt, tn)); keep.append((nt, ("restore", out, old)))
    if not any_:
        for nt, n in keep:
            nt.nodes.remove(n)
        return False
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
    for nt, n in reversed(keep):
        if isinstance(n, tuple):
            _, out, old = n
            if old is not None:
                nt.links.new(old, out.inputs["Surface"])
        else:
            nt.nodes.remove(n)
    return True


bake_pass("body", "color", img["body"])
has_hair = bake_pass("hair", "color", img["hair"])
if has_hair:
    bake_pass("hair", "alpha", img_a)
    import numpy as np
    c = np.array(img["hair"].pixels[:]).reshape(-1, 4)
    al = np.array(img_a.pixels[:]).reshape(-1, 4)[:, 0]
    c[:, 3] = al
    img["hair"].pixels[:] = c.ravel().tolist()
for k, im in img.items():
    if k == "hair" and not has_hair:
        continue
    im.filepath_raw = str(OUT / f"T_{NAME}_{k}.png"); im.file_format = "PNG"; im.save()

# ---------------------------------------------------------------- two plain materials, split, decimate
new = {}
for k in ("body", "hair"):
    m = bpy.data.materials.new(f"M_{NAME}_{k}"); m.use_nodes = True
    p = principled(m); t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img[k]
    m.node_tree.links.new(t.outputs["Color"], p.inputs["Base Color"])
    if k == "hair":
        m.node_tree.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
    p.inputs["Roughness"].default_value = .65
    new[k] = m
old_kind = list(kind)
for f in me.polygons:
    f.material_index = 0 if old_kind[f.material_index] == "body" else 1
me.materials.clear()
me.materials.append(new["body"]); me.materials.append(new["hair"])
me.uv_layers.remove(me.uv_layers["src"])
me.uv_layers["atlas"].name = "UVMap"
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True); bpy.context.view_layer.objects.active = body
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.separate(type="MATERIAL")
bpy.ops.object.mode_set(mode="OBJECT")
parts = [o for o in sc.objects if o.type == "MESH"]
tris_before = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts)
for o in parts:
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    is_body = bool(o.data.polygons) and o.data.materials[o.data.polygons[0].material_index] == new["body"]
    cap = BODY_TRIS if is_body else 14000
    if BODY_TRIS and n > cap:
        d = o.modifiers.new("Decimate", "DECIMATE"); d.ratio = cap / n; d.use_collapse_triangulate = True
        head = next((g.name for g in o.vertex_groups if g.name.split(":")[-1] in ("Head", "CC_Base_Head", "head")), None)
        if head and is_body:
            d.vertex_group = head; d.invert_vertex_group = True; d.vertex_group_factor = 0.6
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_move_to_index(modifier="Decimate", index=0)
        bpy.ops.object.modifier_apply(modifier="Decimate")
    o.name = f"{NAME}_{'body' if is_body else 'hair'}"
tris_after = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts)
for o in parts:                                                # one material slot each, no empty slots in Unreal
    used = {p.material_index for p in o.data.polygons}
    if len(used) == 1 and len(o.data.materials) > 1:
        keep_m = o.data.materials[used.pop()]
        o.data.materials.clear(); o.data.materials.append(keep_m)
        for p in o.data.polygons:
            p.material_index = 0
arm.name = "root"; arm.data.name = "root"
for im in list(bpy.data.images):                              # keep only the two atlases in the saved file
    if im not in (img["body"], img["hair"]):
        bpy.data.images.remove(im)
for m in list(bpy.data.materials):
    if m not in new.values():
        bpy.data.materials.remove(m)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"{NAME}.blend"))
bpy.ops.object.select_all(action="DESELECT")
for o in [arm] + parts:
    o.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(OUT / f"{NAME}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                         add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE", apply_unit_scale=True,
                         primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL", path_mode="STRIP")
info = dict(name=NAME, source=str(SRC), scale_fix=round(fix, 3), tris_source=tris_before, tris=tris_after,
            bones=len(arm.data.bones), first_bones=[b.name for b in arm.data.bones][:6],
            materials={k: sum(1 for x in old_kind if x == k) for k in ("body", "hair", "drop")}, hair=has_hair)
(OUT / "info.json").write_text(json.dumps(info, indent=1))
print("[npc-prep]", json.dumps(info))
