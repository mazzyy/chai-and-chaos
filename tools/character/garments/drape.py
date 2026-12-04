"""Make the hero's shalwar kameez on his exported MetaHuman body, Marvelous-style but scripted.

blender -b -P drape.py -- <body.fbx> <out_dir> [--only shalwar|kameez] [--frames N] [--voxel CM]
                          [--render] [--fabric fabric.png]

Every garment starts as a closed "envelope" solid built around the body: the body inflated
by an ease per region (torso, sleeves), unioned with lofted frustums for the parts that hang free
(kameez skirt, shalwar seat and legs). It is voxel-remeshed into one clean surface. The openings
are then cut out: neckline, rolled sleeves, hem, side slits, waist and ankle cuffs. Blender cloth
then drops it on the body under gravity, with the body (and the shalwar, for the kameez) as
colliders. Pinned bands (shalwar waist and cuffs) hold the gathers, and a rest length longer than
the built shape makes the fabric buckle into folds. All sizes are in cm of the 175 cm body and
come from the armature's joints, so a new body shape only needs a new export.

Writes <out>/<garment>.blend, <garment>_sim.obj (world space) and, with --render, preview PNGs.
"""
import sys, os, json, math, argparse
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("body"); ap.add_argument("out")
ap.add_argument("--only", default="")
ap.add_argument("--frames", type=int, default=45)
ap.add_argument("--voxel", type=float, default=1.0, help="remesh voxel size in cm")
ap.add_argument("--render", action="store_true")
ap.add_argument("--fabric", default="")
ap.add_argument("--self-collide", action="store_true")
ap.add_argument("--head", default="", help="face_default.fbx: the head mesh carries the neck and the slope to the shoulders")
a = ap.parse_args(argv)
os.makedirs(a.out, exist_ok=True)
LOG = {}


def log(k, v):
    LOG[k] = v
    print(f"[drape] {k}: {v}", flush=True)


