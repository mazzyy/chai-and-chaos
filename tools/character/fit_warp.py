"""Warp the current MetaHuman head toward the hero photos (one fitting iteration).

Inputs in --run (written by tools/character/ue/mh_probe.py / mh_fit_iter.py):
  status.json                  camera basis (aim, fwd, left), ortho width, resolution
  render_front.rgba / _side    orthographic renders of the current MetaHuman
  track_render_front.json      MetaHuman face-contour curves on the front render
  track_photo_front.json       the same curves on the reference photo
  landmarks_*.json             MetaHuman sculpt landmarks (Unreal world space)
  face.npz                     head mesh dumped by blender_fbx_io.py (Blender world frame)
and --profile (build/character/profile.json from measure_profile.py).

Writes face_target.npy (Blender frame, same vertex order), report.json and overlay PNGs.
The warped head goes back to Unreal through ImportFromTemplate, which projects it onto the space
of valid MetaHuman faces, so this warp only has to be roughly right and smooth.
"""
import argparse, itertools, json, os, struct
import numpy as np
import cv2
from scipy.spatial import cKDTree
from scipy.interpolate import RBFInterpolator

ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--mesh", required=True, help="face npz from blender_fbx_io dump")
ap.add_argument("--landmarks", required=True)
ap.add_argument("--profile", required=True)
ap.add_argument("--photo", required=True, help="face sheet PNG (front half + profile half)")
ap.add_argument("--gain", type=float, default=1.0)
ap.add_argument("--eye-gap-target", type=float, default=4.6,
                help="target depth (cm) from the tracked outer eyelid-curve end to the nose tip. Derivation (round 2): "
                     "visible outer eye corner -> nose tip is 6.10 cm in the profile photo and 4.49 cm on the render; "
                     "half the gap is applied (part may be head yaw in the AI profile) = 5.30 cm; the tracked curve end "
                     "sits 0.69 cm in front of the visible corner on this topology -> 4.61 cm")
