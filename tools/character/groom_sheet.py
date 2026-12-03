"""Contact sheet of groom sweep renders (front over side) next to the face-C photo halves.
Usage: groom_sheet.py <out_dir> <photo_sheet.png> <out.png> <tag> [<tag> ...]   (tag = groom_<Slot>_<Item>)"""
import sys, struct, numpy as np, cv2
od, photo, out, tags = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]


def rgba(p):
    b = open(p, "rb").read(); w, h = struct.unpack("<II", b[:8])
    return cv2.cvtColor(np.frombuffer(b[8:], np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)


T = 360
cell = lambda im: cv2.resize(im, (T, T), interpolation=cv2.INTER_AREA)
sh = cv2.imread(photo); hw = sh.shape[1] // 2
cols = [np.vstack([cell(sh[60:827, 60:827]), cell(cv2.flip(sh[60:827, hw + 60:hw + 827], 1))])]
names = ["photo"]
for t in tags:
    f = rgba(f"{od}/{t}.rgba")[120:900, 122:902]
    s = rgba(f"{od}/{t}_side.rgba")[120:900, 200:980]
    cols.append(np.vstack([cell(f), cell(s)])); names.append(t.split("_", 2)[2])
img = np.hstack(cols)
for i, n in enumerate(names):
    cv2.putText(img, n, (i * T + 8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
cv2.imwrite(out, img)
print("wrote", out, img.shape)
