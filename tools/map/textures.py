"""Build the game's texture set into assets/game/textures/.

Sources: CC0 PBR sets from ambientCG (downloaded to data/textures_src/, see README) plus
procedurally painted Karachi facades, foliage cards and a water normal map.

  tools/.venv/bin/python tools/map/textures.py
"""
import json
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from common import ROOT

SRC = ROOT / "data" / "textures_src"
OUT = ROOT / "assets" / "game" / "textures"

PBR = {  # game name -> ambientCG id (CC0)
    "asphalt": "Asphalt031",
    "concrete": "Concrete034",
    "dirt": "Ground054",
    "sand": "Ground097",
    "grass": "Grass004",
    "gravel": "Gravel043",
}


def load(asset, kind):
    return Image.open(next((SRC / asset).glob(f"*_{kind}.jpg")))


def save_jpg(im, name, size, q=85):
    im.convert("RGB").resize((size, size), Image.LANCZOS).save(OUT / name, quality=q, optimize=True)


def pbr_sets():
    for name, asset in PBR.items():
        save_jpg(load(asset, "Color"), f"{name}_c.jpg", 1024)
        save_jpg(load(asset, "NormalGL"), f"{name}_n.jpg", 1024, 90)
        save_jpg(load(asset, "Roughness"), f"{name}_r.jpg", 512)
    # Karachi pavements: 60 cm cement slabs, made from the concrete set (texture covers 4 m)
    c = load("Concrete034", "Color").convert("RGB").resize((1024, 1024))
    n = load("Concrete034", "NormalGL").convert("RGB").resize((1024, 1024))
    dc, dn = ImageDraw.Draw(c), ImageDraw.Draw(n)
    rng = random.Random(3)
    step = 1024 / 6.5
    for i in range(7):
        p = int(i * step)
        dc.line([(p, 0), (p, 1024)], fill=(105, 102, 98), width=4)
        dc.line([(0, p), (1024, p)], fill=(105, 102, 98), width=4)
        dn.line([(p - 2, 0), (p - 2, 1024)], fill=(100, 128, 255), width=2)
        dn.line([(p + 2, 0), (p + 2, 1024)], fill=(156, 128, 255), width=2)
        dn.line([(0, p - 2), (1024, p - 2)], fill=(128, 156, 255), width=2)
        dn.line([(0, p + 2), (1024, p + 2)], fill=(128, 100, 255), width=2)
    for _ in range(14):  # a few stained / replaced slabs
        x, y = rng.randrange(6), rng.randrange(6)
        tone = rng.choice([(150, 140, 125), (170, 165, 158), (120, 116, 110)])
        ov = Image.new("RGB", (int(step) - 6, int(step) - 6), tone)
        c.paste(Image.blend(c.crop((int(x * step) + 3, int(y * step) + 3, int(x * step) + int(step) - 3, int(y * step) + int(step) - 3)), ov, 0.25),
                (int(x * step) + 3, int(y * step) + 3))
    c.save(OUT / "paving_c.jpg", quality=85)
    n.save(OUT / "paving_n.jpg", quality=90)
    save_jpg(load("Concrete034", "Roughness"), "paving_r.jpg", 512)
    # facade shutter source
    return load("CorrugatedSteel009", "Color").convert("RGB")


# --------------------------------------------------------------- facades
S = 256
WALL, DETAIL, SIGN, GLASS = 0, 85, 170, 255


class Layer:
    """One bay x one storey. Painted with y measured from the floor (row 0 = floor level),
    which is how the raw array is uploaded (glTF/three: v = 0 at data row 0)."""

    def __init__(self, base):
        self.rgb = base.copy()
        self.mask = Image.new("L", (S, S), WALL)
        self.d = ImageDraw.Draw(self.rgb)
        self.m = ImageDraw.Draw(self.mask)

    def rect(self, x0, y0, x1, y1, color, mask=DETAIL):
        box = [int(x0 * S), int(y0 * S), int(x1 * S) - 1, int(y1 * S) - 1]
        self.d.rectangle(box, fill=color)
        self.m.rectangle(box, fill=mask)

    def paste(self, im, x0, y0, x1, y1, mask=DETAIL):
        w, h = int((x1 - x0) * S), int((y1 - y0) * S)
        self.rgb.paste(im.resize((w, h)), (int(x0 * S), int(y0 * S)))
        self.m.rectangle([int(x0 * S), int(y0 * S), int(x0 * S) + w - 1, int(y0 * S) + h - 1], fill=mask)

    def glass(self, x0, y0, x1, y1, tone=(46, 56, 66)):
        """Glass with a vertical sky-gradient so it reads as glass before reflections."""
        w, h = int((x1 - x0) * S), int((y1 - y0) * S)
        g = np.zeros((h, w, 3), np.float32)
        t = np.linspace(0, 1, h)[:, None]
        g[:] = np.array(tone, np.float32) * (0.85 + 0.3 * t[..., None])
        self.rgb.paste(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)), (int(x0 * S), int(y0 * S)))
        self.m.rectangle([int(x0 * S), int(y0 * S), int(x0 * S) + w - 1, int(y0 * S) + h - 1], fill=GLASS)

    def grille(self, x0, y0, x1, y1, color=(38, 38, 40), n=6):
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            self.rect(x - 0.006, y0, x + 0.006, y1, color)
        for y in (y0, (y0 + y1) / 2, y1):
            self.rect(x0, y - 0.006, x1, y + 0.006, color)

    def rgba(self):
        im = self.rgb.convert("RGBA")
        im.putalpha(self.mask)
        return im