# ---------------------------------------------------------------------------------------------
# body + skeleton
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=a.body, automatic_bone_orientation=False, ignore_leaf_bones=False)
ARM = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
SRC = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
dg = bpy.context.evaluated_depsgraph_get()
bme = bpy.data.meshes.new_from_object(SRC.evaluated_get(dg))
bme.transform(SRC.matrix_world)
HEAD_ME = None
if a.head:                                             # MetaHuman body stops at the shoulders; the head mesh has the neck
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=a.head, automatic_bone_orientation=False, ignore_leaf_bones=False)
    new = [o for o in bpy.data.objects if o not in before]
    fo = next(o for o in new if o.type == "MESH" and o.name.endswith("LOD0"))
    HEAD_ME = bpy.data.meshes.new_from_object(fo.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    HEAD_ME.transform(fo.matrix_world)
    _hb = bmesh.new(); _hb.from_mesh(HEAD_ME)       # skin only (drop eyes, teeth, lashes, occlusion)
    bmesh.ops.delete(_hb, geom=[f for f in _hb.faces if f.material_index != 0], context="FACES")
    bmesh.ops.delete(_hb, geom=[v for v in _hb.verts if not v.link_faces], context="VERTS")
    _hb.to_mesh(HEAD_ME); _hb.free()
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
_bm = bmesh.new(); _bm.from_mesh(bme)                 # weld UV/normal seams: the UE export splits them,
if HEAD_ME is not None:
    _bm.from_mesh(HEAD_ME)                             # appended; the shared seam welds below
nv0 = len(_bm.verts)                                   # and an unwelded body inflates into a cracked shell
bmesh.ops.remove_doubles(_bm, verts=_bm.verts, dist=0.0002)
bmesh.ops.holes_fill(_bm, edges=[e for e in _bm.edges if e.is_boundary], sides=0)   # cap the neck (head is a separate mesh)
bmesh.ops.triangulate(_bm, faces=[f for f in _bm.faces if len(f.verts) > 4])
bmesh.ops.recalc_face_normals(_bm, faces=_bm.faces)
_bm.to_mesh(bme); _bm.free(); bme.update()
BODY = bpy.data.objects.new("BodyCollider", bme)
bpy.context.scene.collection.objects.link(BODY)
for o in bpy.context.scene.objects:
    if o not in (BODY, ARM):
        o.hide_render = True; o.hide_viewport = True
ARM.hide_render = True

BV = np.array([v.co for v in bme.vertices])
zmin, zmax = BV[:, 2].min(), BV[:, 2].max()
print(f"[drape] welded body {nv0} -> {len(bme.vertices)} verts", flush=True)
CM = 0.01                                        # Blender imports the UE FBX in metres (body has no head, so height is not 175)
log("height_world", float(zmax - zmin)); log("cm", float(CM))


def bone(n, tail=False):
    b = ARM.data.bones[n]
    return np.array(ARM.matrix_world @ (b.tail_local if tail else b.head_local))


UP = np.array([0, 0, 1.0])
lf = bone("upperarm_l") - bone("upperarm_r"); lf[2] = 0; LEFT = lf / np.linalg.norm(lf)
FWD = np.cross(LEFT, UP)                          # feet splay outwards, so use the shoulder line
fw = (bone("ball_l") + bone("ball_r") - bone("foot_l") - bone("foot_r"))
if fw @ FWD < 0:
    FWD = -FWD; LEFT = -LEFT                     # keep LEFT = character's left
LEFT = np.cross(UP, FWD) * np.sign(np.cross(UP, FWD) @ lf)
log("fwd", FWD.round(3).tolist()); log("left", LEFT.round(3).tolist())

# region per body vertex = nearest skeleton segment (bone names are unreliable: MetaHuman hands
# carry weights on corrective/helper joints)
def seg_dist(P, A, B):
    ab = B - A; t = np.clip(((P - A) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (A + t[:, None] * ab), axis=1)


SEGS = []
for s in ("l", "r"):
    SEGS += [("upperarm", f"upperarm_{s}", f"lowerarm_{s}"), ("forearm", f"lowerarm_{s}", f"hand_{s}"),
             ("hand", f"hand_{s}", f"middle_metacarpal_{s}"), ("hand", f"middle_metacarpal_{s}", f"middle_03_{s}"),
             ("leg", f"thigh_{s}", f"calf_{s}"), ("leg", f"calf_{s}", f"foot_{s}"), ("leg", f"foot_{s}", f"ball_{s}"),
             ("torso", f"clavicle_{s}", f"upperarm_{s}"), ("torso", "pelvis", f"thigh_{s}")]
SEGS += [("torso", "pelvis", "spine_01"), ("torso", "spine_01", "spine_03"), ("torso", "spine_03", "spine_05"),
         ("torso", "spine_05", "neck_01"), ("head", "neck_01", "head")]
D = np.stack([seg_dist(BV, bone(a_), bone(b_)) for _, a_, b_ in SEGS], 1)
REG = np.array([r for r, _, _ in SEGS])[D.argmin(1)]
log("regions", {r: int((REG == r).sum()) for r in set(REG)})

NECK = bone("neck_01"); PELV = bone("pelvis")
HIPC = (bone("thigh_l") + bone("thigh_r")) / 2
KNEE_Z = (bone("calf_l")[2] + bone("calf_r")[2]) / 2
ANK_Z = (bone("foot_l")[2] + bone("foot_r")[2]) / 2
log("landmarks_cm", {k: round(float((v - zmin) / CM), 1) for k, v in
                     dict(neck=NECK[2], pelvis=PELV[2], hip=HIPC[2], knee=KNEE_Z, ankle=ANK_Z,
                          shoulder=bone("upperarm_l")[2], elbow=bone("lowerarm_l")[2], wrist=bone("hand_l")[2]).items()})


def hcoord(P, c):
    """lateral (left+), forward, z relative to a centre point."""
    d = P - c
    return d @ LEFT, d @ FWD, P[..., 2] if P.ndim > 1 else P[2]


# ---------------------------------------------------------------------------------------------
# geometry helpers
def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def loft(rings, cap=True):
    """rings: list of (N,3) arrays, top to bottom, same N. Closed tube, capped both ends."""
    N = len(rings[0]); V = np.concatenate(rings); F = []
    for r in range(len(rings) - 1):
        for i in range(N):
            j = (i + 1) % N
            F.append((r * N + i, r * N + j, (r + 1) * N + j, (r + 1) * N + i))
    if cap:
        V = np.vstack([V, rings[0].mean(0), rings[-1].mean(0)])
        t, b = len(V) - 2, len(V) - 1
        last = (len(rings) - 1) * N
        for i in range(N):
            j = (i + 1) % N
            F.append((t, j, i)); F.append((b, last + i, last + j))
    return V, F


def ellipse_ring(c, z, rl, rr, rf, rb, N=72):
    """ring around centre c at height z: half-widths left/right/front/back (super-ellipse-ish)."""
    th = np.linspace(0, 2 * np.pi, N, endpoint=False)
    x, y = np.cos(th), np.sin(th)
    rx = np.where(x >= 0, rl, rr); ry = np.where(y >= 0, rf, rb)
    p = c[None, :] + (rx * x)[:, None] * LEFT + (ry * y)[:, None] * FWD
    p[:, 2] = z
    return p


def slab_extent(mask, z, c, half=1.5, pts=None):
    """extents (left, right, front, back) of body verts (or pts[mask]) in a horizontal slab around c."""
    X = BV if pts is None else pts
    m = mask & (np.abs(X[:, 2] - z) < half * CM)
    if m.sum() < 5:
        return None
    l, f, _ = hcoord(X[m], c)
    return max(l.max(), 0), max(-l.min(), 0), max(f.max(), 0), max(-f.min(), 0)


def inflated_body(ease_cm):
    """copy of the body with every vertex pushed out along its normal by ease_cm[region]."""
    me = bme.copy()
    n = np.array([v.normal for v in me.vertices])
    e = np.array([ease_cm.get(r, 0.0) for r in REG]) * CM
    co = BV + n * e[:, None]
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    ob = bpy.data.objects.new("inflated", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def voxel_union(objs, name):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.remesh_voxel_size = a.voxel * CM
    ob.data.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.voxel_remesh()
    return ob


def delete_verts(ob, kill):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    dead = [bm.verts[i] for i in np.where(kill)[0]]
    bmesh.ops.delete(bm, geom=dead, context="VERTS")
    # keep the largest connected piece
    bm.verts.ensure_lookup_table()
    seen, comps = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        comp, stack = [], [v]; seen.add(v)
        while stack:
            u = stack.pop(); comp.append(u)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w not in seen:
                    seen.add(w); stack.append(w)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    for c in comps[1:]:
        bmesh.ops.delete(bm, geom=c, context="VERTS")
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return len(comps)


def co_of(ob):
    return np.array([v.co for v in ob.data.vertices])


def boundary_mask(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    m = np.array([v.is_boundary for v in bm.verts]); bm.free()
    return m


def smooth(ob, iters=4, factor=0.5, keep_boundary=True):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    vs = [v for v in bm.verts if not (keep_boundary and v.is_boundary)]
    for _ in range(iters):
        bmesh.ops.smooth_vert(bm, verts=vs, factor=factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(ob.data); bm.free(); ob.data.update()


def snap_boundary(ob, plane_pt, plane_n, near_cm=2.5):
    """flatten the jagged voxel edge of an opening onto its cut plane."""
    P = co_of(ob); bnd = boundary_mask(ob)
    d = (P - plane_pt) @ plane_n
    m = bnd & (np.abs(d) < near_cm * CM)
    P[m] -= d[m, None] * plane_n[None, :]
    ob.data.vertices.foreach_set("co", P.ravel()); ob.data.update()
    return int(m.sum())


def set_group(ob, name, weights):
    g = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
    for i, w in enumerate(weights):
        if w > 0:
            g.add([i], float(w), "REPLACE")
    return g


# ---------------------------------------------------------------------------------------------
# garments
def make_shalwar():
    """Baggy trousers: a seat that tapers into two wide legs; the legs balloon around the shin and
    narrow fast into a fitted ankle cuff. The waistband is hidden under the kameez."""
    c = HIPC.copy()
    z_waist = bone("spine_02")[2]
    z_crotch = HIPC[2] - 16 * CM                      # low crotch
    legs_and_hips = (REG == "leg") | (REG == "torso")
    rings = []
    for z in np.linspace(z_waist + 2 * CM, z_crotch, 10):
        l, r, f, b = slab_extent(legs_and_hips, z, c)
        k = (z_waist - z) / (z_waist - z_crotch)
        ease = (1.0 + 7 * k ** 1.5) * CM                 # drawstring waist is snug; fullness below the hips
        rings.append(ellipse_ring(c, z, l + ease, r + ease, f + ease, b + ease))
    parts = [mesh_obj("seat", *loft(rings))]
    for s in ("l", "r"):
        th, kn, an = bone(f"thigh_{s}"), bone(f"calf_{s}"), bone(f"foot_{s}")
        other = bone(f"calf_{'r' if s == 'l' else 'l'}")
        gap = np.linalg.norm((kn - other)[:2]) / 2
        sgn = 1 if s == "l" else -1
        rings = []

        def axis_pt(z):
            if z > kn[2]:
                t = (th[2] - z) / (th[2] - kn[2]); return th + (kn - th) * t
            t = (kn[2] - z) / (kn[2] - an[2]); return kn + (an - kn) * t

        def leg_rad(z):
            p = axis_pt(z)
            legm = (REG == "leg") & (((BV - p) @ LEFT) * sgn > -7 * CM)
            ex = slab_extent(legm, z, p)
            return max(ex) if ex else 6 * CM

        r_ank = leg_rad(ANK_Z + 7 * CM)                  # above the foot, so the instep is not counted
        for z in np.linspace(z_crotch + 10 * CM, ANK_Z - 1 * CM, 20):
            p = axis_pt(z); h = (z - ANK_Z) / CM
            rad = leg_rad(z) if h > 7 else r_ank
            if h < 6:                                    # fitted cuff band
                R = r_ank + 1.5 * CM
            elif h < 12:                                 # quick gather into the cuff
                R = r_ank + 1.5 * CM + (h - 6) / 6 * 9 * CM
            else:                                        # balloon over shin and knee
                R = max(rad + 10.5 * CM, r_ank + 10 * CM)
            if z < z_crotch - 4 * CM:
                R = min(R, gap - 0.8 * CM)
            rings.append(ellipse_ring(p, z, R, R, R, R, N=48))
        parts.append(mesh_obj(f"leg_{s}", *loft(rings)))
    ob = voxel_union(parts, "shalwar")
    P = co_of(ob)
    kill = (P[:, 2] > z_waist) | (P[:, 2] < ANK_Z + 0.5 * CM)
    n = delete_verts(ob, kill)
    snap_boundary(ob, np.array([0, 0, z_waist]), UP); snap_boundary(ob, np.array([0, 0, ANK_Z + 0.5 * CM]), UP)
    smooth(ob, 3)
    P = co_of(ob)
    pin = np.clip(1 - (z_waist - P[:, 2]) / (5 * CM), 0, 1)
    pin = np.maximum(pin, np.clip(1 - (P[:, 2] - ANK_Z) / (6 * CM), 0, 1))
    set_group(ob, "pin", pin)
    set_group(ob, "extra_len", np.clip((z_crotch - P[:, 2]) / (12 * CM), 0, 1))   # extra fabric only in the legs
    log("shalwar", dict(verts=len(P), pieces_cut=n, z_waist_cm=round(float(z_waist - zmin) / CM, 1),
                        z_crotch_cm=round(float(z_crotch - zmin) / CM, 1), r_ank_cm=round(float(r_ank) / CM, 1)))
    return ob


NECK = {}
V_DEPTH, V_HALF = 10.0, 3.0                    # open placket: V depth below the front neckline, half-width at the top (cm)
NECK_EASE = 1.5                                 # cm between neck and kameez neckline
SLEEVE = 0.9                                    # full sleeve, cuff just above the wrist


def make_kameez(under=None):
    """Knee-length kurta: straight from the chest (no waist), full sleeves with wrist cuffs, side slits."""
    inf = inflated_body({"torso": 1.5, "upperarm": 2.0, "forearm": 2.0, "leg": 2.0, "hand": 0.0, "head": 0.0})
    c = HIPC.copy()
    z_hem = KNEE_Z - 5 * CM                         # just below the knee
    z_top = bone("upperarm_l")[2] - 15 * CM         # straight body from just under the armpits: no waist shaping
    torso_legs = (REG == "torso") | (REG == "leg")
    hand = (REG == "hand") | (REG == "forearm") | (REG == "upperarm")
    rings, prev = [], None
    for z in np.linspace(z_top, z_hem - 3 * CM, 18):
        l, r, f, b = slab_extent(torso_legs, z, c)
        if under is not None:
            ex2 = slab_extent(np.ones(len(under), bool), z, c, pts=under)
            if ex2:
                l, r, f, b = max(l, ex2[0]), max(r, ex2[1]), max(f, ex2[2]), max(b, ex2[3])
        ease = 3.0 * CM
        l, r, f, b = l + ease, r + ease, f + ease, b + ease
        if prev is not None:                         # A-line: never narrower than above + flare
            fl = 0.25 * CM
            l, r, f, b = max(l, prev[0] + fl), max(r, prev[1] + fl), max(f, prev[2] + fl * .5), max(b, prev[3] + fl * .5)
        # keep clear of the hanging hands
        hm = hand & (np.abs(BV[:, 2] - z) < 4 * CM)
        if hm.any():
            hl, _, _ = hcoord(BV[hm], c)
            if (hl > 0).any(): l = min(l, hl[hl > 0].min() - 3.0 * CM)
            if (hl < 0).any(): r = min(r, -hl[hl < 0].max() - 3.0 * CM)
        prev = (l, r, f, b)
        rings.append(ellipse_ring(c, z, l, r, f, b))
    skirt = mesh_obj("skirt", *loft(rings))
    ob = voxel_union([inf, skirt], "kameez")
    P = co_of(ob)
    # cuts ----------------------------------------------------------------------------------
    kill = P[:, 2] < z_hem
    # neckline: hug the neck. Opening = the neck's own outline (the loop where the head mesh joins the
    # body) plus a small ease, cut a little below that loop. Everything outside it - the slope from the
    # neck to the shoulders - stays, so the kameez meets the collar.
    NB = (bone("clavicle_l") + bone("clavicle_r")) / 2
    ZN = bone("neck_01")[2]                            # mid-neck: a clean cross-section of the neck alone
    axn = bone("neck_01")
    dn = BV - axn; rr_ = np.hypot(dn @ LEFT, dn @ FWD)
    mN = (np.abs(BV[:, 2] - ZN) < 1.0 * CM) & (rr_ < 12 * CM)
    nc = BV[mN].mean(0); nc[2] = ZN
    dn = BV[mN] - nc
    thn = np.arctan2(dn @ FWD, dn @ LEFT); rn = np.hypot(dn @ LEFT, dn @ FWD)
    Fn = lambda t: np.stack([np.ones_like(t)] + [f(k * t) for k in range(1, 4) for f in (np.cos, np.sin)], 1)
    crn = np.linalg.lstsq(Fn(thn), rn, rcond=None)[0]
    # neckline height: base of the neck, lower at the front (pit of the throat), higher at the back (C7)
    czn = np.array([NB[2] + 4.0 * CM, 0, -1.6 * CM, 0, 0, 0, 0])
    NECK.update(nc=nc, crn=crn, Fn=Fn)
    log("neck", dict(r_mean_cm=round(float(crn[0]) / CM, 1), z_mid_cm=round(float(ZN - zmin) / CM, 1)))
    d = P - nc; th = np.arctan2(d @ FWD, d @ LEFT); rh = np.hypot(d @ LEFT, d @ FWD)
    r_open = Fn(th) @ crn + NECK_EASE * CM
    z_line = Fn(th) @ czn - 1.5 * CM
    kill |= (rh < r_open) & (P[:, 2] > z_line)
    # open placket: a V from the front neckline down V_DEPTH (top buttons undone). It is cut after the
    # drape (cut_v), so the sim and the collar fit see a clean closed neckline.
    zf = NB[2] + 0.9 * CM; zv = zf - V_DEPTH * CM
    NECK.update(zf=zf, zv=zv)
    kill |= (P[:, 2] > ZN + 3 * CM) & (rh < 16 * CM)
    # rolled sleeves end at SLEEVE of elbow->wrist
    for s in ("l", "r"):
        E, Wr = bone(f"lowerarm_{s}"), bone(f"hand_{s}")
        ax = (Wr - E) / np.linalg.norm(Wr - E); Pc = E + SLEEVE * (Wr - E)
        t = (P - Pc) @ ax
        perp = np.linalg.norm((P - Pc) - t[:, None] * ax[None, :], axis=1)
        kill |= (t > 0) & (perp < 16 * CM)
    # side slits from the hem up to the hip line
    z_slit = HIPC[2] - 13 * CM                      # slit from the upper thigh down
    lat, fwd_ = (P - c) @ LEFT, (P - c) @ FWD
    seam_f = np.zeros_like(fwd_)  # side seam at the widest point, roughly fwd=0 shifted by the skirt centre
    kill |= (P[:, 2] < z_slit) & (np.abs(fwd_ - seam_f) < 1.2 * CM) & (np.abs(lat) > 10 * CM)
    n = delete_verts(ob, kill)
    # clean neckline: put the jagged boundary onto the smooth opening curve
    P = co_of(ob); bnd = boundary_mask(ob)
    d = P - nc; th = np.arctan2(d @ FWD, d @ LEFT); rh = np.hypot(d @ LEFT, d @ FWD)
    nb_ = bnd & (rh < 16 * CM) & (P[:, 2] > nc[2] - 12 * CM)
    R_, Z_ = Fn(th[nb_]) @ crn + NECK_EASE * CM, Fn(th[nb_]) @ czn - 1.5 * CM
    Q = nc[None, :] + (R_ * np.cos(th[nb_]))[:, None] * LEFT + (R_ * np.sin(th[nb_]))[:, None] * FWD
    Q[:, 2] = Z_
    P[nb_] = Q
    ob.data.vertices.foreach_set("co", P.ravel()); ob.data.update()
    snap_boundary(ob, np.array([0, 0, z_hem]), UP)
    for s_ in ("l", "r"):
        E, Wr = bone(f"lowerarm_{s_}"), bone(f"hand_{s_}")
        ax = (Wr - E) / np.linalg.norm(Wr - E); snap_boundary(ob, E + SLEEVE * (Wr - E), ax)
    smooth(ob, 8, 0.5)
    P = co_of(ob)
    # it hangs from the collar: pin a band round the neckline so the shoulders cannot slide off
    bnd = boundary_mask(ob)
    d = P - nc; rh2 = np.hypot(d @ LEFT, d @ FWD)
    neck_b = bnd & (rh2 < 16 * CM) & (P[:, 2] > nc[2] - 12 * CM)
    from mathutils.kdtree import KDTree
    kd = KDTree(int(neck_b.sum())); [kd.insert(Vector(p), i) for i, p in enumerate(P[neck_b])]; kd.balance()
    dist = np.array([kd.find(Vector(p))[2] for p in P]) if neck_b.any() else np.full(len(P), 1e9)
    set_group(ob, "pin", np.clip(1 - dist / (5 * CM), 0, 1))
    log("kameez", dict(verts=len(P), pieces_cut=n, z_hem_cm=round((z_hem - zmin) / CM, 1),
                       z_slit_cm=round((z_slit - zmin) / CM, 1)))
    return ob


# ---------------------------------------------------------------------------------------------
# details on the draped kameez: mandarin collar, placket + 3 buttons, rolled sleeve cuffs
def surface_bvh(ob):
    me = ob.data
    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])


def ordered_loop(P, c):
    """sort boundary points around centre c by angle (left/fwd plane)."""
    d = P - c
    ang = np.arctan2(d @ FWD, d @ LEFT)
    return P[np.argsort(ang)], np.sort(ang)


def resample_closed(P, n):
    Q = np.vstack([P, P[:1]]); seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    t = np.r_[0, np.cumsum(seg)]; u = np.linspace(0, t[-1], n, endpoint=False)
    return np.stack([np.interp(u, t, Q[:, k]) for k in range(3)], 1)


def make_collar(km):
    P = co_of(km); bnd = boundary_mask(km)
    NB = (bone("clavicle_l") + bone("clavicle_r")) / 2
    d = P - NB; rh = np.hypot(d @ LEFT, d @ FWD)
    m = bnd & (rh < 16 * CM) & (np.abs(P[:, 2] - NB[2]) < 8 * CM)
    # smooth neckline: radius and height as low-order Fourier series of the angle around the neck
    Q = P[m]; d = Q - NB
    th = np.arctan2(d @ FWD, d @ LEFT); rr = np.hypot(d @ LEFT, d @ FWD); zz = Q[:, 2]
    Fb = lambda t: np.stack([np.ones_like(t)] + [f(k * t) for k in range(1, 4) for f in (np.cos, np.sin)], 1)
    cr = np.linalg.lstsq(Fb(th), rr, rcond=None)[0]; cz = np.linalg.lstsq(Fb(th), zz, rcond=None)[0]
    t96 = np.linspace(-np.pi, np.pi, 96, endpoint=False)
    R96, Z96 = Fb(t96) @ cr, Fb(t96) @ cz
    loop = NB[None, :] + (R96 * np.cos(t96))[:, None] * LEFT + (R96 * np.sin(t96))[:, None] * FWD
    loop[:, 2] = Z96
    # pull the jagged neckline of the kameez itself onto that curve, so no ragged edge shows under the band
    Rt, Zt = Fb(th) @ cr, Fb(th) @ cz
    newQ = NB[None, :] + (Rt * np.cos(th))[:, None] * LEFT + (Rt * np.sin(th))[:, None] * FWD
    newQ[:, 2] = Zt
    P[m] = newQ
    # nothing of the kameez may stand above that seam (sim folds near the neck would poke out round the
    # band): flatten anything higher onto the seam height, then relax that strip locally
    d = P - NB; thA = np.arctan2(d @ FWD, d @ LEFT); rA = np.hypot(d @ LEFT, d @ FWD)
    near = (rA < Fb(thA) @ cr + 4 * CM) & (np.abs(P[:, 2] - NB[2]) < 10 * CM) & ~m
    zcap = Fb(thA) @ cz
    hi = near & (P[:, 2] > zcap - 0.2 * CM)
    P[hi, 2] = zcap[hi] - 0.2 * CM
    E_ = np.array([e.vertices[:] for e in km.data.edges])
    band = near & (P[:, 2] > zcap - 3 * CM)
    for _ in range(6):
        acc = np.zeros_like(P); deg = np.zeros(len(P))
        np.add.at(acc, E_[:, 0], P[E_[:, 1]]); np.add.at(acc, E_[:, 1], P[E_[:, 0]])
        np.add.at(deg, E_[:, 0], 1); np.add.at(deg, E_[:, 1], 1)
        avg = acc / np.maximum(deg, 1)[:, None]
        P[band] = 0.5 * P[band] + 0.5 * avg[band]
    log("neck_flatten", dict(raised=int(hi.sum()), relaxed=int(band.sum())))
    km.data.vertices.foreach_set("co", P.ravel()); km.data.update()
    cen = loop.mean(0)
    H = 3.0 * CM                                         # low band collar
    rings = []
    # mandarin band: bottom on the kameez neckline, top hugging the neck 5 mm off the skin
    ncN, crnN, FnN = NECK["nc"], NECK["crn"], NECK["Fn"]
    body_bvh = surface_bvh(BODY)
    dl = loop - ncN; thl = np.arctan2(dl @ FWD, dl @ LEFT); rl = np.hypot(dl @ LEFT, dl @ FWD)
    r_top = FnN(thl) @ crnN + 0.5 * CM
    zb = loop[:, 2]; zt = zb.mean() + 0.35 * (zb - zb.mean()) + H
    for k, t in enumerate(np.linspace(0, 1, 6)):
        e = t ** 0.6                                  # step in quickly, then stand up
        rad = rl + 0.35 * CM * (1 - t) + (r_top - rl) * e
        r = ncN[None, :] + (rad * np.cos(thl))[:, None] * LEFT + (rad * np.sin(thl))[:, None] * FWD
        r[:, 2] = zb - 0.6 * CM * (1 - t) + t * (zt - zb)
        # never inside the skin: the neck flares into the trapezius below neck_01, so measure the real
        # skin radius at this ring's own height and keep the band 6 mm outside it
        for i in range(len(r)):
            ctr_ = np.array([ncN[0], ncN[1], r[i, 2]])
            dirv = r[i] - ctr_; dirv[2] = 0; rr_ = np.linalg.norm(dirv); dirv /= max(rr_, 1e-9)
            hit = body_bvh.ray_cast(Vector(ctr_), Vector(dirv), 30 * CM)
            if hit[0] is not None:
                r_skin = np.linalg.norm((np.array(hit[0]) - ctr_)[:2])
                if rr_ < r_skin + 0.6 * CM:
                    r[i, :2] = ctr_[:2] + dirv[:2] * (r_skin + 0.6 * CM)
        rings.append(r)
    dd = loop - NB
    keep = ~(((dd @ FWD) > 0) & (np.abs(dd @ LEFT) < V_HALF * CM))   # the band ends at the top corners of the V
    # open strip (not closed) between the two front edges
    idx = np.where(keep)[0]
    start = (np.where(~keep)[0].max() + 1) % len(loop)
    order = [(start + i) % len(loop) for i in range(len(loop)) if keep[(start + i) % len(loop)]]
    V, F = [], []
    for r in rings:
        V.extend(r[order])
    n = len(order)
    for j in range(len(rings) - 1):
        for i in range(n - 1):
            F.append((j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i))
    # round the two front corners a little
    V = np.array(V)
    for j in range(len(rings)):
        for e in (0, n - 1):
            V[j * n + e, 2] -= (j / (len(rings) - 1)) ** 3 * 0.9 * CM
    return mesh_obj("collar", V, F)


def cut_v(km):
    """open the top of the front placket: a clean V (two straight bisects) from the collar down to zv."""
    NB = (bone("clavicle_l") + bone("clavicle_r")) / 2
    zf, zv = NECK["zf"], NECK["zv"]
    bm = bmesh.new(); bm.from_mesh(km.data)

    def inside_region(c):
        d = c - NB
        return d @ FWD > 0 and zv - 2 * CM < c[2] < zf + 6 * CM and abs(d @ LEFT) < (V_HALF + 4) * CM
    for s_ in (1, -1):
        faces = [f for f in bm.faces if inside_region(np.array(f.calc_center_median()))]
        geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
        dirv = s_ * V_HALF * CM * LEFT + (zf - zv) * UP
        nrm = np.cross(dirv, FWD); nrm /= np.linalg.norm(nrm)
        co = NB.copy(); co[2] = zv
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=Vector(co), plane_no=Vector(nrm))
    kill = []
    for f in bm.faces:
        c = np.array(f.calc_center_median()); d = c - NB
        hw = V_HALF * CM * (c[2] - zv) / (zf - zv)
        if inside_region(c) and c[2] > zv and abs(d @ LEFT) < hw:
            kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(km.data); bm.free(); km.data.update()
    log("v_cut", dict(faces_removed=len(kill), depth_cm=V_DEPTH, top_width_cm=2 * V_HALF))


def make_placket_buttons(km):
    """button stand on his right V edge (two undone pearl buttons), thin facing on the left edge,
    centre placket below the V with the done-up buttons."""
    bvh = surface_bvh(km)
    NB = (bone("clavicle_l") + bone("clavicle_r")) / 2
    zf, zv = NECK["zf"], NECK["zv"]
    hwz = lambda z: V_HALF * CM * max(0.0, (z - zv) / (zf - zv))
    at = lambda lat, z: np.array([NB[0], NB[1], z]) + LEFT * lat
    out = []
    zs = np.linspace(zf - 0.2 * CM, zv + 0.2 * CM, 20)
    st = strip_on_surface(bvh, [at(-(hwz(z) + 0.8 * CM), z) for z in zs], -FWD, LEFT * 1.6 * CM, "facing_r", 0.12)
    out.append(st)
    st = strip_on_surface(bvh, [at(hwz(z) + 0.45 * CM, z) for z in zs], -FWD, LEFT * 0.9 * CM, "facing_l", 0.12)
    out.append(st)
    plk = strip_on_surface(bvh, [at(0.0, z) for z in np.linspace(zv + 0.3 * CM, zv - 18 * CM, 30)], -FWD,
                           LEFT * 2.4 * CM, "placket", 0.12)
    spots = [(-(hwz(zv + d * CM) + 0.8 * CM), zv + d * CM) for d in (7.0, 3.0)]      # undone, on his right edge
    spots += [(0.0, zv - d * CM) for d in (1.5, 5.5, 9.5, 13.5)]                      # done up
    buttons = []
    for k, (lat, z) in enumerate(spots):
        o = at(lat, z) + FWD * 30 * CM
        hit = bvh.ray_cast(Vector(o), Vector(-FWD))
        if hit[0] is None:
            continue
        n_ = np.array(hit[1]); n_ = n_ * np.sign(n_ @ FWD)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.45 * CM,
                                             location=tuple(np.array(hit[0]) + n_ * 0.4 * CM))
        b = bpy.context.active_object; b.name = f"button_{k}"
        b.scale = (1, 1, 0.5)
        b.rotation_euler = Vector(n_).to_track_quat("Z", "Y").to_euler()
        buttons.append(b)
    return plk, buttons + [o for o in out if o]


def strip_on_surface(bvh, pts_line, view, width_vec, name, raise_cm=0.1):
    """thin raised strip following a polyline on the garment (ray cast along `view`)."""
    V = []
    for p in pts_line:
        for w in (-0.5, 0.5):
            o = p + width_vec * w - view * 40 * CM
            hit = bvh.ray_cast(Vector(o), Vector(view))
            if hit[0] is None:
                return None
            n_ = np.array(hit[1]); n_ = n_ * -np.sign(n_ @ view)
            V.append(np.array(hit[0]) + n_ * raise_cm * CM)
    F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts_line) - 1)]
    return mesh_obj(name, np.array(V), F)


