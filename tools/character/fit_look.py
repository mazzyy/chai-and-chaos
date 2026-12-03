"""Pick MetaHuman skin-tone and iris chart values (U, V) that match the hero photo.

Inputs:
  <run>/look_sweep.json     from mh_probe.py's look stage: for each swept (U, V), mean display sRGB of
                            forehead / cheek / iris patches plus the 0.75-albedo white card, all under a
                            manual exposure calibrated so the card shows like the photo's white kameez
  <photo sheet> + <run>/track_photo_front.json   to sample the same patches on the photo

Each render patch is first corrected by the card (per channel, in linear light) so a leftover exposure or
light-colour mismatch does not bias the choice. Then a quadratic surface in (U, V) is fitted to each Lab
channel and the (U, V) with the smallest colour difference (CIE76) to the photo is reported.

Usage: fit_look.py <run_dir> <face_sheet.png> [--out build/character/look_fit.json]
"""
import argparse, json
import numpy as np, cv2

ap = argparse.ArgumentParser()
ap.add_argument("run"); ap.add_argument("photo")
ap.add_argument("--out", default="build/character/look_fit.json")
ap.add_argument("--kameez", type=float, nargs=3, default=None, help="photo white reference sRGB (default: sampled)")
a = ap.parse_args()

sw = json.load(open(f"{a.run}/look_sweep.json"))
tp = json.load(open(f"{a.run}/track_photo_front.json"))["curves"]
lin = lambda x: np.where(np.asarray(x) / 255 <= 0.04045, np.asarray(x) / 255 / 12.92, ((np.asarray(x) / 255 + 0.055) / 1.055) ** 2.4)
srgb = lambda l: 255 * np.where(l <= 0.0031308, l * 12.92, 1.055 * np.clip(l, 0, None) ** (1 / 2.4) - 0.055)


def lab(rgb):
    px = np.uint8(np.clip(np.round(np.asarray(rgb, float)), 0, 255)).reshape(1, 1, 3)[:, :, ::-1]
    L, A, B = cv2.cvtColor(px, cv2.COLOR_BGR2LAB)[0, 0].astype(float)
    return np.array([L * 100 / 255, A - 128, B - 128])


