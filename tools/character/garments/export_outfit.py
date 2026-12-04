"""Turn a draped outfit (drape.blend) into a skinned FBX for Unreal, on the MetaHuman body skeleton.

blender -b <dir>/drape.blend -P export_outfit.py -- <out.fbx> [--name SKM_Hero_ShalwarKameez]

- joins every garment piece into one mesh (materials: 0 fabric, 1 buttons), gives cloth thickness
- UVs: smart projection scaled so 1 UV unit = 1 m of cloth (the material tiles the fabric swatch)
- skin weights copied from the body (nearest surface), then smoothed over the kameez skirt so the
  part between the legs does not split when he walks (Chaos cloth on the hem comes later)
- parented to the imported armature ("root"), exported in the same frame it came in, so it imports
  onto the existing MetaHuman body skeleton in Unreal
"""
import sys, os, argparse
import bpy, bmesh
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--name", default="SKM_Hero_ShalwarKameez")
ap.add_argument("--skirt-smooth", type=int, default=40)
a = ap.parse_args(argv)
CM = 0.01
sc = bpy.context.scene
ROOT = bpy.data.objects["root"]
SRC = bpy.data.objects["BodyMesh_1_LOD0"]
HOLDER = ROOT.parent                                    # BodyMesh_1 empty (scale 0.01) from the UE export