ap.add_argument("--out", required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

st = json.load(open(os.path.join(a.run, "status.json")))
RES, OW = st["res"], st["ortho_w"]
S = OW / RES                                   # cm per render pixel
aim, fwd, left = (np.array(st[k], float) for k in ("aim", "fwd", "left"))
UP = np.array([0, 0, 1.0])
R_front = -left                                # screen-right of the front camera (UE: right = (-D.y, D.x))
R_side = fwd                                   # screen-right of the side camera: the face points to +u


def load_rgba(p):
    b = open(p, "rb").read()
    w, h = struct.unpack("<II", b[:8])
    im = np.frombuffer(b[8:], np.uint8).reshape(h, w, 4)
    return cv2.cvtColor(im, cv2.COLOR_RGBA2BGR)


front_img = load_rgba(os.path.join(a.run, "render_front.rgba"))
side_img = load_rgba(os.path.join(a.run, "render_side.rgba"))

# --- mesh into Unreal world frame -------------------------------------------------------------
m = np.load(a.mesh)
Vb = m["verts"]
L = np.array(json.load(open(a.landmarks)), float)
best = None
for perm in itertools.permutations(range(3)):
    for signs in itertools.product((1, -1), repeat=3):
        for sc in (1.0, 100.0):
            Vt = Vb[:, perm] * np.array(signs) * sc
            d, _ = cKDTree(Vt).query(L)
            e = float(np.median(d))
            if best is None or e < best[0]:
                best = (e, perm, signs, sc)
err, perm, signs, sc = best
inv_perm = np.argsort(perm)
to_ue = lambda X: X[:, perm] * np.array(signs) * sc
to_bl = lambda X: (X / sc * np.array(signs))[:, inv_perm]
V = to_ue(Vb)
assert np.allclose(to_bl(V), Vb), "frame round trip broken"
print(f"mesh->UE frame: perm={perm} signs={signs} scale={sc} landmark median dist {err:.3f} cm")


def project(P, R):
    q = P - aim
    u = RES / 2 + q @ R / S
    v = RES / 2 - q @ UP / S
    return u, v


def visible(R, D):
    """Vertices visible from a camera with screen-right R looking along -D (D points at the camera)."""
    u, v = project(V, R)
    depth = (V - aim) @ D
    ui, vi = np.round(u).astype(int), np.round(v).astype(int)
    ok = (ui >= 0) & (ui < RES) & (vi >= 0) & (vi < RES)
    zb = np.full((RES, RES), -1e9)
    np.maximum.at(zb, (vi[ok], ui[ok]), depth[ok])
    # dilate the z-buffer a little so sparse splats still occlude
    zb = cv2.dilate(zb.astype(np.float32), np.ones((3, 3), np.uint8))
    vis = np.zeros(len(V), bool)
    vis[ok] = depth[ok] >= zb[vi[ok], ui[ok]] - 0.4
    return u, v, vis


# --- front: curve correspondences --------------------------------------------------------------
tr = json.load(open(os.path.join(a.run, "track_render_front.json")))
tp = json.load(open(os.path.join(a.run, "track_photo_front.json")))
assert tr["ok"] and tp["ok"], "tracking failed"
names = sorted(set(tr["curves"]) & set(tp["curves"]))
P_r, P_p, P_name = [], [], []
for n in names:
    r, p = np.array(tr["curves"][n]), np.array(tp["curves"][n])
    if len(r) != len(p) or len(r) == 0:
        continue
    P_r.append(r); P_p.append(p); P_name += [n] * len(r)
P_r, P_p = np.vstack(P_r), np.vstack(P_p)


def umeyama(src, dst):
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    U, Sg, Vt = np.linalg.svd(xd.T @ xs / len(src))
    D = np.eye(2); D[1, 1] = np.sign(np.linalg.det(U @ Vt))
    Rm = U @ D @ Vt
    s = np.trace(np.diag(Sg) @ D) / (xs ** 2).sum() * len(src)
    t = mu_d - s * Rm @ mu_s
    return s, Rm, t


s_pr, R_pr, t_pr = umeyama(P_p, P_r)          # photo px -> render px
ang = float(np.degrees(np.arctan2(R_pr[1, 0], R_pr[0, 0])))
P_pa = (s_pr * (R_pr @ P_p.T)).T + t_pr
res_front = P_pa - P_r
print(f"front curves: {len(names)} curves, {len(P_r)} points; photo->render scale {s_pr:.3f}; "
      f"mean residual {np.linalg.norm(res_front, axis=1).mean():.2f} px ({np.linalg.norm(res_front, axis=1).mean() * S * 10:.2f} mm)")

uF, vF, visF = visible(R_front, fwd)
idx_vis = np.where(visF)[0]
kd = cKDTree(np.c_[uF[idx_vis], vF[idx_vis]])
d2, j = kd.query(P_r)
ctrl_front = idx_vis[j]
good = d2 < 3.0
disp_front = a.gain * (res_front[:, :1] * S * R_front + (-res_front[:, 1:2]) * S * UP)

# --- side: profile line, measured on the mesh itself ---------------------------------------
# For each photo row in the fit zone: world height z (through the front alignment), the mesh's frontmost
# point near the midline at that height, and the photo's profile edge converted to the same units.
prof = json.load(open(a.profile))
edge_p = np.array(prof["edge"], float)                # photo: x per row, face points to -x
key = prof["key"]
z_of_row = lambda yp: aim[2] + (RES / 2 - (s_pr * yp + t_pr[1])) * S
lat = (V - aim) @ R_front
fw = (V - aim) @ fwd
y0, y1 = key["nasion"][1] - 60, key["chin"][1] + 12
skip0, skip1 = key["subnasale"][1] - 4, key["mentolabial"][1] - 18     # moustache band
TRI = m["tris"]


def slice_front(Vx, latx, fwx, z):
    """Frontmost point of the mesh surface on the horizontal plane at height z, near the midline:
    exact triangle/plane intersection (the forehead is too sparsely tessellated for a vertex slice).
    Returns (forward depth, nearest vertex) or None."""
    zt = Vx[TRI, 2]
    hit = (zt.min(1) <= z) & (zt.max(1) >= z) & (np.abs(latx[TRI]).min(1) < 4.0)
    if not hit.any():
        return None
    best = (-1e9, -1)
    for a_, b_ in ((0, 1), (1, 2), (2, 0)):
        ia, ib = TRI[hit, a_], TRI[hit, b_]
        za, zb = Vx[ia, 2], Vx[ib, 2]
        ok = (np.minimum(za, zb) <= z) & (np.maximum(za, zb) >= z) & (za != zb)
        t = (z - za[ok]) / (zb[ok] - za[ok])
        f = fwx[ia[ok]] + t * (fwx[ib[ok]] - fwx[ia[ok]])
        l = latx[ia[ok]] + t * (latx[ib[ok]] - latx[ia[ok]])
        f = np.where(np.abs(l) < 4.0, f, -1e9)
        if len(f) and f.max() > best[0]:
            j = np.argmax(f); best = (f[j], ia[ok][j] if t[j] < 0.5 else ib[ok][j])
    return best if best[1] >= 0 else None


zone, f_mesh, k_mesh, f_photo = [], [], [], []
for y in range(int(y0), int(y1)):
    if skip0 <= y <= skip1 or edge_p[y] < 0:
        continue
    z = z_of_row(y)
    sl = slice_front(V, lat, fw, z)
    if sl is None:
        continue
    zone.append(y); f_mesh.append(sl[0]); k_mesh.append(sl[1])
    f_photo.append(-edge_p[y] * s_pr * S)             # photo faces -x: forward = -x
zone, f_mesh, k_mesh, f_photo = map(np.array, (zone, f_mesh, k_mesh, f_photo))
off = np.median(f_mesh - f_photo)
keep_rows = np.abs(f_photo + off - f_mesh) < 1.5          # >15 mm = a bad row (hair, collar), not anatomy
zone, f_mesh, k_mesh, f_photo = zone[keep_rows], f_mesh[keep_rows], k_mesh[keep_rows], f_photo[keep_rows]
off = np.median(f_mesh - f_photo)
res_side = f_photo + off - f_mesh                     # cm, + means the photo sticks out further
print(f"profile: {len(zone)} rows, mean |residual| {np.abs(res_side).mean() * 10:.2f} mm, max {np.abs(res_side).max() * 10:.1f} mm")
ctrl_side = k_mesh
disp_side = a.gain * res_side
vri = np.round(RES / 2 - (np.array([z_of_row(y) for y in zone]) - aim[2]) / S).astype(int)
edge_r = None

# --- front: lower-face outline (jaw width) ------------------------------------------------------
pf = cv2.imread(a.photo); pf = pf[:, : pf.shape[1] // 2]
# skin mask (hair hangs beside the jaw, so a background mask would measure the hair)
hsv = cv2.cvtColor(pf, cv2.COLOR_BGR2HSV)
pmask = ((hsv[..., 0] <= 25) & (hsv[..., 1] >= 45) & (hsv[..., 2] >= 70)).astype(np.uint8)
pmask = cv2.morphologyEx(pmask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
pmask = cv2.morphologyEx(pmask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
cv2.imwrite(os.path.join(a.out, "photo_skin_mask.png"), pmask * 255)
mouth_rows = [p[1] for n, c in tp["curves"].items() if "lip" in n for p in c]
jy0, jy1 = int(max(mouth_rows)) + 5, int(key["chin"][1]) - 22        # below the lips, above the chin tip
ctrl_jaw, disp_jaw, jaw_dbg = [], [], []
mid_p = np.mean([p[0] for n, c in tp["curves"].items() if "lip" in n for p in c])
for y in range(jy0, jy1, 3):
    xs = np.where(pmask[y])[0]
    if len(xs) < 10:
        continue
    # contiguous run around the face centre
    runs_, start_ = [], xs[0]
    for i in range(1, len(xs)):
        if xs[i] != xs[i - 1] + 1:
            runs_.append((start_, xs[i - 1])); start_ = xs[i]
    runs_.append((start_, xs[-1]))
    run = next((r for r in runs_ if r[0] <= mid_p <= r[1]), None)
    if run is None:
        continue
    z = z_of_row(y)
    band = np.where((np.abs(V[:, 2] - z) < 0.6 * S + 0.05) & (fw > -3.0))[0]   # front silhouette (jaw sides sit ~ear depth)
    if len(band) < 4:
        continue
    # photo edges -> render px -> lateral cm (through the similarity, ignoring the tiny rotation).
    # Fit the width only, symmetric about the mesh midline: a sideways shift of the photo outline is
    # head yaw / mask noise, not anatomy.
    lp, rp = (((s_pr * px + t_pr[0]) - RES / 2) * S for px in run)
    half = (rp - lp) / 2
    for side_, px in ((-1, run[0]), (1, run[1])):
        lat_t = side_ * half
        kk = band[np.argmin(lat[band])] if side_ < 0 else band[np.argmax(lat[band])]
        ctrl_jaw.append(kk); disp_jaw.append(a.gain * (lat_t - lat[kk]))
        jaw_dbg.append((side_, y, s_pr * px + t_pr[0], s_pr * y + t_pr[1], lat_t, lat[kk]))
ctrl_jaw, disp_jaw = np.array(ctrl_jaw, int), np.array(disp_jaw)
print(f"jaw outline: {len(ctrl_jaw)} edge points, mean |residual| {np.abs(disp_jaw).mean() * 10 if len(disp_jaw) else 0:.2f} mm")

# --- RBF warp ---------------------------------------------------------------------------------
depth_f = (V - aim) @ fwd
back = np.where((depth_f < -4.0) | ((V - aim) @ UP < -14.0))[0]
rng = np.random.default_rng(0)
anchors = rng.choice(back, size=min(400, len(back)), replace=False)


def rbf(ctrl, vals):
    pts = np.vstack([V[ctrl], V[anchors]])
    y = np.concatenate([vals, np.zeros(len(anchors))])
    # merge duplicate control vertices (average)
    uniq, inv = np.unique(np.vstack([ctrl[:, None], anchors[:, None]])[:, 0], return_inverse=True)
    yy = np.bincount(inv, weights=y) / np.bincount(inv)
    return RBFInterpolator(V[uniq], yy, kernel="thin_plate_spline", smoothing=1e-3, degree=1)(V)


cf = ctrl_front[good]
dR = rbf(np.r_[cf, ctrl_jaw], np.r_[(disp_front[good] @ R_front), disp_jaw])
dU = rbf(cf, (disp_front[good] @ UP))
# Forward warp from the profile. The profile only measures the midline, so build it as a function of
# height (smoothed midline residual, linear across the moustache gap), faded with distance from the
# midline (sigma 4.5 cm: brow / chin / nose width) and with depth (the back of the head stays put).
dF = np.zeros(len(V))
if len(ctrl_side):
    zc = np.array([z_of_row(y) for y in zone])          # slice heights (exact, not the nearest vertex)
    o = np.argsort(zc); zc, rc = zc[o], disp_side[o]
    rs = np.array([np.average(rc, weights=np.exp(-0.5 * ((zc - z0) / 0.2) ** 2)) for z0 in zc])
    f_z = np.interp(V[:, 2], zc, rs)
    f_z *= np.clip(1 - (V[:, 2] - zc.max()) / 3.0, 0, 1) * np.clip(1 - (zc.min() - V[:, 2]) / 3.0, 0, 1)
    # broad part (forehead slope, chin set-back: low-pass over 1.5 cm of height) spreads across the face;
    # fine part (nose, lip and brow shapes) stays near the midline, or the nose profile is stamped onto the cheeks
    zs = np.linspace(V[:, 2].min(), V[:, 2].max(), 600)
    fz_s = np.interp(zs, zc, rs) * np.clip(1 - (zs - zc.max()) / 3.0, 0, 1) * np.clip(1 - (zc.min() - zs) / 3.0, 0, 1)
    k = np.exp(-0.5 * ((zs[:, None] - zs[None, :]) / 1.5) ** 2); k /= k.sum(1, keepdims=True)
    f_broad = np.interp(V[:, 2], zs, k @ fz_s)
    f_fine = f_z - f_broad
    w_dep = np.clip((fw - 2.0) / 3.0, 0, 1)
    dF = (f_broad * np.exp(-0.5 * (lat / 4.5) ** 2) + f_fine * np.exp(-0.5 * (lat / 1.6) ** 2)) * w_dep
# Eye depth: the profile line cannot see how far the eyes sit behind the nose. Compare the outer eye
# corner -> nose tip depth (photo profile vs this mesh) and push both eye regions back (or forward) by a
# share of the gap, with the nose bridge on the midline held still.
tip = np.argmax(np.where(np.abs(lat) < 1.0, fw, -1e9))
P_nm = np.array(P_name)
eye_rep = {}
d_eye = np.zeros(len(V))
for side in ("l", "r"):
    mk = np.isin(P_nm, [f"crv_eyelid_upper_{side}", f"crv_eyelid_lower_{side}"]) & good
    if mk.sum() < 6:
        continue
    cv_ = ctrl_front[mk]
    canth = cv_[np.argmax(np.abs(lat[cv_]))]
    mesh_gap = fw[tip] - fw[canth]
    photo_gap = a.eye_gap_target
    delta = photo_gap - mesh_gap                                # + = eyes go further back
    centre = V[cv_].mean(0)
    w = np.exp(-0.5 * (np.linalg.norm(V - centre, axis=1) / 1.8) ** 2) * (1 - np.exp(-0.5 * (lat / 1.0) ** 2))
    d_eye -= delta * w
    eye_rep[side] = dict(mesh_gap_cm=float(mesh_gap), target_gap_cm=float(photo_gap), applied_cm=float(delta))
print("eye depth (outer corner -> nose tip):", {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in eye_rep.items()})
dF = dF + d_eye
D = dR[:, None] * R_front + dU[:, None] * UP + dF[:, None] * fwd
Vn = V + D
np.save(os.path.join(a.out, "face_target.npy"), to_bl(Vn))
# self-check: re-measure the warped head (profile frontmost per row, jaw half-widths)
fwn, latn = (Vn - aim) @ fwd, (Vn - aim) @ R_front
chk = []
for y, fp in zip(zone, f_photo):
    z = z_of_row(y)
    sl = slice_front(Vn, latn, fwn, z)
    if sl is not None: chk.append(fp + off - sl[0])
chk = np.array(chk); n_bad = int((np.abs(chk) > 3).sum()); chk = chk[np.abs(chk) <= 3]   # >3 cm: row hit an empty slice
print(f"after warp: profile mean |res| {np.abs(chk).mean() * 10:.2f} mm (was {np.abs(res_side).mean() * 10:.2f}), "
      f"max {np.abs(chk).max() * 10:.1f} mm ({n_bad} empty rows); jaw width change {np.mean(np.abs(latn[ctrl_jaw]) - np.abs(lat[ctrl_jaw])) * 10:+.1f} mm/side")

rep = dict(frame=dict(perm=perm, signs=signs, scale=sc, landmark_err_cm=err),
           front=dict(curves=names, n_points=int(len(P_r)), n_ctrl=int(good.sum()), photo_to_render_scale=s_pr, rot_deg=ang,
                      mean_res_px=float(np.linalg.norm(res_front, axis=1).mean()),
                      per_curve_px={n: float(np.linalg.norm(res_front[np.array(P_name) == n], axis=1).mean()) for n in names}),
           side=dict(rows=int(len(zone)), n_ctrl=int(len(ctrl_side)), mean_res_mm=float(np.abs(res_side).mean() * 10),
                     max_res_mm=float(np.abs(res_side).max() * 10), depth_offset_cm=float(off)),
           jaw=dict(n=int(len(ctrl_jaw)), mean_res_mm=float(np.abs(disp_jaw).mean() * 10) if len(disp_jaw) else 0.0),
           eye_depth=eye_rep, max_disp_cm=float(np.linalg.norm(D, axis=1).max()), mean_disp_cm=float(np.linalg.norm(D, axis=1).mean()))
json.dump(rep, open(os.path.join(a.out, "report.json"), "w"), indent=1, default=float)

# --- overlays ---------------------------------------------------------------------------------
ov = front_img.copy()
for (x, y) in P_r: cv2.circle(ov, (int(x), int(y)), 2, (0, 0, 255), -1)        # render curves: red
for (x, y) in P_pa: cv2.circle(ov, (int(x), int(y)), 2, (0, 255, 0), -1)       # photo curves: green
for side_, y, u_p, v_p, lt, lm in jaw_dbg:
    cv2.circle(ov, (int(u_p), int(v_p)), 4, (0, 255, 255), -1)                   # photo jaw edge: yellow
    cv2.circle(ov, (int(RES / 2 + lm / S), int(v_p)), 4, (255, 0, 255), -1)      # mesh extreme: magenta
cv2.imwrite(os.path.join(a.out, "overlay_front.png"), ov)
for r in jaw_dbg: print("jaw", r[0], r[1], f"photo {r[4]:+.2f} mesh {r[5]:+.2f} cm")
ov = np.full((RES, RES, 3), 255, np.uint8)
for yv, fm, fp in zip(vri, f_mesh, f_photo + off):
    cv2.circle(ov, (int(RES / 2 + fm / S), int(yv)), 2, (0, 0, 255), -1)     # MetaHuman: red
    cv2.circle(ov, (int(RES / 2 + fp / S), int(yv)), 2, (0, 160, 0), -1)     # photo: green
cv2.imwrite(os.path.join(a.out, "overlay_side.png"), ov)
print(json.dumps({k: rep[k] for k in ("max_disp_cm", "mean_disp_cm")}))
order = np.argsort(-np.abs(res_side))[:8]
print("largest profile residuals (photo row, mm):", [(int(zone[i]), round(float(res_side[i]) * 10, 1)) for i in order])
dn = np.linalg.norm(D, axis=1); top = np.argmax(dn)
print(f"max displacement at up {((V[top] - aim) @ UP):+.1f} cm, fwd {fw[top]:+.1f} cm, lat {lat[top]:+.1f} cm")
for b0 in range(int(zone.min()), int(zone.max()) + 1, 25):
    mk = (zone >= b0) & (zone < b0 + 25)
    if mk.any(): print(f"rows {b0}-{b0+24}: mean res {res_side[mk].mean() * 10:+.1f} mm (n={mk.sum()})")
print(f"  components there: lat {dR[top]:+.2f} up {dU[top]:+.2f} fwd {dF[top]:+.2f} cm")
for nm, comp in (("lat", dR), ("up", dU), ("fwd", dF)):
    t = np.argmax(np.abs(comp)); print(f"  max |{nm}| {comp[t]:+.2f} cm at up {(V[t]-aim)@UP:+.1f} fwd {fw[t]:+.1f} lat {lat[t]:+.1f}")
