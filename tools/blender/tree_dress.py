"""Dress Unreal's sample tree skeleton (branches only) with its leaf twigs -> one static tree GLB.
blender -b -P tree_dress.py -- <vegetation dir> <out.glb> <seed> <twigs> <twig scale> <r,g,b tint> [crown flatten]
Twigs go on thin branch ends (found from the mesh: small local thickness), pointing away from the trunk and up."""
import bpy, sys, math, random, os
import numpy as np
from mathutils import Vector, Matrix, kdtree

a = sys.argv[sys.argv.index("--") + 1:]
D, out, seed, ntw, tsc = a[0], a[1], int(a[2]), int(a[3]), float(a[4])
tint = [float(x) for x in a[5].split(",")]
flat = float(a[6]) if len(a) > 6 else 1.0
rng = random.Random(seed)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(D, "PVE_Deciduous_Tree_01.glb"))
tree = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
for m_ in list(tree.modifiers): tree.modifiers.remove(m_)
mw = tree.matrix_world.copy(); tree.parent = None; tree.matrix_world = mw
for o in list(bpy.data.objects):
    if o != tree: bpy.data.objects.remove(o)
bpy.ops.object.select_all(action="DESELECT"); tree.select_set(True); bpy.context.view_layer.objects.active = tree
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
tree.parent = None
V = np.array([v.co[:] for v in tree.data.vertices])
H = V[:, 2].max()
kd = kdtree.KDTree(len(V))
for i, v in enumerate(V): kd.insert(v, i)
kd.balance()
# thin = the neighbours within 6 cm hug a line (no ring wider than ~2.5 cm)
idx = np.random.default_rng(seed).choice(len(V), min(len(V), 60000), replace=False)
thin = []
for i in idx:
    p = V[i]
    if p[2] < H * .32: continue
    nb = [V[j] for _, j, _ in kd.find_range(p, .06)]
    if len(nb) < 4: continue
    nb = np.array(nb); c = nb - nb.mean(0)
    s = np.linalg.svd(c, compute_uv=False)
    if s[1] / math.sqrt(len(nb)) < .012: thin.append(p)
thin = np.array(thin)
print("DRESS thin points", len(thin), "of", len(idx), "height", round(H, 2))
# keep an even spread: one twig per 18 cm cell, then pick ntw of them
cells = {}
for p in thin:
    cells.setdefault(tuple((p / .18).astype(int)), p)
pts = list(cells.values()); rng.shuffle(pts); pts = pts[:ntw]
twigs = []
for k in range(1, 6):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(D, f"Leaf_Twig_0{k}.glb"))
    new = set(bpy.data.objects) - before
    o = max([x for x in new if x.type == "MESH"], key=lambda x: len(x.data.vertices))
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    for x in new:
        if x != o: bpy.data.objects.remove(x)
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    twigs.append(o)
print("DRESS twig tris", [sum(len(p.vertices) - 2 for p in t.data.polygons) for t in twigs])
cx, cy = V[:, 0].mean(), V[:, 1].mean()
made = []
for p in pts:
    out_ = Vector((p[0] - cx, p[1] - cy, 0))
    d = (out_.normalized() if out_.length > 1e-3 else Vector((1, 0, 0))) * rng.uniform(.6, 1.0) + Vector((0, 0, rng.uniform(.2, .9))) + Vector([rng.uniform(-.5, .5) for _ in range(3)])
    d.normalize()
    q = d.to_track_quat("Z", "Y") @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z").to_quaternion()
    t = rng.choice(twigs).copy(); bpy.context.collection.objects.link(t)
    s = tsc * rng.uniform(.8, 1.25)
    t.matrix_world = Matrix.Translation(Vector(p)) @ q.to_matrix().to_4x4() @ Matrix.Scale(s, 4)
    made.append(t)
for t in twigs: bpy.data.objects.remove(t)
# tint the foliage (neem / gulmohar greens) and make it two-sided
for m in bpy.data.materials:
    if "Foliage" in m.name:
        m.name = "foliage_pve"
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                lk = n.inputs["Base Color"].links
                if lk:
                    mix = m.node_tree.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 1
                    m.node_tree.links.new(lk[0].from_socket, mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1)
                    m.node_tree.links.new(mix.outputs[2], n.inputs["Base Color"])
        m.use_backface_culling = False
    elif "Bark" in m.name:
        m.name = "bark_pve"
bpy.ops.object.select_all(action="DESELECT")
for t in made: t.select_set(True)
bpy.context.view_layer.objects.active = made[0]
bpy.ops.object.make_single_user(object=True, obdata=True)
bpy.ops.object.join()
leaves = bpy.context.view_layer.objects.active
leaves.name = "leaves"
if flat != 1.0:                                   # squash the crown (umbrella-like neem / gulmohar)
    for o in (leaves, tree):
        for v in o.data.vertices:
            if v.co.z > H * .3: v.co.z = H * .3 + (v.co.z - H * .3) * flat
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (tree, leaves))
print("DRESS done", len(made), "twigs, total tris", tris)
bpy.ops.object.select_all(action="DESELECT"); tree.select_set(True); leaves.select_set(True)
bpy.context.view_layer.objects.active = tree
bpy.ops.object.join()                                  # one object -> one Unreal static mesh named after the file
tree = bpy.context.view_layer.objects.active
tree.name = tree.data.name = os.path.splitext(os.path.basename(out))[0]
bpy.ops.object.select_all(action="DESELECT"); tree.select_set(True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_image_quality=90)