# --- photo patches (same geometry as the render patches) ---
im = cv2.imread(a.photo); im = im[:, :im.shape[1] // 2]
eL, eR = np.array(tp["crv_eyelid_lower_l"]), np.array(tp["crv_eyelid_lower_r"])
uL, uR = np.array(tp["crv_eyelid_upper_l"]), np.array(tp["crv_eyelid_upper_r"])
d = abs(eL[:, 0].mean() - eR[:, 0].mean()); ex = (eL[:, 0].mean() + eR[:, 0].mean()) / 2; ey = (eL[:, 1].mean() + eR[:, 1].mean()) / 2
sg = 1 if eL[:, 0].mean() > ex else -1
reg = {"forehead": (ex, ey - 0.55 * d, 0.16 * d),
       "cheek_l": (eL[:, 0].mean() + sg * 0.12 * d, ey + 0.62 * d, 0.11 * d),
       "cheek_r": (eR[:, 0].mean() - sg * 0.12 * d, ey + 0.62 * d, 0.11 * d),
       "iris_l": ((eL[:, 0].mean() + uL[:, 0].mean()) / 2, (eL[:, 1].mean() + uL[:, 1].mean()) / 2, 0.035 * d),
       "iris_r": ((eR[:, 0].mean() + uR[:, 0].mean()) / 2, (eR[:, 1].mean() + uR[:, 1].mean()) / 2, 0.035 * d),
       "kameez": (ex + 0.9 * d, 850, 20)}
photo = {}
for k, (x, y, r) in reg.items():
    x, y, r = int(x), int(y), max(2, int(r))
    if k.startswith("iris"):      # ring around the pupil, median by brightness (same as the probe)
        yy, xx = np.mgrid[int(y - 2.3 * r):int(y + 2.3 * r) + 1, int(x - 2.3 * r):int(x + 2.3 * r) + 1]
        rr = (xx - reg[k][0]) ** 2 + (yy - reg[k][1]) ** 2
        ring = (rr >= (1.4 * reg[k][2]) ** 2) & (rr <= (2.2 * reg[k][2]) ** 2)
        p = im[yy[ring], xx[ring]][:, ::-1].astype(float)
        photo[k] = p[np.argsort(p.sum(1))[len(p) // 2]].tolist()
        continue
    p = im[y - r:y + r, x - r:x + r].reshape(-1, 3)[:, ::-1].astype(float)
    photo[k] = np.median(p, 0).tolist()
kam = np.array(a.kameez) if a.kameez else np.array(photo["kameez"])
print("photo patches:", {k: np.round(v).astype(int).tolist() for k, v in photo.items()})

skin_keys = ["forehead", "cheek_l", "cheek_r"]
iris_keys = ["iris_l", "iris_r"]


def corrected(vals, card):
    """Per-channel card correction in linear light: scale so the card equals the photo's kameez."""
    k = lin(kam) / np.maximum(lin(card), 1e-4)
    return srgb(np.clip(lin(vals) * k, 0, 1))


def pick(kind, keys):
    rows = sw.get(kind, [])
    if not rows:
        return None
    U = np.array([r["uv"][0] for r in rows]); V = np.array([r["uv"][1] for r in rows])
    target = lab(np.mean([photo[k] for k in keys], 0))
    obs = np.array([lab(np.mean([corrected(r["vals"][k], r["vals"]["card"]) for k in keys], 0)) for r in rows])
    X = np.stack([np.ones_like(U), U, V, U * U, V * V, U * V], 1)
    coef, *_ = np.linalg.lstsq(X, obs, rcond=None)
    fit_err = np.abs(X @ coef - obs).mean()
    gu, gv = np.meshgrid(np.linspace(U.min(), U.max(), 121), np.linspace(V.min(), V.max(), 121))
    G = np.stack([np.ones(gu.size), gu.ravel(), gv.ravel(), gu.ravel() ** 2, gv.ravel() ** 2, gu.ravel() * gv.ravel()], 1)
    pred = G @ coef
    de = np.linalg.norm(pred - target, axis=1)
    i = np.argmin(de)
    best_obs = np.argmin(np.linalg.norm(obs - target, axis=1))
    out = dict(uv=[round(float(gu.ravel()[i]), 3), round(float(gv.ravel()[i]), 3)], predicted_dE=float(de[i]),
               target_lab=target.round(1).tolist(), predicted_lab=pred[i].round(1).tolist(), surface_fit_err=float(fit_err),
               nearest_sample=dict(uv=rows[best_obs]["uv"], dE=float(np.linalg.norm(obs[best_obs] - target)),
                                   lab=obs[best_obs].round(1).tolist()),
               on_edge=bool(gu.ravel()[i] in (U.min(), U.max()) or gv.ravel()[i] in (V.min(), V.max())))
    print(f"{kind}: best U,V {out['uv']} (dE {de[i]:.1f}; target Lab {out['target_lab']}, predicted {out['predicted_lab']}; "
          f"surface fit err {fit_err:.1f}); nearest swept {out['nearest_sample']['uv']} dE {out['nearest_sample']['dE']:.1f}"
          + ("  ** on the edge of the swept range: widen the sweep" if out["on_edge"] else ""))
    return out


cal = sw.get("calibration", [])
if cal:
    print("exposure calibration (card sRGB -> bias):", [(np.round(c["card"]).astype(int).tolist(), round(c["bias_next"], 2)) for c in cal])
res = dict(photo=photo, skin=pick("skin", skin_keys), iris=pick("iris", iris_keys))
json.dump(res, open(a.out, "w"), indent=1)
print("wrote", a.out)
