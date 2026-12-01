"""Make background showing through gaps (between gate bars, inside grilles) transparent in a cut-out.

Apple's subject lifting keeps enclosed background as part of the subject, and TRELLIS then builds it
as a solid white panel. Pixels that are pure background white (bright, colourless) become alpha 0.

  tools/.venv/bin/python tools/props/clear_holes.py assets/ref/props/gate.png [--min 236]
"""
import argparse

import numpy as np
from PIL import Image
from scipy import ndimage

ap = argparse.ArgumentParser()
ap.add_argument("png")
ap.add_argument("--min", type=int, default=236, help="darkest channel value still counted as background white")
a = ap.parse_args()
im = np.asarray(Image.open(a.png).convert("RGBA")).copy()
rgb = im[..., :3].astype(int)
bg = (rgb.min(2) >= a.min) & (rgb.max(2) - rgb.min(2) <= 12)
bg = ndimage.binary_opening(bg, iterations=1)          # ignore single bright specks on the object
before = int((im[..., 3] > 0).sum())
im[bg, 3] = 0
print(f"{a.png}: cleared {int(bg.sum()):,} background pixels ({(1 - (im[..., 3] > 0).sum() / before) * 100:.1f}% of the cut-out)")
Image.fromarray(im).save(a.png)