def plaster_base():
    p = load("Plaster001", "Color").convert("L").resize((S * 2, S * 2)).crop((0, 0, S, S))
    a = np.asarray(p, np.float32)
    a = 215 + (a - a.mean()) * 0.8  # bright, so the vertex tint carries the colour
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB")


def stone_base():
    rng = random.Random(7)
    im = Image.new("RGB", (S, S), (196, 160, 104))
    d = ImageDraw.Draw(im)
    rows = 8
    for r in range(rows):
        y0, y1 = r * S // rows, (r + 1) * S // rows
        off = (r % 2) * S // 6
        for c in range(-1, 4):
            x0 = c * S // 3 + off
            f = rng.uniform(0.86, 1.06)
            tone = tuple(int(v * f) for v in (204, 166, 110))
            d.rectangle([x0 + 1, y0 + 1, x0 + S // 3 - 2, y1 - 2], fill=tone)
    noise = Image.effect_noise((S, S), 18).convert("RGB")
    return Image.blend(im, Image.blend(im, noise, 0.5), 0.25)


def facades(shutter_src):
    plaster, stone = plaster_base(), stone_base()
    shutter = shutter_src.resize((S, S)).rotate(0)
    rng = random.Random(11)
    fams = {}  # name -> [layers]

    # F0 apartments: grilled windows, sunshades, AC units, balconies
    lays = []
    for variant in range(3):
        L = Layer(plaster)
        L.rect(0, 0, 1, 0.05, (170, 166, 160), WALL)            # slab line
        L.rect(0.2, 0.26, 0.8, 0.8, (120, 118, 112))             # frame
        L.glass(0.23, 0.29, 0.77, 0.77)
        L.grille(0.23, 0.29, 0.77, 0.77)
        L.rect(0.15, 0.8, 0.85, 0.86, (150, 146, 140), WALL)     # chajja sunshade
        if variant == 1:                                          # split AC unit
            L.rect(0.58, 0.08, 0.86, 0.24, (214, 212, 205))
            for i in range(6):
                L.rect(0.6, 0.1 + i * 0.022, 0.84, 0.11 + i * 0.022, (150, 150, 148))
        if variant == 2:                                          # balcony with railing
            L.rect(0.08, 0.05, 0.92, 0.1, (140, 136, 130), WALL)
            L.grille(0.08, 0.1, 0.92, 0.36, (52, 52, 54), 10)
        lays.append(L)
    fams["apartment"] = lays

    # F1 old Saddar stone (Jodhpur/Gizri stone), arched windows with wooden shutters
    lays = []
    for variant in range(2):
        L = Layer(stone)
        L.mask.paste(DETAIL, [0, 0, S, S])                       # stone keeps its own colour
        L.rect(0, 0, 1, 0.07, (176, 142, 92))
        L.rect(0.3, 0.2, 0.7, 0.72, (150, 120, 80))
        if variant == 0:
            L.rect(0.33, 0.22, 0.49, 0.7, (52, 96, 78))
            L.rect(0.51, 0.22, 0.67, 0.7, (52, 96, 78))
            for i in range(9):
                L.rect(0.33, 0.25 + i * 0.05, 0.67, 0.262 + i * 0.05, (40, 76, 62))
        else:
            L.glass(0.33, 0.22, 0.67, 0.7, (40, 44, 48))
        L.d.pieslice([int(0.3 * S), int(0.6 * S), int(0.7 * S) - 1, int(0.84 * S)], 0, 180, fill=(150, 120, 80))
        L.rect(0.26, 0.86, 0.74, 0.9, (176, 142, 92))
        lays.append(L)
    fams["stone"] = lays

    # F2 concrete blocks: ribbon windows
    lays = []
    for variant in range(2):
        L = Layer(plaster)
        L.rect(0, 0, 1, 0.08, (160, 156, 150), WALL)
        L.rect(0.0, 0.3, 1.0, 0.75, (96, 96, 96))
        L.glass(0.0, 0.33, 1.0, 0.72, (40, 50, 58))
        for x in (0.0, 0.5):
            L.rect(x, 0.33, x + 0.025, 0.72, (96, 96, 96))
        if variant == 1:
            L.rect(0, 0.08, 1, 0.12, (140, 136, 130), WALL)
            L.grille(0.0, 0.12, 1.0, 0.3, (60, 60, 62), 8)
        lays.append(L)
    fams["block"] = lays

    # F3 glass towers (Clifton / Shahrah-e-Faisal high-rises)
    lays = []
    for variant in range(2):
        L = Layer(plaster)
        tone = (52, 78, 88) if variant == 0 else (64, 72, 80)
        L.glass(0, 0.12, 1, 1, tone)
        L.rect(0, 0, 1, 0.12, (70, 76, 82))
        L.rect(0.0, 0.12, 0.02, 1, (150, 156, 160))
        L.rect(0.49, 0.12, 0.51, 1, (150, 156, 160))
        lays.append(L)
    fams["tower"] = lays

    # F4 bungalows (DHA / Clifton houses): big framed windows, boundary-wall feel
    lays = []
    for variant in range(2):
        L = Layer(plaster)
        L.rect(0, 0, 1, 0.04, (150, 146, 140), WALL)
        L.rect(0.15, 0.22, 0.85, 0.82, (236, 234, 228))
        L.glass(0.18, 0.25, 0.82, 0.79, (44, 52, 60))
        L.rect(0.49, 0.25, 0.51, 0.79, (236, 234, 228))
        if variant == 1:
            L.rect(0.1, 0.82, 0.9, 0.9, (120, 88, 60))           # wooden pelmet
        lays.append(L)
    fams["bungalow"] = lays

    # G0 shopfronts: signboard band + rolling shutter / open shop
    lays = []
    for variant in range(3):
        L = Layer(plaster)
        L.rect(0.02, 0.72, 0.98, 0.97, (235, 235, 235), SIGN)    # signboard, tinted per bay
        for i in range(rng.randint(3, 5)):                       # lettering-like strokes (no real text)
            x = 0.08 + i * 0.17
            L.d.rectangle([int(x * S), int(0.78 * S), int((x + 0.12) * S), int(0.9 * S)], fill=(70, 70, 70))
        L.rect(0.02, 0.66, 0.98, 0.72, (60, 60, 62))              # shutter box
        if variant == 0:                                          # closed shutter
            L.paste(shutter, 0.04, 0.0, 0.96, 0.66)
        elif variant == 1:                                        # half open
            L.paste(shutter, 0.04, 0.36, 0.96, 0.66)
            L.rect(0.04, 0.0, 0.96, 0.36, (34, 30, 28))
            for i in range(8):
                c = rng.choice([(180, 60, 50), (60, 120, 170), (210, 170, 60), (90, 150, 80), (200, 200, 190)])
                x = 0.06 + i * 0.11
                L.rect(x, 0.04, x + 0.08, rng.uniform(0.12, 0.3), c)
        else:                                                     # open, lit interior
            L.rect(0.04, 0.0, 0.96, 0.66, (70, 62, 54))
            L.glass(0.06, 0.04, 0.94, 0.62, (92, 84, 72))
        lays.append(L)
    fams["shop"] = lays

    # photo tiles from assets/ref/facades replace the painted ones where they exist
    from photo_facades import photo_layers
    fams.update(photo_layers(S, Layer))

    names = list(fams)
    order, meta = [], {"size": S, "families": {}}
    for i, n in enumerate(names):
        meta["families"][n] = {"index": i, "base": len(order), "count": len(fams[n])}
        order += fams[n]
    arr = np.stack([np.asarray(L.rgba(), np.uint8) for L in order])  # (layers, S, S, 4), row 0 = floor
    (OUT / "facades.bin").write_bytes(arr.tobytes())
    meta["layers"] = len(order)
    (OUT / "facades.json").write_text(json.dumps(meta, indent=1))
    # human preview (flipped so it looks upright)
    prev = Image.new("RGB", (S * len(order), S))
    for i, L in enumerate(order):
        prev.paste(L.rgb.transpose(Image.FLIP_TOP_BOTTOM), (i * S, 0))
    prev.save(OUT / "facades_preview.jpg", quality=85)
    return meta


# --------------------------------------------------------------- foliage
def leaf_card():
    """Alpha-cut canopy CARD: a ragged clump of individual leaves on transparent background, densest in the
    middle and sparse at the edges so scattered quads build a soft, real tree silhouette (neem / peepal)."""
    rng = random.Random(5)
    W = 512
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = W / 2
    for _ in range(2600):
        # radial falloff: most leaves near the centre, few at the rim -> ragged alpha edge
        rad = (rng.random() ** 0.62) * (W * 0.49)
        ang = rng.uniform(0, 2 * math.pi)
        x, y = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
        edge = rad / (W * 0.49)
        g = rng.randint(96, 176) - int(edge * 26)                 # rim leaves a touch darker
        col = (int(g * 0.52 + rng.randint(-10, 10)), g, int(g * 0.30), 255)
        s = rng.uniform(7, 15) * (1.0 - edge * 0.35)
        la = rng.uniform(0, math.pi)
        pts = [(x + math.cos(la) * s, y + math.sin(la) * s),
               (x + math.cos(la + 1.9) * s * 0.42, y + math.sin(la + 1.9) * s * 0.42),
               (x - math.cos(la) * s, y - math.sin(la) * s),
               (x + math.cos(la - 1.9) * s * 0.42, y + math.sin(la - 1.9) * s * 0.42)]
        d.polygon(pts, fill=col)
    im.save(OUT / "leaves.png", optimize=True)


def grass_card():
    """Alpha-cut tuft of grass blades rising from the bottom edge, for scattered grass quads."""
    rng = random.Random(8)
    W, H = 256, 256
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(46):
        bx = rng.uniform(10, W - 10)
        bl = rng.uniform(H * 0.45, H * 0.95)
        lean = rng.uniform(-0.28, 0.28)
        wdt = rng.uniform(2.6, 4.6)
        g = rng.randint(120, 185)
        base = (int(g * 0.46), int(g * 0.66), int(g * 0.26), 255)
        tip = (int(g * 0.64), g, int(g * 0.34), 255)
        steps = 10
        prev = (bx, H)
        for i in range(1, steps + 1):
            t = i / steps
            x = bx + lean * bl * (t ** 1.4)
            yv = H - bl * t
            w = max(1.0, wdt * (1 - t))
            col = tuple(int(base[j] + (tip[j] - base[j]) * t) for j in range(4))
            d.line([prev, (x, yv)], fill=col, width=int(round(w)))
            prev = (x, yv)
    im.save(OUT / "grass.png", optimize=True)


def frond_card():
    """Coconut / date palm frond: central rib with drooping leaflets, alpha cut-out."""
    W, H = 128, 512
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(70):
        t = i / 70
        y = 8 + t * (H - 16)
        L = (W / 2 - 4) * math.sin(math.pi * min(1, t * 1.15)) * (1 - t * 0.3)
        g = int(100 + 40 * t)
        for sgn in (-1, 1):
            d.line([(W / 2, y), (W / 2 + sgn * L, y + 18 + 10 * t)], fill=(int(g * 0.6), g, int(g * 0.3), 255), width=3)
    d.line([(W / 2, 0), (W / 2, H)], fill=(120, 110, 60, 255), width=4)
    im.save(OUT / "frond.png", optimize=True)


def water_normal():
    """Tileable ocean normal map from filtered noise (periodic by construction)."""
    N = 512
    rng = np.random.default_rng(2)
    k = np.fft.fftfreq(N)[:, None] ** 2 + np.fft.fftfreq(N)[None, :] ** 2
    spec = (rng.normal(size=(N, N)) + 1j * rng.normal(size=(N, N))) * np.exp(-k * 900) * (k > 0) / (k + 1e-4) ** 0.6
    h = np.real(np.fft.ifft2(spec))
    h = (h - h.mean()) / h.std()
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    nrm = np.dstack([-gx * 1.5, -gy * 1.5, np.ones_like(h)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    Image.fromarray(((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save(OUT / "water_n.jpg", quality=92)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    shutter = pbr_sets()
    meta = facades(shutter)
    leaf_card()
    grass_card()
    frond_card()
    water_normal()
    (OUT / "CREDITS.txt").write_text(
        "PBR textures: ambientCG.com (CC0): " + ", ".join(sorted(set(PBR.values()) | {"Plaster001", "CorrugatedSteel009"})) +
        ".\nFacades, foliage cards, pavement slabs and water normals: generated by tools/map/textures.py.\n")
    print("textures ->", OUT, "| facade families:", list(meta["families"]))


if __name__ == "__main__":
    main()
