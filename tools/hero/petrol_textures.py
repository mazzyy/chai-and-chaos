"""Brand artwork for the petrol stations (FICTIONAL brands only): one 2048 x 2048 atlas, assets/staging/hero/tex/petrol_c.jpg.

  Roshan Petroleum (green / yellow sun) and Zavia Fuels (blue / orange wave); Zavia also runs the CNG stations.
Regions (pixels, x0 y0 x1 y1) are in REG, shared with petrol_station.py.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets/staging/hero/tex"
S = 2048
REG = {"fascia_r": (0, 0, 2048, 256), "fascia_z": (0, 256, 2048, 512),
       "totem_r": (0, 512, 512, 2048), "totem_z": (512, 512, 1024, 2048),
       "disp_r": (1024, 512, 1536, 1024), "disp_z": (1536, 512, 2048, 1024),
       "mart_r": (1024, 1024, 2048, 1280), "mart_z": (1024, 1280, 2048, 1536),
       "safety": (1024, 1536, 1536, 2048), "cng": (1536, 1536, 2048, 1792), "air": (1536, 1792, 2048, 2048)}
BR = {"r": dict(name="ROSHAN", sub="PETROLEUM", c1=(14, 122, 62), c2=(250, 204, 20), ink=(255, 255, 255)),
      "z": dict(name="ZAVIA", sub="FUELS", c1=(18, 52, 120), c2=(246, 128, 22), ink=(255, 255, 255))}
F = "/System/Library/Fonts/Avenir Next Condensed.ttc"
FH = "/System/Library/Fonts/Helvetica.ttc"


def font(size, bold=True, path=F):
    try:
        return ImageFont.truetype(path, size, index=(8 if bold else 0) if path == F else (1 if bold else 0))
    except Exception:
        return ImageFont.truetype(FH, size)


def logo(d, cx, cy, r, b, key):
    """Roshan: a yellow sun with rays; Zavia: an orange wave in a ring"""
    if key == "r":
        for i in range(12):
            a = i * np.pi / 6
            d.polygon([(cx + np.cos(a - .12) * r * .62, cy + np.sin(a - .12) * r * .62), (cx + np.cos(a) * r, cy + np.sin(a) * r),
                       (cx + np.cos(a + .12) * r * .62, cy + np.sin(a + .12) * r * .62)], fill=b["c2"])
        d.ellipse([cx - r * .55, cy - r * .55, cx + r * .55, cy + r * .55], fill=b["c2"], outline=b["ink"], width=max(2, int(r * .05)))
        d.ellipse([cx - r * .3, cy - r * .3, cx + r * .3, cy + r * .3], fill=b["c1"])
    else:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=b["ink"])
        d.ellipse([cx - r * .84, cy - r * .84, cx + r * .84, cy + r * .84], fill=b["c1"])
        pts = [(cx - r * .84 + t * r * 1.68, cy + np.sin(t * np.pi * 2.2) * r * .22 - r * .05) for t in np.linspace(0, 1, 30)]
        d.polygon(pts + [(cx + r * .7, cy + r * .5), (cx - r * .7, cy + r * .5)], fill=b["c2"])


def text(d, xy, s, f, fill, anchor="mm"):
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


def fascia(im, box, key):
    """8 m x 1 m of canopy fascia: brand colour, a light stripe, the logo and the name (repeats along the canopy)"""
    b = BR[key]; x0, y0, x1, y1 = box; d = ImageDraw.Draw(im)
    d.rectangle(box, fill=b["c1"])
    h = y1 - y0
    d.rectangle([x0, y1 - h * .2, x1, y1 - h * .12], fill=b["c2"])
    d.rectangle([x0, y0 + h * .06, x1, y0 + h * .1], fill=tuple(min(255, c + 60) for c in b["c1"]))
    logo(d, x0 + 330, y0 + h * .45, h * .3, b, key)
    text(d, (x0 + 470, y0 + h * .45), f"{b['name']} {b['sub']}", font(int(h * .42)), b["ink"], "lm")


def totem(im, box, key, cng=False):
    b = BR[key]; x0, y0, x1, y1 = box; d = ImageDraw.Draw(im); w = x1 - x0
    d.rectangle(box, fill=(236, 236, 232))
    d.rectangle([x0, y0, x1, y0 + 560], fill=b["c1"])
    logo(d, x0 + w / 2, y0 + 210, 150, b, key)
    text(d, (x0 + w / 2, y0 + 430), b["name"], font(118), b["ink"])
    text(d, (x0 + w / 2, y0 + 515), b["sub"], font(54, False), b["c2"])
    rows = [("CNG", "Rs 189.00 / kg")] if cng else [("PETROL", "268.40"), ("HI-OCTANE", "293.90"), ("DIESEL", "276.20")]
    y = y0 + 610
    for g, p in rows:
        d.rectangle([x0 + 18, y, x1 - 18, y + 250], fill=(30, 30, 32))
        text(d, (x0 + w / 2, y + 62), g, font(58), b["c2"])
        d.rectangle([x0 + 40, y + 110, x1 - 40, y + 230], fill=(8, 8, 8))
        text(d, (x0 + w / 2, y + 170), p, font(92), (255, 70, 40))
        y += 290
    d.rectangle([x0, y1 - 60, x1, y1], fill=b["c2"])
    text(d, (x0 + w / 2, y1 - 30), "OPEN 24 HOURS", font(40), b["c1"])


def dispenser(im, box, key):
    """front face of a pump: brand band, two price / litre displays, grade labels"""
    b = BR[key]; x0, y0, x1, y1 = box; d = ImageDraw.Draw(im); w = x1 - x0
    d.rectangle(box, fill=(226, 228, 228))
    d.rectangle([x0, y0, x1, y0 + 110], fill=b["c1"])
    logo(d, x0 + 70, y0 + 55, 40, b, key)
    text(d, (x0 + 290, y0 + 55), b["name"], font(70), b["ink"])
    for i, lab in enumerate(("Rs", "LITRE")):
        yy = y0 + 150 + i * 120
        d.rectangle([x0 + 40, yy, x1 - 40, yy + 96], fill=(14, 22, 16))
        text(d, (x1 - 70, yy + 48), f"{(1342.0 if i == 0 else 5.00):,.2f}", font(70), (90, 255, 120), "rm")
        text(d, (x0 + 60, yy + 48), lab, font(30), (180, 200, 180), "lm")
    d.rectangle([x0 + 40, y0 + 400, x1 - 40, y0 + 480], fill=b["c2"])
    text(d, (x0 + w / 2, y0 + 440), "PETROL  |  HI-OCTANE", font(44), b["c1"])


def mart(im, box, key):
    b = BR[key]; x0, y0, x1, y1 = box; d = ImageDraw.Draw(im); h = y1 - y0
    d.rectangle(box, fill=b["c2"])
    d.rectangle([x0, y0 + h * .78, x1, y1], fill=b["c1"])
    d.ellipse([x0 + 130 - h * .36, y0 + h * .4 - h * .36, x0 + 130 + h * .36, y0 + h * .4 + h * .36], fill=b["c1"])
    logo(d, x0 + 130, y0 + h * .4, h * .3, b, key)
    text(d, (x0 + 250, y0 + h * .4), f"{b['name']} MART", font(int(h * .46)), b["c1"], "lm")
    text(d, (x1 - 40, y0 + h * .89), "TUCK SHOP  •  TYRE SHOP  •  OIL CHANGE", font(int(h * .14)), b["ink"], "rm")


def safety(im, box):
    """three round signs: no smoking, engine off, no mobile phones"""
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(im)
    d.rectangle(box, fill=(250, 250, 248))
    for i, (lab, sym) in enumerate((("NO SMOKING", "cig"), ("ENGINE OFF", "key"), ("NO MOBILE", "ph"))):
        cy = y0 + 85 + i * 160; cx = x0 + 110
        d.ellipse([cx - 70, cy - 70, cx + 70, cy + 70], fill=(255, 255, 255), outline=(210, 20, 20), width=16)
        if sym == "cig":
            d.rectangle([cx - 46, cy - 9, cx + 30, cy + 9], fill=(40, 40, 40)); d.rectangle([cx + 30, cy - 9, cx + 44, cy + 9], fill=(230, 110, 30))
        elif sym == "key":
            d.ellipse([cx - 40, cy - 22, cx - 4, cy + 14], outline=(40, 40, 40), width=8); d.rectangle([cx - 6, cy - 6, cx + 40, cy + 2], fill=(40, 40, 40))
        else:
            d.rounded_rectangle([cx - 20, cy - 40, cx + 20, cy + 40], 8, fill=(40, 40, 40))
        d.line([cx - 50, cy - 50, cx + 50, cy + 50], fill=(210, 20, 20), width=14)
        text(d, (cx + 100, cy), lab, font(52), (30, 30, 30), "lm")


def cng(im, box):
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(im)
    d.rectangle(box, fill=(20, 140, 60)); text(d, ((x0 + x1) / 2, (y0 + y1) / 2), "CNG", font(150), (255, 255, 255))


def air(im, box):
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(im)
    d.rectangle(box, fill=(30, 90, 170)); text(d, ((x0 + x1) / 2, y0 + 90), "AIR", font(110), (255, 255, 255))
    text(d, ((x0 + x1) / 2, y0 + 190), "& WATER", font(70), (255, 220, 80))


def main():
    im = Image.new("RGB", (S, S), (128, 128, 128))
    fascia(im, REG["fascia_r"], "r"); fascia(im, REG["fascia_z"], "z")
    totem(im, REG["totem_r"], "r"); totem(im, REG["totem_z"], "z")
    dispenser(im, REG["disp_r"], "r"); dispenser(im, REG["disp_z"], "z")
    mart(im, REG["mart_r"], "r"); mart(im, REG["mart_z"], "z")
    safety(im, REG["safety"]); cng(im, REG["cng"]); air(im, REG["air"])
    # a little wear so it isn't a clean vector drawing
    rng = np.random.default_rng(4)
    a = np.asarray(im, np.float32)
    n = Image.fromarray((rng.random((S // 8, S // 8)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC).filter(ImageFilter.GaussianBlur(6))
    a *= (0.93 + 0.07 * np.asarray(n, np.float32)[..., None] / 255)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(OUT / "petrol_c.jpg", quality=92)
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).resize((1024, 1024)).save(ROOT / "assets/ref/previews/petrol_atlas.jpg", quality=85)
    print("->", OUT / "petrol_c.jpg")


if __name__ == "__main__":
    main()
