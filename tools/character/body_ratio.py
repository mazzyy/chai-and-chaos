"""Compare body proportions of a reference image (front + side halves) with our body renders.

All widths/depths are taken as a fraction of standing height (crown to sole), at the same relative
heights, so the images need no common scale. For each girth the ratio reference/ours of (width + depth)
approximates the circumference ratio (ellipse perimeter is ~linear in w + d for similar shapes);
multiply our current MetaHuman constraint by it to get a target.

Usage: body_ratio.py <ref_sheet.png> <render_body.rgba> <render_body_side.rgba> <settings.json> [--out json]
  ref_sheet: front view on the left half, side view (facing right) on the right half, dark backdrop,
             grey floor
"""
import argparse, json, re, struct
import numpy as np, cv2

ap = argparse.ArgumentParser()
ap.add_argument("ref"); ap.add_argument("front"); ap.add_argument("side"); ap.add_argument("settings")
ap.add_argument("--out", default="build/character/body_ratio.json")
ap.add_argument("--debug", default="build/character/body_ratio_debug.png")
a = ap.parse_args()


def load_rgba(p):
    b = open(p, "rb").read(); w, h = struct.unpack("<II", b[:8])
    return cv2.cvtColor(np.frombuffer(b[8:], np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)


def floor_row(im):
    """First row (from the top) where the backdrop turns from near-black to the lit floor."""
    side = np.concatenate([im[:, :im.shape[1] // 8], im[:, -im.shape[1] // 8:]], 1)
    b = side.mean((1, 2))
    return int(np.argmax(b > b[:max(10, len(b) // 4)].mean() + 25))


def person_mask(im):
    """Background = per-row smooth curve across x (floor gradient, vignette, horizon), fitted
    robustly so the person's pixels are excluded; person = pixels that differ. Largest blob."""
    h, w = im.shape[:2]
    f = cv2.GaussianBlur(im, (5, 5), 0).astype(np.float32)
    x = np.linspace(-1, 1, w)
    V = np.stack([np.ones(w), x, x * x, x ** 3, x ** 4], 1)            # (w,5)
    k = max(4, w // 25)
    edge = np.zeros(w, bool); edge[:k] = edge[-k:] = True
    use = np.broadcast_to(edge, (h, w)).copy()
    for it in range(4):
        bg = np.empty_like(f)
        for y in range(h):
            u = use[y] if use[y].sum() > 4 * k // 3 else edge
            deg = 3 if it == 0 else 5
            c, *_ = np.linalg.lstsq(V[u][:, :deg], f[y, u], rcond=None)
            bg[y] = V[:, :deg] @ c
        diff = np.abs(f - bg).sum(2)
        use = diff < 30
    m = (diff > 40).astype(np.uint8)
    m[:, :k // 2] = 0; m[:, -k // 2:] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((11, 1), np.uint8))   # horizon seam slivers
    n, l, st, _ = cv2.connectedComponentsWithStats(m)
    keep = 1 + np.argmax(st[1:, 4])
    m = (l == keep).astype(np.uint8)
    # fill small interior holes only (hair, shadowed pockets) - keep the gap between the legs
    n, l, st, _ = cv2.connectedComponentsWithStats(1 - m)
    for i in range(1, n):
        x0, y0, ww, hh, a = st[i]
        if a < 0.002 * h * w and x0 > 0 and y0 > 0 and x0 + ww < w and y0 + hh < h:
            m[l == i] = 1
    return m.astype(bool)


def runs(row):
    x = np.where(row)[0]
    if not len(x):
        return []
    br = np.where(np.diff(x) > 1)[0]
    starts = np.r_[x[0], x[br + 1]]; ends = np.r_[x[br], x[-1]]
    return list(zip(starts, ends))


def measure(front, side):
    """Front: torso width (run containing the body axis), each leg; side: depth. Fractions of height."""
    out = {}
    ys = np.where(front.any(1))[0]; top, bot = ys.min(), ys.max(); H = bot - top
    xs = np.where(front[top + int(0.55 * H):bot].any(0))[0]
    cx = int(np.median(np.where(front[int(top + 0.45 * H)])[0]))      # body axis at the crotch level
    yss = np.where(side.any(1))[0]; botS = yss.max(); HS = H; topS = botS - HS   # dark hair clips the side crown; same scale as front

    def torso_w(f):
        r = runs(front[int(top + f * H)])
        for s, e in r:
            if s <= cx <= e:
                return (e - s) / H
        return np.nan

    def leg_w(f):
        r = [(s, e) for s, e in runs(front[int(top + f * H)]) if (e - s) > 0.02 * H]
        r = sorted(r, key=lambda t: abs((t[0] + t[1]) / 2 - cx))[:2]
        return float(np.mean([(e - s) for s, e in r]) / H) if r else np.nan

    def depth(f, leg=False):
        r = runs(side[int(topS + f * HS)])
        if not r:
            return np.nan
        r = [(s, e) for s, e in r if (e - s) > 0.02 * HS]
        if leg:
            return max((e - s) for s, e in r) / HS          # single leg overlaps in profile: widest run
        # torso: the run spanning the body axis = longest
        return max((e - s) for s, e in r) / HS

    def band(fn, f0, f1, mode):
        v = [fn(f) for f in np.linspace(f0, f1, 15)]
        v = [x for x in v if not np.isnan(x)]
        return float(max(v) if mode == "max" else min(v)) if v else np.nan

    out["shoulders_w"] = band(torso_w, 0.17, 0.22, "max")       # deltoids (arms still attached here)
    out["chest_w"] = band(torso_w, 0.25, 0.29, "max")
    out["waist_w"] = band(torso_w, 0.36, 0.42, "min")
    out["hip_w"] = band(torso_w, 0.47, 0.51, "max")
    out["thigh_w"] = band(leg_w, 0.55, 0.62, "max")
    out["knee_w"] = band(leg_w, 0.72, 0.75, "min")
    out["calf_w"] = band(leg_w, 0.78, 0.84, "max")
    out["chest_d"] = band(depth, 0.24, 0.29, "max")
    out["waist_d"] = band(depth, 0.36, 0.42, "min")
    out["hip_d"] = band(depth, 0.47, 0.52, "max")
    out["thigh_d"] = band(lambda f: depth(f, True), 0.55, 0.62, "max")
    out["calf_d"] = band(lambda f: depth(f, True), 0.78, 0.84, "max")
    out["upperarm_d"] = np.nan
    return out


ref = cv2.imread(a.ref)
hw = ref.shape[1] // 2
rf, rs = person_mask(ref[:, :hw - 8]), person_mask(ref[:, hw + 8:])   # skip the separator line
of, os_ = person_mask(load_rgba(a.front)), person_mask(load_rgba(a.side))
R, O = measure(rf, rs), measure(of, os_)

cons = {}
for c in json.load(open(a.settings))["body_constraints"]:
    m = re.search(r'Name="([^"]+)".*TargetMeasurement=([-\d.]+)', c)
    cons[m.group(1)] = float(m.group(2))

pairs = {"Chest": ("chest_w", "chest_d"), "Waist": ("waist_w", "waist_d"), "Hip": ("hip_w", "hip_d"),
         "Thigh": ("thigh_w", "thigh_d"), "Calf": ("calf_w", "calf_d")}
print(f"{'measure':12s} {'ref':>7s} {'ours':>7s} {'ratio':>6s}")
for k in R:
    if not np.isnan(R[k]) and not np.isnan(O[k]):
        print(f"{k:12s} {R[k]:7.3f} {O[k]:7.3f} {R[k] / O[k]:6.2f}")
targets = {}
for name, (wk, dk) in pairs.items():
    r = (R[wk] + R[dk]) / (O[wk] + O[dk])
    targets[name] = {"current": cons.get(name), "ratio": round(r, 3), "target": round(cons.get(name, 0) * r, 1)}
r_sh = R["shoulders_w"] / O["shoulders_w"]
targets["Across Shoulder"] = {"current": cons.get("Across Shoulder"), "ratio": round(r_sh, 3),
                              "target": round(cons.get("Across Shoulder", 0) * r_sh, 1)}
print("targets:", json.dumps(targets, indent=1))
json.dump({"ref": R, "ours": O, "targets": targets}, open(a.out, "w"), indent=1)


def dbg(m):
    return cv2.cvtColor((m * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
H = 500
row = [cv2.resize(dbg(x), (int(x.shape[1] * H / x.shape[0]), H)) for x in (rf, rs, of, os_)]
cv2.imwrite(a.debug, np.hstack(row))
