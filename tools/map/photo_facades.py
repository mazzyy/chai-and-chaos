"""Photo facades: cut repeatable bay x storey tiles from the reference photos in assets/ref/facades.

Each crop is one window bay by one storey, measured on the photo's own rhythm (window centre to
window centre, slab to slab) so it repeats along a wall and up a building. The edges are cross-faded
so the tile wraps without a seam, and a mask marks what every pixel is:

  glass   dark panes (or bluish ones on towers): reflects the sky, lights up at night
  wall    plain plaster (apartments, bungalows): turned grey so each building's tint colours it
  sign    shop signboards: neutral, tinted per shop and lit at night
  detail  everything else keeps the photo's own colour

textures.py uses these layers in place of the painted ones. To preview without touching the game:

  tools/.venv/bin/python tools/map/photo_facades.py      -> assets/staging/textures/ (+ a contact sheet)
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT  # noqa: E402

REF = ROOT / "assets" / "ref" / "facades"
WALL, DETAIL, SIGN, GLASS = 0, 85, 170, 255

# family -> list of crops. box = (x0, y0, x1, y1) in percent of the photo, bottom edge = floor level.
# glass: "dark" (lum below thr) or "blue" (towers); wall: True = plaster turns grey for tinting.
# rects (percent of the crop): extra areas forced to a mask value, e.g. open shop interiors.
CROPS = {
    "apartment": [
        dict(src="apartment_1", box=(51, 36, 76, 71), glass="dark", thr=0.30, wall=True),
        dict(src="apartment_1", box=(75.5, 1, 100, 36), glass="dark", thr=0.30, wall=True),
        dict(src="apartment_1", box=(25, 1, 50, 36), glass="dark", thr=0.22, wall=True),     # laundry balcony
        dict(src="apartment_1", box=(25, 36, 50, 71), glass="dark", thr=0.22, wall=True),    # balcony with plants
    ],
    "stone": [
        dict(src="saddar-stone_1", box=(50.25, 5, 72.75, 52), glass="dark", thr=0.16),
        dict(src="saddar-stone_1", box=(27.75, 52, 50.25, 99), glass="dark", thr=0.16),
        dict(src="saddar-stone_2", box=(27.6, 4, 51.3, 56), glass="dark", thr=0.16),
        dict(src="saddar-stone_2", box=(50.8, 4, 74.5, 56), glass="dark", thr=0.16),
    ],
    "block": [
        dict(src="block_1", box=(12.6, 27, 27.8, 54.2), glass="dark", thr=0.30),
        dict(src="block_1", box=(43.3, 54, 58.5, 81.2), glass="dark", thr=0.30),
    ],
    "tower": [
        dict(src="tower_1", box=(10, 21.7, 20, 40.5), glass="blue"),
        dict(src="tower_1", box=(50, 40.5, 60, 59.5), glass="blue"),
        dict(src="tower_1", box=(70, 2, 79.8, 21.7), glass="blue"),
    ],
    "bungalow": [
        dict(src="bungalow_1", box=(15, 8, 41, 46), glass="dark", thr=0.30, wall=True),
        dict(src="bungalow_1", box=(52, 8, 78, 46), glass="dark", thr=0.30, wall=True),
    ],
    "shop": [
        dict(src="shopfront_1", box=(2.5, 6, 34.5, 86), glass=None, sign=(2, 20)),
        dict(src="shopfront_1", box=(34.5, 6, 66, 86), glass=None, sign=(2, 20), rects=[((5, 58, 95, 98), GLASS)]),
        dict(src="shopfront_1", box=(66, 6, 97.5, 86), glass=None, sign=(2, 20), rects=[((5, 38, 92, 98), GLASS)]),
    ],
}


def seamless(a, m):
    """Cross-fade the m-pixel margins so the core tile wraps. a has the core plus m extra on each side."""
    h, w = a.shape[:2]
    core = a[m:h - m, m:w - m].copy()
    ch, cw = core.shape[:2]
    t = np.linspace(0, 1, m)
    # left edge continues from the right edge: blend in the pixels that follow the right edge
    after_right = a[m:h - m, w - m:w]
    core[:, :m] = after_right * (1 - t)[None, :, None] + core[:, :m] * t[None, :, None]
    below_bottom = a[h - m:h, m:w - m]
    core[:m] = below_bottom * (1 - t)[:, None, None] + core[:m] * t[:, None, None]
    return core


def _wrap(fn, a, k=6):
    """Run a binary morphology op as if the tile wraps around (no erosion at its edges)."""
    return fn(np.pad(a, k, mode="wrap"))[k:-k, k:-k]


def tile(spec, size):
    im = Image.open(REF / f"{spec['src']}.png").convert("RGB")
    W, H = im.size
    x0, y0, x1, y1 = spec["box"]
    bx0, by0, bx1, by1 = x0 * W / 100, y0 * H / 100, x1 * W / 100, y1 * H / 100
    m = max(4, int(0.06 * (bx1 - bx0)))
    a = np.asarray(im, np.float32) / 255
    pad = np.pad(a, ((m, m), (m, m), (0, 0)), mode="edge")
    crop = pad[int(by0):int(by1) + 2 * m, int(bx0):int(bx1) + 2 * m]
    core = seamless(crop, m)

    lum = core @ np.array([0.299, 0.587, 0.114], np.float32)
    sat = core.max(2) - core.min(2)
    glass = np.zeros(lum.shape, bool)
    if spec.get("glass") == "dark":
        glass = lum < spec["thr"]
    elif spec.get("glass") == "blue":
        glass = (core[..., 2] - core[..., 0]) > 0.06
    if glass.any():
        glass = _wrap(lambda g: ndimage.binary_closing(ndimage.binary_opening(g, iterations=2), iterations=3), glass)
        lab, n = ndimage.label(glass)
        sizes = ndimage.sum(glass, lab, range(1, n + 1))
        glass = np.isin(lab, 1 + np.flatnonzero(sizes > 0.004 * glass.size))
    mask = np.full(lum.shape, DETAIL, np.uint8)
    rgb = core.copy()
    h, w = lum.shape
    if spec.get("wall"):
        # weathered plaster: stains and damp patches count as wall too, only dark/strong colours don't
        wall = ~glass & (sat < 0.30) & (lum > 0.30)
        wall = _wrap(lambda w: ndimage.binary_closing(ndimage.binary_opening(w, iterations=1), iterations=2), wall) & ~glass
        mean = float(lum[wall].mean()) if wall.any() else 0.8
        grey = np.clip(lum / mean * (215 / 255), 0, 1)
        rgb[wall] = grey[wall][:, None]                 # the building's vertex tint gives the colour
        mask[wall] = WALL
    if spec.get("sign"):
        s0, s1 = spec["sign"]
        rows = slice(int(s0 / 100 * h), int(s1 / 100 * h))
        rgb[rows] = np.clip(lum[rows] / max(float(lum[rows].mean()), 1e-3) * 0.8, 0, 1)[..., None]
        mask[rows] = SIGN
    for (rx0, ry0, rx1, ry1), val in spec.get("rects", []):
        mask[int(ry0 / 100 * h):int(ry1 / 100 * h), int(rx0 / 100 * w):int(rx1 / 100 * w)] = val
    mask[glass] = GLASS

    rgb_im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS)
    mask_im = Image.fromarray(mask).resize((size, size), Image.NEAREST)
    # the atlas stores row 0 = floor level, photos have the floor at the bottom
    return rgb_im.transpose(Image.FLIP_TOP_BOTTOM), mask_im.transpose(Image.FLIP_TOP_BOTTOM)


def photo_layers(size, layer_cls):
    """family -> [Layer] for every family that has photos (missing photos are skipped)."""
    out = {}
    for fam, specs in CROPS.items():
        lays = []
        for spec in specs:
            if not (REF / f"{spec['src']}.png").exists():
                continue
            rgb, mask = tile(spec, size)
            L = layer_cls(rgb)
            L.mask = mask
            lays.append(L)
        if lays:
            out[fam] = lays
    return out


def contact_sheet(meta, layers, path):
    """Each tile repeated 3 x 2 (shows the seams) with its mask underneath."""
    S = meta["size"]
    cols = 6
    cell_w, cell_h = S * 3 // 2, S + S // 2 + 22
    names = {}
    for fam, f in meta["families"].items():
        for k in range(f["count"]):
            names[f["base"] + k] = f"{fam} {k + 1}"
    rows = (len(layers) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    pal = {WALL: (210, 190, 160), DETAIL: (90, 90, 90), SIGN: (220, 60, 160), GLASS: (60, 140, 230)}
    for i, L in enumerate(layers):
        cx, cy = (i % cols) * cell_w, (i // cols) * cell_h
        a = np.asarray(L.rgb, np.float32)
        mk0 = np.asarray(L.mask)
        a[mk0 < 43] *= np.array([222, 196, 156]) / 255          # a typical building tint, as in the game
        a[(mk0 >= 128) & (mk0 < 212)] *= np.array([200, 80, 60]) / 255   # one shop sign colour
        up = Image.fromarray(a.clip(0, 255).astype(np.uint8)).transpose(Image.FLIP_TOP_BOTTOM)
        rep = Image.new("RGB", (S * 3, S * 2))
        for tx in range(3):
            for ty in range(2):
                rep.paste(up, (tx * S, ty * S))
        sheet.paste(rep.resize((cell_w - 6, S)), (cx, cy + 18))
        mk = np.asarray(L.mask.transpose(Image.FLIP_TOP_BOTTOM))
        col = np.zeros(mk.shape + (3,), np.uint8)
        for v, c in pal.items():
            col[mk == v] = c
        sheet.paste(Image.fromarray(col).resize((S // 2, S // 2)), (cx, cy + 18 + S))
        d.text((cx + 4, cy + 3), names.get(i, str(i)), fill=(20, 20, 20))
        d.text((cx + S // 2 + 8, cy + 24 + S), "mask: tan wall, grey detail,\nblue glass, pink sign", fill=(90, 90, 90))
    sheet.save(path, quality=88)


def main():
    import textures
    staging = ROOT / "assets" / "staging" / "textures"
    staging.mkdir(parents=True, exist_ok=True)
    textures.OUT = staging
    shutter = textures.load("CorrugatedSteel009", "Color").convert("RGB")
    meta = textures.facades(shutter)
    raw = np.frombuffer((staging / "facades.bin").read_bytes(), np.uint8).reshape(meta["layers"], meta["size"], meta["size"], 4)

    class L:  # light wrapper so the contact sheet can read the staged atlas back
        def __init__(self, a):
            self.rgb = Image.fromarray(a[..., :3])
            self.mask = Image.fromarray(a[..., 3])

    contact_sheet(meta, [L(a) for a in raw], ROOT / "assets" / "ref" / "previews" / "facades.jpg")
    print("staged", staging, json.dumps({k: v["count"] for k, v in meta["families"].items()}),
          "| preview assets/ref/previews/facades.jpg")


if __name__ == "__main__":
    main()