def make_back_details(km):
    """yoke seam across the shoulder blades and a box pleat under it at the centre back."""
    bvh = surface_bvh(km)
    NB = (bone("clavicle_l") + bone("clavicle_r")) / 2
    zy = NB[2] - 13 * CM
    out = []
    line = [NB + LEFT * x * CM - FWD * 0 for x in np.linspace(-19, 19, 60)]
    line = [np.array([p[0], p[1], zy]) for p in line]
    out.append(strip_on_surface(bvh, line, FWD, UP * 0.5 * CM, "yoke"))
    for side in (-1, 1):
        line = [NB + LEFT * side * 2.2 * CM for _ in range(1)]
        line = [np.array([NB[0], NB[1], z]) + LEFT * side * 2.2 * CM for z in np.linspace(zy - 0.4 * CM, zy - 16 * CM, 30)]
        out.append(strip_on_surface(bvh, line, FWD, LEFT * 0.45 * CM, f"pleat_{'l' if side > 0 else 'r'}", 0.12))
    return [o for o in out if o]


def make_cuffs(km):
    P = co_of(km); bnd = boundary_mask(km); cuffs = []
    for s_ in ("l", "r"):
        E, Wr = bone(f"lowerarm_{s_}"), bone(f"hand_{s_}")
        ax = (Wr - E) / np.linalg.norm(Wr - E); Pc = E + SLEEVE * (Wr - E)
        t = (P - Pc) @ ax
        perp = P - Pc - t[:, None] * ax
        m = bnd & (np.abs(t) < 3 * CM) & (np.linalg.norm(perp, axis=1) < 14 * CM)
        if m.sum() < 8:
            continue
        Q = P[m]; cen = Q.mean(0)
        u = np.cross(ax, UP); u /= np.linalg.norm(u); v = np.cross(ax, u)
        ang = np.arctan2((Q - cen) @ v, (Q - cen) @ u)
        loop = resample_closed(Q[np.argsort(ang)], 64)
        rings = []
        W_, K = 5.5 * CM, 9
        for k in range(K):
            f = k / (K - 1)
            off = (0.3 + 0.15 * np.sin(np.pi * f)) * CM    # flat shirt cuff band
            r = loop - ax * (f * W_ - 0.4 * CM)
            rad = r - (cen - ax * (f * W_ - 0.4 * CM))
            rad -= (rad @ ax)[:, None] * ax
            r = r + off * rad / np.linalg.norm(rad, axis=1)[:, None]
            rings.append(r)
        V, F = loft(rings, cap=False)
        cuffs.append(mesh_obj(f"cuff_{s_}", V, F))
    return cuffs


