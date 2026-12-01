"""Bagh-e-Quaid garden dressing, laid ON TOP of the map's own grass (chunk grass is at z=0.04, paving at 0.14).
No lawn slabs: the real grass shows everywhere. Marble cross avenues with raised-rim water channels, an
eight-point-star fountain in front and four corner fountains. Origin = ground level, centre of the Mazar."""
import bpy, math, sys
out = sys.argv[sys.argv.index("--") + 1:][0]
bpy.ops.wm.read_factory_settings(use_empty=True)
IN, OUT = 31.0, 138.0          # avenues run from under the platform edge to here
TOP = 0.24; SKIRT = 1.2        # walk surface, and how far the sides go below ground

def pbr(name, col, r):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = r
    return m
marble = pbr("marble", (0.66, 0.64, 0.60), 0.5)
band = pbr("band", (0.40, 0.37, 0.33), 0.6)
water = pbr("water", (0.02, 0.22, 0.26), 0.05)
parts = []

def box(x0, x1, y0, y1, z0, z1, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object; o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(mat); parts.append(o); return o

def rbox(a0, a1, b0, b1, z0, z1, mat, rot):
    """box given along +x (a = along, b = across), rotated by a multiple of 90 degrees about the centre"""
    c = {0: lambda a, b: (a, b), 1: lambda a, b: (-b, a), 2: lambda a, b: (-a, -b), 3: lambda a, b: (b, -a)}[rot]
    (xa, ya), (xb, yb) = c(a0, b0), c(a1, b1)
    box(min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), z0, z1, mat)

def prism(pts, z0, z1, mat, cx, cy):
    n = len(pts)
    v = [(x + cx, y + cy, z0) for x, y in pts] + [(x + cx, y + cy, z1) for x, y in pts]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new("p"); me.from_pydata(v, [], f); me.materials.append(mat)
    o = bpy.data.objects.new("p", me); bpy.context.scene.collection.objects.link(o); parts.append(o)

def ring(outer, inner, z0, z1, mat, cx, cy):
    n = len(outer); v = []
    for z in (z0, z1):
        v += [(x + cx, y + cy, z) for x, y in outer] + [(x + cx, y + cy, z) for x, y in inner]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [(i, j, 2 * n + j, 2 * n + i), (n + j, n + i, 3 * n + i, 3 * n + j), (2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i)]
    me = bpy.data.meshes.new("r"); me.from_pydata(v, [], f); me.materials.append(mat)
    o = bpy.data.objects.new("r", me); bpy.context.scene.collection.objects.link(o); parts.append(o)

def star(r, k=0.76, n=8):
    return [(r * (1 if i % 2 == 0 else k) * math.cos(math.pi * i / n), r * (1 if i % 2 == 0 else k) * math.sin(math.pi * i / n)) for i in range(2 * n)]
def octo(r): return [(r * math.cos(math.pi / 8 + math.pi * i / 4), r * math.sin(math.pi / 8 + math.pi * i / 4)) for i in range(8)]

def fountain(cx, cy, r, shape):
    prism(octo(r * 1.45), -SKIRT, TOP + 0.02, marble, cx, cy)               # plaza
    ring(shape(r), shape(r * 0.9), -SKIRT, 0.85, marble, cx, cy)            # rim
    prism(shape(r * 0.93), 0.30, 0.55, water, cx, cy)
    prism(octo(r * 0.16), 0.2, 1.25, marble, cx, cy)
    prism(octo(r * 0.07), 1.2, 2.1, marble, cx, cy)

PLAZA = 92.0                                                                # fountain distance on the front avenue
for rot in range(4):
    main = rot == 3                                                         # -y = front avenue
    hw = 9.0 if main else 6.5
    rbox(IN, OUT, -hw, hw, -SKIRT, TOP, marble, rot)                         # avenue
    for s in (-1, 1): rbox(IN, OUT, s * hw - 0.35, s * hw + 0.35, -SKIRT, TOP + 0.05, band, rot)
    chan = [(IN + 8, PLAZA - 25), (PLAZA + 25, OUT - 4)] if main else [(IN + 8, 96.0), (109.0, OUT - 4)]
    for a0, a1 in chan:
        w = 2.4
        for s in (-1, 1): rbox(a0, a1, s * w - 0.25, s * w + 0.25, TOP - 0.1, 0.62, marble, rot)
        for a in (a0, a1): rbox(a - 0.25, a + 0.25, -w - 0.25, w + 0.25, TOP - 0.1, 0.62, marble, rot)
        rbox(a0, a1, -w, w, TOP - 0.1, 0.46, water, rot)
for rot in range(4):                                                         # square walk joining the avenues
    rbox(100.0, 105.0, -105.0, 105.0, -SKIRT, TOP - 0.03 - rot * 0.004, marble, rot)
fountain(0, -PLAZA, 13.0, star)
for sx in (-1, 1):
    for sy in (-1, 1): fountain(sx * 102.5, sy * 102.5, 6.0, octo)

bpy.ops.object.select_all(action='DESELECT')
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join(); g = bpy.context.view_layer.objects.active; g.name = "garden"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.uv.cube_project(cube_size=8.0); bpy.ops.object.mode_set(mode='OBJECT')   # 8 m tiling for water / marble
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
print(f"GARDEN OK dims={tuple(round(d, 1) for d in g.dimensions)} tris={sum(len(p.vertices) - 2 for p in g.data.polygons)}")
