"""Measure the hero's body proportions from the base-body turnaround (front + side views).

Silhouettes are cut from the plain grey background. Widths come from the front view, depths from
the side view, at landmark heights found along the body. Everything is scaled so the standing
height (crown to sole, hair removed) equals --height cm. Circumferences use the ellipse (Ramanujan)
approximation from width and depth.

Usage: python measure_body.py <turnaround_sheet.png> <out_dir> [--height 175] [--hair-cm 3.5]
(the sheet holds front, side, back and three-quarter views left to right)
"""
import argparse, json, math, os
import numpy as np, cv2

ap = argparse.ArgumentParser()
ap.add_argument("sheet"); ap.add_argument("out")
ap.add_argument("--height", type=float, default=175.0)
ap.add_argument("--hair-cm", type=float, default=3.5, help="hair volume above the skull in the reference")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)


def silhouette(path, thr=14.0, keep_all=False):
    """Person mask: fit the grey studio background as a smooth 2nd-order colour gradient (robust,
    iterated without the person), then keep pixels that differ from it. Works for the white vest,
    which is only ~20 levels brighter than the backdrop but much sharper than the gradient."""
    im = cv2.imread(path)
    h, w = im.shape[:2]
    f = cv2.GaussianBlur(im, (3, 3), 0).astype(np.float64)
    yy, xx = np.mgrid[0:h, 0:w]
    X = np.stack([np.ones(h * w), xx.ravel() / w, yy.ravel() / h, (xx.ravel() / w) ** 2, (yy.ravel() / h) ** 2,
                  (xx.ravel() / w) * (yy.ravel() / h)], 1)
    border = np.concatenate([f[:4].reshape(-1, 3), f[:, :4].reshape(-1, 3), f[:, -4:].reshape(-1, 3)])
    keep = np.sqrt(((f.reshape(-1, 3) - np.median(border, 0)) ** 2).sum(1)) < 22   # start from near-backdrop pixels
    for _ in range(4):
        coef, *_ = np.linalg.lstsq(X[keep], f.reshape(-1, 3)[keep], rcond=None)
        bgm = X @ coef
        d = np.sqrt(((f.reshape(-1, 3) - bgm) ** 2).sum(1))
        keep = d < thr * 0.8
    person = (d.reshape(h, w) > thr).astype(np.uint8)
    person = cv2.morphologyEx(person, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    person = cv2.morphologyEx(person, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(person)
    areas = stats[1:, cv2.CC_STAT_AREA]
    if keep_all:   # every figure on the sheet: components bigger than 3% of the largest
        out = np.isin(lab, 1 + np.where(areas > 0.03 * areas.max())[0]).astype(np.uint8)
    else:
        out = (lab == 1 + np.argmax(areas)).astype(np.uint8)
    # fill interior holes only (holes not connected to the outside)
    inv = 1 - out
    n, lab, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    for i in range(1, n):
        x, y, ww, hh, area = stats[i]
        if x > 0 and y > 0 and x + ww < w and y + hh < h and area < 0.02 * h * w:
            out[lab == i] = 1
    # floor shadow: cut everything below the lowest row that is still wide skin/foot (shadow is very flat)
    return im, out


def runs(row):
    xs = np.where(row)[0]
    if len(xs) == 0:
        return []
    cuts = np.where(np.diff(xs) > 1)[0]
    starts = np.r_[xs[0], xs[cuts + 1]]
    ends = np.r_[xs[cuts], xs[-1]]
    return list(zip(starts, ends))


imAll, M = silhouette(a.sheet, keep_all=True)
cols = M.any(0)
segs, start = [], None
for x, on in enumerate(cols):
    if on and start is None: start = x
    if not on and start is not None:
        if x - start > 40: segs.append((start, x))
        start = None
if start is not None: segs.append((start, len(cols)))
assert len(segs) >= 2, segs
(f0, f1), (s0, s1) = segs[0], segs[1]
imF, F = imAll[:, f0:f1], M[:, f0:f1]
imS, Sd = imAll[:, s0:s1], M[:, s0:s1]
rowsF = np.where(F.any(1))[0]; rowsS = np.where(Sd.any(1))[0]
topF, botF = rowsF.min(), rowsF.max()
topS, botS = rowsS.min(), rowsS.max()
H_px = botF - topF
cx = int(np.median(np.where(F[int(topF + 0.5 * H_px)])[0]))


def torso_width(y, img=F, centre=cx):
    for s, e in runs(img[y]):
        if s <= centre <= e:
            return e - s + 1, s, e
    return 0, centre, centre


def full_width(y, img=F):
    xs = np.where(img[y])[0]
    return (xs.max() - xs.min() + 1) if len(xs) else 0


# landmark heights as fractions of standing height (refined by searching the silhouette)
def frac(f):
    return int(topF + f * H_px)


# neck: narrowest torso run between 0.10 and 0.20 of height
neck_y = min(range(frac(0.10), frac(0.19)), key=lambda y: torso_width(y)[0] or 1e9)
# shoulders: widest run (arms still attached) between neck and 0.24 -> acromion width
sh_y = max(range(neck_y + 5, frac(0.24)), key=lambda y: torso_width(y)[0])
# armpit: first row below shoulders where the arm separates from the torso run
arm_y = next((y for y in range(sh_y + 5, frac(0.40)) if len(runs(F[y])) >= 3), frac(0.27))
chest_y = arm_y + int(0.02 * H_px)
# waist: narrowest torso between 0.36 and 0.48
waist_y = min(range(frac(0.38), frac(0.50)), key=lambda y: torso_width(y)[0] or 1e9)
# crotch: first row where the central run splits into two legs (gap at centre)
crotch_y = next((y for y in range(frac(0.45), frac(0.62)) if all(F[yy, cx] == 0 for yy in range(y, y + 10))), frac(0.52))
hip_y = max(range(waist_y + 5, crotch_y), key=lambda y: torso_width(y)[0])
# thigh / knee / calf on the subject's right leg (left in the front image)
def leg_width(y):
    rs = [r for r in runs(F[y]) if r[1] < cx]
    if not rs:
        return 0
    r = max(rs, key=lambda r: r[1] - r[0]); return r[1] - r[0] + 1
thigh_y = crotch_y + int(0.03 * H_px)
knee_y = min(range(frac(0.68), frac(0.76)), key=lambda y: leg_width(y) or 1e9)
calf_y = max(range(frac(0.76), frac(0.86)), key=lambda y: leg_width(y))

# side view: depth (front-to-back extent of the torso) at the same height fractions
def side_depth(yf):
    f = (yf - topF) / H_px
    y = int(topS + f * (botS - topS))
    xs = np.where(Sd[y])[0]
    if len(xs) == 0:
        return 0
    # take the run containing the body centre of mass at that row (arms hang beside the torso in side view)
    cs = int(np.median(np.where(Sd[int(topS + 0.45 * (botS - topS))])[0]))
    for s, e in runs(Sd[y]):
        if s - 15 <= cs <= e + 15:
            return e - s + 1
    return xs.max() - xs.min() + 1

cm = (a.height + a.hair_cm) / H_px          # silhouette height includes the hair
def ell(w, d):
    A, B = w / 2, d / 2
    return math.pi * (3 * (A + B) - math.sqrt((3 * A + B) * (A + 3 * B)))

m = {}
m["pixel_cm"] = cm
m["height_cm"] = a.height
m["neck_width_cm"] = torso_width(neck_y)[0] * cm
m["shoulder_width_cm"] = torso_width(sh_y)[0] * cm
m["chest_width_cm"] = torso_width(chest_y)[0] * cm
m["chest_depth_cm"] = side_depth(chest_y) * cm
m["waist_width_cm"] = torso_width(waist_y)[0] * cm
m["waist_depth_cm"] = side_depth(waist_y) * cm
m["hip_width_cm"] = torso_width(hip_y)[0] * cm
m["hip_depth_cm"] = side_depth(hip_y) * cm
m["thigh_width_cm"] = leg_width(thigh_y) * cm
m["calf_width_cm"] = leg_width(calf_y) * cm
m["chest_circ_cm"] = ell(m["chest_width_cm"], m["chest_depth_cm"])
m["waist_circ_cm"] = ell(m["waist_width_cm"], m["waist_depth_cm"])
m["hip_circ_cm"] = ell(m["hip_width_cm"], m["hip_depth_cm"])
m["neck_circ_cm"] = ell(m["neck_width_cm"], m["neck_width_cm"] * 1.05)
m["thigh_circ_cm"] = ell(m["thigh_width_cm"], m["thigh_width_cm"] * 1.05)
m["calf_circ_cm"] = ell(m["calf_width_cm"], m["calf_width_cm"] * 1.0)
m["crotch_height_cm"] = (botF - crotch_y) * cm      # inseam
m["shoulder_height_cm"] = (botF - sh_y) * cm
m["head_height_cm"] = (neck_y - topF) * cm - a.hair_cm
m["rows"] = dict(top=int(topF), neck=neck_y, shoulder=sh_y, armpit=arm_y, chest=chest_y, waist=waist_y, hip=hip_y,
                 crotch=crotch_y, thigh=thigh_y, knee=knee_y, calf=calf_y, bottom=int(botF))
json.dump(m, open(os.path.join(a.out, "body.json"), "w"), indent=1, default=float)

dbg = imF.copy()
for name, y in m["rows"].items():
    w, s, e = torso_width(y) if name not in ("thigh", "knee", "calf", "top", "bottom") else (0, 0, 40)
    cv2.line(dbg, (int(s), int(y)), (int(e), int(y)), (0, 0, 255), 1)
    cv2.putText(dbg, name, (2, int(y) - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 0, 0), 1)
cv2.imwrite(os.path.join(a.out, "body_debug.png"), dbg)
print(json.dumps({k: (round(v, 1) if isinstance(v, float) else v) for k, v in m.items() if k != "rows"}, indent=0))