# ---------------------------------------------------------------------------------------------
# cloth
def collider(ob, thick=0.35):
    m = ob.modifiers.new("Collision", "COLLISION")
    ob.collision.thickness_outer = thick * CM
    ob.collision.thickness_inner = 0.2 * CM
    ob.collision.cloth_friction = 8.0
    ob.collision.use_culling = False


def simulate(ob, pin=None, shrink=0.0, frames=45, mass=0.15, bend=0.6, self_col=False, stiff=15, shrink_group=None, shrink_max=0.0):
    sc = bpy.context.scene
    sc.gravity = (0, 0, -981.0 * CM)
    m = ob.modifiers.new("Cloth", "CLOTH")
    s = m.settings
    s.quality = 8
    s.mass = mass
    s.tension_stiffness = s.compression_stiffness = stiff
    s.shear_stiffness = 5
    s.bending_stiffness = bend
    s.air_damping = 2.0
    s.shrink_min = shrink
    if shrink_group:                                   # weight 0 -> shrink_min, weight 1 -> shrink_max
        s.vertex_group_shrink = shrink_group; s.shrink_max = shrink_max
    if pin:
        s.vertex_group_mass = pin
        s.pin_stiffness = 1.0
    cs = m.collision_settings
    cs.distance_min = 0.25 * CM
    cs.collision_quality = 4
    cs.use_self_collision = self_col
    cs.self_distance_min = 0.25 * CM
    m.point_cache.frame_start = 1
    m.point_cache.frame_end = frames
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
        if f % 10 == 0:
            print(f"[drape] {ob.name} frame {f}/{frames}", flush=True)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)


