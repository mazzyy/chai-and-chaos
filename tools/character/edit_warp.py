"""Reshape the hero head towards hand-edited images of its own render (the user's paint-overs).

The user takes one of our renders (bald head, front + side), fixes it in an image editor and sends it back.
Because the edit is a picture of *our* head from *our* cameras, after a 2D alignment every pixel row maps
straight to a world height and every column to a world lateral/forward distance. So the change can be read
off as silhouette and landmark differences in centimetres, then applied to the head mesh:

  dome     front half-widths + top and side back/top/forehead edges above the brows (rasterised mesh
           silhouette vs edit silhouette), as a vertical stretch then per-row lateral scale / depth shift
  profile  side front edge from under the nose to below the chin (edit edge minus render edge, moustache
           rows skipped), applied forward near the midline
  lips     lower/upper lip border heights and chin height from MediaPipe landmarks (render vs edit)

Inputs (all in render pixels of the run that made the source renders):
  --run       dir with status.json (camera), landmarks_initial.json, face.npz (current head)
  --src-front / --src-side   the source renders the user edited (.rgba)
  --edit-front / --edit-side the edits aligned into that frame (.png, from align step: see edit_align.py)
  --mp-src / --mp-edit       MediaPipe landmarks of source render and aligned edit (front, .npy, px)
Writes <out>/face_target.npy (Blender frame), report.json and overlay PNGs.
"""
import argparse, json, os, struct, itertools
import numpy as np, cv2
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d

ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--mesh", required=True)
ap.add_argument("--landmarks", required=True)
ap.add_argument("--src-front", required=True); ap.add_argument("--src-side", required=True)
ap.add_argument("--edit-front", required=True); ap.add_argument("--edit-side", required=True)
ap.add_argument("--mp-src", required=True); ap.add_argument("--mp-edit", required=True)
ap.add_argument("--gain", type=float, default=1.0)
ap.add_argument("--out", required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

st = json.load(open(os.path.join(a.run, "status.json")))
RES, OW = st["res"], st["ortho_w"]
S = OW / RES
aim, fwd, left = (np.array(st[k], float) for k in ("aim", "fwd", "left"))
UP = np.array([0, 0, 1.0])
R_front, R_side = -left, fwd


def load_rgba(p):
    b = open(p, "rb").read(); w, h = struct.unpack("<II", b[:8])
    return cv2.cvtColor(np.frombuffer(b[8:], np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)


def bg_mask(im):
    """Head/body mask: everything that is not the teal sky background (and not the black padding)."""
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV).astype(int)
    m = ~((hsv[..., 0] > 60) & (hsv[..., 0] < 120)) & (im.sum(2) > 30)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, l, stt, _ = cv2.connectedComponentsWithStats(m)
    return l == 1 + np.argmax(stt[1:, 4])


# --- mesh into Unreal frame (same search as fit_warp) ---------------------------------------
m = np.load(a.mesh)
Vb, TRI = m["verts"], m["tris"]
L = np.array(json.load(open(a.landmarks)), float)
best = None
for perm in itertools.permutations(range(3)):
    for signs in itertools.product((1, -1), repeat=3):
        for sc in (1.0, 100.0):
            d, _ = cKDTree(Vb[:, perm] * np.array(signs) * sc).query(L)
            if best is None or np.median(d) < best[0]:
                best = (float(np.median(d)), perm, signs, sc)
err, perm, signs, sc = best
inv_perm = np.argsort(perm)
to_ue = lambda X: X[:, perm] * np.array(signs) * sc
to_bl = lambda X: (X / sc * np.array(signs))[:, inv_perm]
V0 = to_ue(Vb)
print(f"mesh->UE: perm={perm} signs={signs} scale={sc} landmark median {err:.3f} cm")

row_of_z = lambda z: RES / 2 - (z - aim[2]) / S
z_of_row = lambda r: aim[2] + (RES / 2 - r) * S


def raster(V, R):
    q = V - aim
    u = RES / 2 + q @ R / S; v = RES / 2 - q @ UP / S
    P = np.stack([u, v], 1)[TRI]
    img = np.zeros((RES, RES), np.uint8)
    Pi = np.round(P * 4).astype(np.int32)
    for p in Pi:                                  # one by one: fillPoly on a list uses even-odd filling
        cv2.fillConvexPoly(img, p, 1, shift=2)
    return img.astype(bool)


def edges(mask, rows):
    lo, hi = np.full(len(rows), np.nan), np.full(len(rows), np.nan)
    for i, r in enumerate(rows):
        x = np.where(mask[int(r)])[0]
        if len(x):
            lo[i], hi[i] = x.min(), x.max()
    return lo, hi


src_f, src_s = load_rgba(a.src_front), load_rgba(a.src_side)
ed_f, ed_s = cv2.imread(a.edit_front), cv2.imread(a.edit_side)
Ms_f, Ms_s, Me_f, Me_s = bg_mask(src_f), bg_mask(src_s), bg_mask(ed_f), bg_mask(ed_s)
A = np.load(a.mp_src)[:, :2]
B = np.load(a.mp_edit)[:, :2]          # already in the render frame (aligned)

# sanity: the mesh raster must sit on the source render silhouette at cheek level (no hair there)
mf0, ms0 = raster(V0, R_front), raster(V0, R_side)
rows_chk = np.arange(int(A[234, 1]) - 30, int(A[234, 1]) + 30)
l1, h1 = edges(mf0, rows_chk); l2, h2 = edges(Ms_f, rows_chk)
chk = float(np.nanmean(np.abs(np.r_[l1 - l2, h1 - h2])))
print(f"mesh vs source-render front silhouette at cheek rows: {chk:.2f} px ({chk * S * 10:.2f} mm)")
assert chk < 4, "mesh and render frames disagree: wrong run/status for these renders?"

V = V0.copy()
lat = lambda X: (X - aim) @ R_front
fw = lambda X: (X - aim) @ fwd
report = {"frame_check_px": chk}

# ================= dome ==================
brow_row = (A[105, 1] + A[334, 1]) / 2           # MediaPipe brow tops in the render
zb = z_of_row(brow_row) + 0.3                    # dome starts just above the brows
FADE = 1.2                                       # cm below zb where the dome change fades out
top_mesh = min(np.where(mf0.any(1))[0].min(), np.where(ms0.any(1))[0].min())
top_edit = min(np.where(Me_f.any(1))[0].min(), np.where(Me_s.any(1))[0].min())
d_top = (top_mesh - top_edit) * S * a.gain       # cm, positive = taller
z_top = z_of_row(top_mesh)
w_up = np.clip((V[:, 2] - zb) / (z_top - zb), 0, 1) ** 1.5
V[:, 2] += d_top * w_up
report["dome_top_cm"] = d_top
print(f"dome: brows at row {brow_row:.0f}, top raised {d_top * 10:.1f} mm")

mf1, ms1 = raster(V, R_front), raster(V, R_side)
z_top1 = z_of_row(np.where(mf1.any(1))[0].min())
rows = np.arange(int(np.ceil(row_of_z(z_top1))) + 3, int(row_of_z(zb - FADE)))
mL, mR = edges(mf1, rows); eL, eR = edges(Me_f, rows)
sB, sF = edges(ms1, rows); tB, tF = edges(Me_s, rows)        # side: low u = back of head, high u = face
cen_f = (mL + mR) / 2
kL = (cen_f - eL) / np.maximum(cen_f - mL, 1)                # lateral scale per row, each side
kR = (eR - cen_f) / np.maximum(mR - cen_f, 1)
cen_s = (sB + sF) / 2
dB = (tB - sB) * S                                           # cm along +fwd (negative = further back)
dF = (tF - sF) * S
sm = lambda x: gaussian_filter1d(np.nan_to_num(x, nan=np.nanmedian(x)), 6)
kL, kR, dB, dF = sm(kL), sm(kR), sm(dB), sm(dF)
dF = np.clip(dF, -0.4, 0.4)
zr = z_of_row(rows)                                          # descending heights
w_row = np.clip((zr - (zb - FADE)) / FADE, 0, 1)
w_row = w_row * w_row * (3 - 2 * w_row)
gain = a.gain
interp = lambda arr, z: np.interp(-z, -zr, arr)              # zr is descending
zone = V[:, 2] > zb - FADE
z = V[zone, 2]
w = np.interp(-z, -zr, w_row)
cu = interp(cen_f, z); cs = interp(cen_s, z)
lv = lat(V[zone]); fv = fw(V[zone])
c_lat = (cu - RES / 2) * S; c_fw = (cs - RES / 2) * S
k = np.where(lv < c_lat, interp(kL, z), interp(kR, z))
d_lat = (k - 1) * (lv - c_lat) * w * gain
back_ext = (interp(sB, z) - RES / 2) * S; front_ext = (interp(sF, z) - RES / 2) * S
wb = np.clip((c_fw - fv) / np.maximum(c_fw - back_ext, 1e-3), 0, 1)
wf = np.clip((fv - c_fw) / np.maximum(front_ext - c_fw, 1e-3), 0, 1)
d_fw = (interp(dB, z) * wb + interp(dF, z) * wf) * w * gain
V[zone] += np.outer(d_lat, R_front) + np.outer(d_fw, fwd)
report["dome"] = {"lat_scale_range": [float(min(kL.min(), kR.min())), float(max(kL.max(), kR.max()))],
                  "back_shift_mm": [float(dB.min() * 10), float(dB.max() * 10)],
                  "forehead_shift_mm": [float(dF.min() * 10), float(dF.max() * 10)]}
print("dome:", report["dome"])

# ---- back of the skull below the dome (occiput): the edit is fuller here too; ease it out over OCC cm
OCC = 4.5
ms_d = raster(V, R_side)
rows2 = np.arange(int(row_of_z(zb + 1.0)), int(row_of_z(zb - OCC)))
sB2, sF2 = edges(ms_d, rows2); tB2, _ = edges(Me_s, rows2)
dB2 = gaussian_filter1d(np.nan_to_num((tB2 - sB2) * S), 6)
zr2 = z_of_row(rows2)
t2 = np.clip((zr2 - (zb - OCC)) / (OCC + 1.0), 0, 1)
w2 = t2 * t2 * (3 - 2 * t2)
# the dome pass already moved rows above zb; here only the residual is applied, so measure after it
zone = (V[:, 2] < zb + 1.0) & (V[:, 2] > zb - OCC)
z = V[zone, 2]; fv = fw(V[zone])
cs2 = np.interp(-z, -zr2, (sB2 + sF2) / 2); c_fw2 = (cs2 - RES / 2) * S
back2 = (np.interp(-z, -zr2, sB2) - RES / 2) * S
wb2 = np.clip((c_fw2 - fv) / np.maximum(c_fw2 - back2, 1e-3), 0, 1) ** 1.5
V[zone] += np.outer(np.interp(-z, -zr2, dB2 * w2) * wb2 * gain, fwd)
report["occiput_shift_mm"] = [float((dB2 * w2).min() * 10), float((dB2 * w2).max() * 10)]
print("occiput:", report["occiput_shift_mm"])

# ================= lower-face profile (side) ==================
nose_row = A[2, 1]            # subnasale (front MediaPipe row = same world height in the side view)
chin_row = A[152, 1]
prow = np.arange(int(nose_row) + 4, int(chin_row) - 4)
_, s_src = edges(Ms_s, prow); _, s_ed = edges(Me_s, prow); _, s_mesh = edges(ms1, prow)
# The render's own silhouette is unreliable at the profile (the sky rim light tints the skin edge teal, so the
# mask cuts ~3 mm inside the chin); the rasterised mesh is exact. Rows where the render's moustache sticks out
# past the skin are hair in the edit too: skip them (plus a margin).
hair = (s_src - s_mesh) > 3
hair = np.convolve(hair.astype(float), np.ones(9), "same") > 0
d_prof = (s_ed - s_mesh) * S
np.set_printoptions(precision=1, suppress=True, linewidth=200)
print("profile rows", prow[0], "..", prow[-1], "(nose", int(nose_row), "mouth", int((A[13, 1] + A[14, 1]) / 2), "chin", int(chin_row), ")")
print("edit-src (mm) every 5 rows:", (d_prof * 10)[::5]); print("hair rows:", prow[hair][::2])
d_prof[hair | np.isnan(d_prof)] = np.nan
okp = ~np.isnan(d_prof)
d_prof = np.interp(prow, prow[okp], d_prof[okp]) if okp.sum() > 5 else np.zeros(len(prow))
d_prof = np.clip(gaussian_filter1d(d_prof, 3), -0.7, 0.7)
pz = z_of_row(prow)
taper = np.ones(len(prow)); n = 8
taper[:n] = np.linspace(0, 1, n); taper[-n:] = np.linspace(1, 0, n)
d_prof *= taper
zone = (V[:, 2] < pz.max()) & (V[:, 2] > pz.min())
lv, fv = lat(V[zone]), fw(V[zone])
dz = np.interp(-V[zone, 2], -pz, d_prof)
sig = np.interp(-V[zone, 2], -pz, np.linspace(2.2, 3.2, len(prow)))
w_dep = np.clip((fv - 2) / 3, 0, 1)
V[zone] += np.outer(dz * np.exp(-0.5 * (lv / sig) ** 2) * w_dep * gain, fwd)
report["profile_mm"] = {"rows": [int(prow[0]), int(prow[-1])], "hair_rows": int(hair.sum()),
                        "min": float(d_prof.min() * 10), "max": float(d_prof.max() * 10)}
print("profile:", report["profile_mm"])

# ================= lips / chin heights (front landmarks) ==================
mouth = (A[13, 1] + A[14, 1]) / 2
z_m = z_of_row(mouth)
z_lb, z_ub, z_ch, z_sn = z_of_row(A[17, 1]), z_of_row(A[0, 1]), z_of_row(A[152, 1]), z_of_row(A[2, 1])
d_lb = -(B[17, 1] - A[17, 1]) * S * gain                    # cm, negative = lower border moves down
d_ub = -(B[0, 1] - A[0, 1]) * S * gain
d_ch = -(B[152, 1] - A[152, 1]) * S * gain
mw = abs(A[291, 0] - A[61, 0]) * S / 2                       # half mouth width, cm


def lip_dz(z):
    out = np.zeros_like(z)
    a1 = (z <= z_m) & (z >= z_lb)
    out[a1] = d_lb * (z_m - z[a1]) / (z_m - z_lb)
    a2 = (z < z_lb) & (z >= z_ch)
    out[a2] = d_lb + (d_ch - d_lb) * (z_lb - z[a2]) / (z_lb - z_ch)
    a3 = z < z_ch
    out[a3] = d_ch * np.exp(-0.5 * ((z_ch - z[a3]) / 0.8) ** 2)
    b1 = (z > z_m) & (z <= z_ub)
    out[b1] = d_ub * (z[b1] - z_m) / (z_ub - z_m)
    b2 = (z > z_ub) & (z < z_sn)
    out[b2] = d_ub * (z_sn - z[b2]) / (z_sn - z_ub)
    return out


zone = (V[:, 2] < z_sn) & (V[:, 2] > z_ch - 2.5)
lv, fv = lat(V[zone]), fw(V[zone])
wl = np.exp(-0.5 * (lv / (mw * 1.15)) ** 2) * np.clip((fv - 1) / 3, 0, 1)
V[zone, 2] += lip_dz(V[zone, 2]) * wl
report["lips_mm"] = {"lower_border": d_lb * 10, "upper_border": d_ub * 10, "chin": d_ch * 10}
print("lips/chin height change (mm):", report["lips_mm"])

# ================= self-check ==================
mf2, ms2 = raster(V, R_front), raster(V, R_side)
def sil_err(mm, me, r0, r1, side):
    rr = np.arange(r0, r1)
    a_lo, a_hi = edges(mm, rr); b_lo, b_hi = edges(me, rr)
    e = np.abs(np.r_[a_lo - b_lo, a_hi - b_hi]) if side == "both" else np.abs(a_lo - b_lo)
    return float(np.nanmean(e) * S * 10)
dome_r1 = int(row_of_z(zb))
dome_r0 = int(min(np.where(Me_f.any(1))[0].min(), np.where(Me_s.any(1))[0].min())) + 3
report["check_mm"] = {
    "dome_front_before": sil_err(mf0, Me_f, dome_r0, dome_r1, "both"), "dome_front_after": sil_err(mf2, Me_f, dome_r0, dome_r1, "both"),
    "dome_back_before": sil_err(ms0, Me_s, dome_r0, dome_r1, "back"), "dome_back_after": sil_err(ms2, Me_s, dome_r0, dome_r1, "back"),
    "top_rows_before": int(top_mesh - top_edit), "top_rows_after": int(min(np.where(mf2.any(1))[0].min(), np.where(ms2.any(1))[0].min()) - top_edit)}
_, s_after = edges(ms2, prow); _, s_before = edges(ms0, prow)
okr = ~hair
report["check_mm"]["profile_before"] = float(np.nanmean(np.abs((s_before - s_ed)[okr])) * S * 10) if okr.any() else None
report["check_mm"]["profile_after"] = float(np.nanmean(np.abs((s_after - s_ed)[okr])) * S * 10) if okr.any() else None
print("self-check (mm):", report["check_mm"])
disp = np.linalg.norm(V - V0, axis=1)
report["max_disp_mm"] = float(disp.max() * 10)
print(f"max vertex displacement {disp.max() * 10:.1f} mm, mean of moved {disp[disp > 1e-4].mean() * 10:.2f} mm")


def overlay(img, m_before, m_after, m_edit, path):
    o = (img * 0.5).astype(np.uint8)
    for mk, col in ((m_before, (0, 0, 255)), (m_after, (255, 255, 0)), (m_edit, (0, 255, 0))):
        e = cv2.morphologyEx(mk.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        o[e] = col
    cv2.imwrite(path, o)


overlay(ed_f, mf0, mf2, Me_f, os.path.join(a.out, "overlay_front.png"))
overlay(ed_s, ms0, ms2, Me_s, os.path.join(a.out, "overlay_side.png"))
np.save(os.path.join(a.out, "face_target.npy"), to_bl(V))
json.dump(report, open(os.path.join(a.out, "report.json"), "w"), indent=1)
print("wrote", a.out)
