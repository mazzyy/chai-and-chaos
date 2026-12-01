"""Cut realistic shop signboards out of the 4 x 4 sheets in assets/ref/signs/ and build the game atlas.

  tools/.venv/bin/python tools/props/cut_signs.py

- sheets: assets/ref/signs/sheet_20.png, sheet_21.png, sheet_22.png (signs 1-16, 17-32, 33-48, in the
  order of tools/props/signs.json); each cell = a strip of wall, then the board, then a label row
- every board is found automatically, cropped, and real brand logos are inpainted away (BRANDS below:
  the game uses fictional shops only)
- writes assets/ref/signs/sign_NN.png (512 x 128) and assets/game/textures/signs.jpg (4 x 16 atlas)
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "assets" / "ref" / "signs"
SHEETS = ["sheet_20.png", "sheet_21.png", "sheet_22.png"]
CW, CH = 512, 128
# sign number -> boxes (x0, y0, x1, y1 in the 512 x 128 board) holding real brand logos
BRANDS = {
    3: [(88, 84, 448, 110)],      # phone brand logos strip
    9: [(0, 6, 72, 84)],          # camera-film logo
    16: [(0, 60, 114, 118)],      # branded paint cans
    20: [(462, 12, 508, 120)],    # cola bottle
    29: [(294, 76, 490, 114)],    # mobile network logos
    36: [(436, 8, 510, 124)],     # mobile network logos
}


def fill_box(img, box, rng):
    """Replace a box with the board paint around it: per row, blend the colours just left and right of
    the box (or the side that exists), plus grain like the surrounding paint."""
    x0, y0, x1, y1 = box
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    a = img.astype(np.float32)
    lx, rx = max(0, x0 - 8), min(W, x1 + 8)
    left = a[y0:y1, lx:x0].mean(1) if x0 - lx >= 3 else None
    right = a[y0:y1, x1:rx].mean(1) if rx - x1 >= 3 else None
    if left is None and right is None:
        return img
    left = right if left is None else left
    right = left if right is None else right
    t = np.linspace(0, 1, x1 - x0)[None, :, None]
    fill = left[:, None, :] * (1 - t) + right[:, None, :] * t
    ring = np.concatenate([a[y0:y1, lx:x0].reshape(-1, 3), a[y0:y1, x1:rx].reshape(-1, 3)])
    grain = rng.normal(0, 1, fill.shape[:2] + (1,)) * min(float(ring.std(0).mean()), 12.0) * 0.4
    a[y0:y1, x0:x1] = fill + grain
    out = a.clip(0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(out, (5, 5), 0)
    edge = np.zeros((H, W), np.float32)
    edge[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = 1
    edge[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = 0
    return (out * (1 - edge[..., None]) + blur * edge[..., None]).astype(np.uint8)


def cells(sheet):
    a = np.asarray(sheet, np.float32)
    H, W = a.shape[:2]
    white = (a.mean(2) > 225) & (a.max(2) - a.min(2) < 25)

    def runs(frac, minlen):
        out, i, n = [], 0, len(frac)
        while i < n:
            if frac[i] < 0.5 + 0.1 * (minlen > 100):
                j = i
                while j < n and frac[j] < 0.5 + 0.1 * (minlen > 100):
                    j += 1
                if j - i > minlen:
                    out.append((i, j))
                i = j
            i += 1
        return out
    for x0, x1 in runs(white.mean(0), 300):
        for y0, y1 in runs(white[:, x0 + 20:x1 - 20].mean(1), 60):
            prof = a[y0:y1, x0 + 10:x1 - 10].mean(1)
            d = np.abs(np.diff(prof, axis=0)).sum(1)
            top = 4 + int(np.argmax(d[3:int((y1 - y0) * 0.5)]))
            yield (y0, x0), (x0, y0 + top, x1, y1)        # grid cell (row top, column) for ordering


def main():
    boards = []
    for name in SHEETS:
        sheet = Image.open(REF / name).convert("RGB")
        found = sorted(cells(sheet), key=lambda c: (round(c[0][0] / 60), c[0][1]))
        assert len(found) == 16, (name, len(found))
        boards += [sheet.crop(b).resize((CW, CH), Image.LANCZOS) for _, b in found]
    atlas = Image.new("RGB", (4 * CW, 16 * CH), (40, 40, 40))
    for i, b in enumerate(boards):
        k = i + 1
        img = np.asarray(b).copy()
        if k in BRANDS:
            rng = np.random.default_rng(k)
            for box in BRANDS[k]:
                img = fill_box(img, box, rng)
        out = Image.fromarray(img)
        out.save(REF / f"sign_{k:02d}.png")
        atlas.paste(out, ((i % 4) * CW, (i // 4) * CH))
    atlas.save(ROOT / "assets" / "game" / "textures" / "signs.jpg", quality=90)
    print(f"{len(boards)} signs -> assets/game/textures/signs.jpg")


if __name__ == "__main__":
    main()