def sel(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


# materials
fab = bpy.data.materials.get("M_Hero_Cotton") or bpy.data.materials.new("M_Hero_Cotton")
btn = bpy.data.materials.get("M_Hero_Button") or bpy.data.materials.new("M_Hero_Button")
pieces = [o for o in sc.objects if o.type == "MESH" and (o.name in ("shalwar", "kameez", "collar", "placket", "yoke")
                                                        or o.name.startswith(("cuff_", "button_", "pleat_", "facing_")))]
# keep every piece at least MIN_GAP off the skin: the cloth sim rests it ~2 mm away, which z-fights or
# pokes through in Unreal (the preview body has the vest painted on, which then shows on the shoulders)
from mathutils.bvhtree import BVHTree
from mathutils import Vector
MIN_GAP = 0.8 * CM
bodyc = bpy.data.objects["BodyCollider"]
bvh = BVHTree.FromPolygons([v.co.copy() for v in bodyc.data.vertices], [tuple(p.vertices) for p in bodyc.data.polygons])
for o in pieces:
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    moved = 0
    for v in o.data.vertices:
        w = o.matrix_world @ v.co
        loc, nrm, _, dist = bvh.find_nearest(w)
        if loc is None:
            continue
        d = w - loc
        side = d.dot(nrm)
        if side < MIN_GAP:
            w2 = loc + nrm * MIN_GAP
            v.co = o.matrix_world.inverted() @ w2
            moved += 1
    o.data.update()
    print(f"[export] {o.name}: pushed {moved} verts to >= {MIN_GAP / CM:.1f} cm off the skin", flush=True)
for o in pieces:
    o.data.materials.clear(); o.data.materials.append(fab); o.data.materials.append(btn)
    is_btn = o.name.startswith("button_")
    for p in o.data.polygons:
        p.material_index = 1 if is_btn else 0
        p.use_smooth = True
    o["is_skirt"] = o.name == "kameez"
    if not is_btn:
        s = o.modifiers.new("thick", "SOLIDIFY")
        s.thickness = (0.45 if o.name in ("collar", "placket", "yoke") or o.name.startswith(("pleat_", "facing_")) else 0.22) * CM
        s.offset = 0.0; s.use_rim = True
        sel([o]); bpy.ops.object.modifier_apply(modifier=s.name)
    sel([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# remember which verts are kameez skirt (below the hip line) before joining
arm = ROOT
hip_z = (arm.matrix_world @ arm.data.bones["thigh_l"].head_local).z
for o in pieces:
    g = o.vertex_groups.new(name="_skirt")
    if o.name == "kameez":
        idx = [v.index for v in o.data.vertices if v.co.z < hip_z + 4 * CM]
        if idx:
            g.add(idx, 1.0, "REPLACE")
sel(pieces, pieces[[p.name for p in pieces].index("kameez")] if any(p.name == "kameez" for p in pieces) else pieces[0])
bpy.ops.object.join()
OUT = bpy.context.view_layer.objects.active
OUT.name = a.name; OUT.data.name = a.name
for g in list(OUT.vertex_groups):
    if g.name not in ("_skirt",):
        OUT.vertex_groups.remove(g)
print(f"[export] joined {len(pieces)} pieces -> {len(OUT.data.vertices)} verts", flush=True)

# UVs, scaled to world size
sel([OUT]); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.002, scale_to_bounds=False)
bpy.ops.object.mode_set(mode="OBJECT")
me = OUT.data; uv = me.uv_layers.active.data
a3 = a2 = 0.0
for p in me.polygons:
    a3 += p.area
    pts = [uv[li].uv for li in p.loop_indices]
    s2 = 0.0
    for i in range(1, len(pts) - 1):
        u1, u2 = pts[i] - pts[0], pts[i + 1] - pts[0]
        s2 += abs(u1.x * u2.y - u1.y * u2.x) / 2
    a2 += s2
k = (a3 / max(a2, 1e-12)) ** 0.5                       # metres per UV unit now -> make it 1
for l in uv:
    l.uv = l.uv * k
print(f"[export] uv scale x{k:.3f} (1 UV = 1 m)", flush=True)

# skin weights from the body
dt = OUT.modifiers.new("dt", "DATA_TRANSFER")
dt.object = SRC; dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}
dt.vert_mapping = "POLYINTERP_NEAREST"; dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
sel([OUT]); bpy.ops.object.datalayout_transfer(modifier=dt.name)
bpy.ops.object.modifier_apply(modifier=dt.name)

# smooth the skirt weights (diffuse over the mesh, skirt verts only)
names = [g.name for g in OUT.vertex_groups if g.name != "_skirt"]
gi = {g.index: j for j, g in enumerate(g for g in OUT.vertex_groups if g.name != "_skirt")}
skirt_idx = OUT.vertex_groups["_skirt"].index
nv = len(OUT.data.vertices)
Wt = np.zeros((nv, len(names)), np.float32); skirt = np.zeros(nv, bool)
for v in OUT.data.vertices:
    for g in v.groups:
        if g.group == skirt_idx:
            skirt[v.index] = g.weight > 0.5
        elif g.group in gi:
            Wt[v.index, gi[g.group]] = g.weight
E = np.array([e.vertices[:] for e in OUT.data.edges])
deg = np.bincount(E.ravel(), minlength=nv).astype(np.float32)
for it in range(a.skirt_smooth):
    acc = np.zeros_like(Wt)
    np.add.at(acc, E[:, 0], Wt[E[:, 1]]); np.add.at(acc, E[:, 1], Wt[E[:, 0]])
    avg = acc / np.maximum(deg, 1)[:, None]
    Wt[skirt] = 0.5 * Wt[skirt] + 0.5 * avg[skirt]
# keep the 8 strongest influences, normalise
top = np.argsort(-Wt, 1)[:, 8:]
np.put_along_axis(Wt, top, 0, 1)
Wt /= np.maximum(Wt.sum(1, keepdims=True), 1e-8)
for g in list(OUT.vertex_groups):
    OUT.vertex_groups.remove(g)
used = np.where(Wt.max(0) > 1e-4)[0]
for j in used:
    g = OUT.vertex_groups.new(name=names[j])
    nz = np.where(Wt[:, j] > 1e-4)[0]
    for i in nz:
        g.add([int(i)], float(Wt[i, j]), "REPLACE")
unweighted = int((Wt.sum(1) < 0.5).sum())
print(f"[export] weights: {len(used)} bones, skirt verts {int(skirt.sum())}, unweighted {unweighted}", flush=True)

# parent to the armature, keep world placement
mw = OUT.matrix_world.copy()
OUT.parent = ROOT; OUT.matrix_world = mw
am = OUT.modifiers.new("Armature", "ARMATURE"); am.object = ROOT

# export: holder empty + armature + outfit, same axes as the import
keep = [HOLDER, ROOT, OUT] if HOLDER else [ROOT, OUT]
sel(keep, ROOT)
bpy.ops.export_scene.fbx(filepath=a.out, use_selection=True, object_types={"EMPTY", "ARMATURE", "MESH"},
                         add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE",
                         use_armature_deform_only=False, armature_nodetype="NULL")
print(f"[export] wrote {a.out}", flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(a.out)[0] + ".blend")