def export_obj(ob, path):
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    with open(path, "w") as f:
        for v in me.vertices:
            f.write("v %.5f %.5f %.5f\n" % tuple(v.co))
        for p in me.polygons:
            f.write("f " + " ".join(str(i + 1) for i in p.vertices) + "\n")


collider(BODY)
done = {}
if a.only in ("", "shalwar"):
    sh = make_shalwar()
    simulate(sh, pin="pin", shrink=-0.12, frames=a.frames, mass=0.12, bend=0.4, self_col=a.self_collide)
    smooth(sh, 1, 0.3)
    collider(sh, 0.3)
    export_obj(sh, os.path.join(a.out, "shalwar_sim.obj")); done["shalwar"] = sh
if a.only in ("", "kameez"):
    km = make_kameez(co_of(done["shalwar"]) if "shalwar" in done else None)
    sc = bpy.context.scene; sc.frame_set(1)
    simulate(km, pin="pin", shrink=0.0, frames=a.frames, mass=0.15, bend=4.0, self_col=a.self_collide, stiff=40)
    smooth(km, 1, 0.3)
    export_obj(km, os.path.join(a.out, "kameez_sim.obj")); done["kameez"] = km
    col = make_collar(km); cut_v(km); plk, btn = make_placket_buttons(km); cf = make_cuffs(km); bk = make_back_details(km)
    log("details", dict(collar=len(col.data.vertices), placket=bool(plk), buttons=len(btn), cuffs=len(cf), back=[o.name for o in bk]))

for o in list(bpy.context.scene.objects):
    if o.name in ("seat", "leg_l", "leg_r", "skirt", "inflated"):
        bpy.data.objects.remove(o)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.out, "drape.blend"))
json.dump(LOG, open(os.path.join(a.out, "drape_log.json"), "w"), indent=1, default=str)
print("[drape] saved", flush=True)
