"""The owner's billboard posters (assets/staging/hero/user/posters, sorted by name) -> poster sheet
assets/staging/hero/tex/poster3_c.jpg: 2 columns x 12 rows, each cell 2048 x 683 (3:1). A poster that is not 3:1 (the 3P one,
2:1) sits in the middle of its cell; billboards show only that part (billboard_kit.PART). Cells 0..11 = ads used everywhere,
12 = 3P party, 13 = QM (each used once only); room for 24."""
from pathlib import Path
from PIL import Image, ImageFilter
R = Path(__file__).resolve().parents[2]; U = R / "assets/staging/hero/user/posters"
W, H, COLS, ROWS = 4096, 8192, 2, 12
A = Image.new("RGB", (W, H), (20, 20, 20))
for k, f in enumerate(sorted(U.glob("*.webp")) + sorted(U.glob("*.png"))):
    im = Image.open(f).convert("RGB")
    x0, y0, x1, y1 = (k % COLS) * W // COLS, (k // COLS) * H // ROWS, (k % COLS + 1) * W // COLS, (k // COLS + 1) * H // ROWS
    cw, ch = x1 - x0, y1 - y0
    if abs(im.width / im.height - cw / ch) < .15:
        A.paste(im.resize((cw, ch), Image.LANCZOS), (x0, y0))
    else:                                                      # other shape: blurred fill behind, picture centred
        A.paste(im.resize((cw, ch)).filter(ImageFilter.GaussianBlur(30)), (x0, y0))
        w = int(ch * im.width / im.height)
        A.paste(im.resize((w, ch), Image.LANCZOS), (x0 + (cw - w) // 2, y0))
        print("part", k, round((cw - w) / 2 / cw, 4))
    print(k, f.name, im.size)
A.save(R / "assets/staging/hero/tex/poster3_c.jpg", quality=92)
