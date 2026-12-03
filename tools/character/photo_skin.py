"""Sample the hero photo's skin colour (forehead, both cheeks) and its white references (kameez, background).
Patch positions follow the tracked eyelid curves. Writes build/character/photo_skin_samples.json and a debug PNG.
Usage: photo_skin.py <face_sheet.png> <track_photo_front.json>"""
import sys, json, numpy as np, cv2
im = cv2.imread(sys.argv[1]); im = im[:, :im.shape[1] // 2]
tp = json.load(open(sys.argv[2]))["curves"]
eL, eR = np.array(tp["crv_eyelid_lower_l"]), np.array(tp["crv_eyelid_lower_r"])
d = abs(eL[:, 0].mean() - eR[:, 0].mean())
ex, ey = (eL[:, 0].mean() + eR[:, 0].mean()) / 2, (eL[:, 1].mean() + eR[:, 1].mean()) / 2
sgn = np.sign(eL[:, 0].mean() - ex)
regions = {
    "forehead": (ex, ey - 0.55 * d, 0.16 * d),
    "cheek_l": (eL[:, 0].mean() + sgn * 0.12 * d, ey + 0.62 * d, 0.11 * d),
    "cheek_r": (eR[:, 0].mean() - sgn * 0.12 * d, ey + 0.62 * d, 0.11 * d),
    "kameez": (ex + 0.9 * d, 850, 20),
    "bg": (60, 500, 25),
}
lin = lambda x: np.where(x / 255 <= 0.04045, x / 255 / 12.92, ((x / 255 + 0.055) / 1.055) ** 2.4)
dbg, out = im.copy(), {}
for k, (x, y, r) in regions.items():
    x, y, r = int(x), int(y), int(r)
    p = im[y - r:y + r, x - r:x + r].reshape(-1, 3)[:, ::-1].astype(float)
    out[k] = np.median(p, 0).tolist()
    cv2.rectangle(dbg, (x - r, y - r), (x + r, y + r), (0, 0, 255), 2)
    print(f"{k:9s} sRGB {np.round(out[k])}  linear {np.round(lin(np.array(out[k])), 3)}")
json.dump(dict(regions={k: list(map(float, v)) for k, v in regions.items()}, srgb=out, eye_spacing_px=float(d)),
          open("build/character/photo_skin_samples.json", "w"), indent=1)
cv2.imwrite("build/character/photo_skin_samples.png", dbg)
