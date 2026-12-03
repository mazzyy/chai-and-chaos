"""Side-by-side: MetaHuman renders (front, side) next to the face-C photo halves, scaled to match.
Usage: compare_sheet.py <round_dir> <photo_sheet.png> <out.png>"""
import sys, struct, json, numpy as np, cv2
rd, photo, out = sys.argv[1:4]


def rgba(p):
    b = open(p, "rb").read(); w, h = struct.unpack("<II", b[:8])
    return cv2.cvtColor(np.frombuffer(b[8:], np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)


rf, rs = rgba(f"{rd}/render_front.rgba"), rgba(f"{rd}/render_side.rgba")
sheet = cv2.imread(photo); hw = sheet.shape[1] // 2
pf, ps = sheet[:, :hw], sheet[:, hw:]
rep = json.load(open(f"{rd}/report.json"))
s = rep["front"]["photo_to_render_scale"]
# bring the photo into render pixel scale (front alignment), crop both to the same window around the face
tr = json.load(open(f"{rd}/track_render_front.json")); tp = json.load(open(f"{rd}/track_photo_front.json"))
cr = np.vstack([np.array(c) for c in tr["curves"].values()]).mean(0)
cp = np.vstack([np.array(c) for c in tp["curves"].values()]).mean(0)
pfs, pss = cv2.resize(pf, None, fx=s, fy=s), cv2.resize(ps, None, fx=s, fy=s)
cp *= s
W, H = 520, 640


def crop(im, cx, cy):
    pad = cv2.copyMakeBorder(im, H, H, W, W, cv2.BORDER_REPLICATE)
    x0, y0 = int(cx - W / 2) + W, int(cy - 0.48 * H) + H
    return pad[y0:y0 + H, x0:x0 + W]


# side: photo faces left, render faces right -> mirror the photo; nose tips at 78% of the width,
# same eye height as the front row (both cameras share the aim point and ortho width)
st = json.load(open(f"{rd}/status.json")); aim, fwd, left = (np.array(st[k]) for k in ("aim", "fwd", "left"))
V = np.load(f"{rd}/face.npz")["verts"] * np.array([1, -1, 1]) * 100
lat, fw = (V - aim) @ -left, (V - aim) @ fwd
fwm = fw[np.abs(lat) < 1.0].max()
nose_u = st["res"] / 2 + fwm / (st["ortho_w"] / st["res"])
nose_ph = json.load(open("build/character/profile.json"))["key"]["nose_tip"][0] * s
side_ph = cv2.flip(crop(pss, nose_ph + 0.28 * W, cp[1]), 1)
row = lambda *ims: np.hstack(ims)
top = row(crop(pfs, *cp), crop(rf, *cr))
bot = row(side_ph, crop(rs, nose_u - 0.28 * W, cr[1]))
img = np.vstack([top, bot])
for (t, x, y) in (("photo", 10, 25), ("MetaHuman", W + 10, 25)):
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
cv2.imwrite(out, img)
print("wrote", out)
