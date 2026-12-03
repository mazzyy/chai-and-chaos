"""Measure the hero's side profile from the face sheet (right half = profile looking left).

Writes build/character/profile.json: the silhouette front edge (x per row, pixels) and key heights,
plus a debug overlay PNG. Usage: python measure_profile.py <face_sheet.png> <out_dir>
"""
import json, sys, os
import numpy as np, cv2

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
img = cv2.imread(src)
h, w = img.shape[:2]
prof = img[:, w // 2:].copy()

# background = plain grey; sample the right/top border
border = np.concatenate([prof[:10].reshape(-1, 3), prof[:, -10:].reshape(-1, 3)])
bg = np.median(border, axis=0)
diff = np.abs(prof.astype(int) - bg).sum(2)
hsv = cv2.cvtColor(prof, cv2.COLOR_BGR2HSV)
fg = ((diff > 40) | (hsv[..., 1] > 40)).astype(np.uint8)
fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
n, lab, stats, _ = cv2.connectedComponentsWithStats(fg)
big = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
fg = (lab == big).astype(np.uint8)

# front edge = leftmost foreground pixel per row
edge = np.full(h, -1)
for y in range(h):
    xs = np.where(fg[y])[0]
    if len(xs): edge[y] = xs[0]
rows = np.where(edge >= 0)[0]
top = rows.min()

# skin vs hair: hair is dark; find where the front edge pixel stops being dark (forehead start)
def dark(y):
    x = edge[y]
    patch = prof[y, x + 3:x + 14]
    return patch.mean() < 75
ys = [y for y in rows if edge[y] >= 0]
# forehead skin starts where 20 consecutive edge rows are not hair
hair_end = next(y for y in ys if y > top + 20 and all(not dark(yy) for yy in range(y, y + 20)))

# nose tip = most forward (min x) point between forehead and ~60% of image height
seg = [(edge[y], y) for y in ys if hair_end < y < int(h * 0.75)]
nose_x, nose_y = min(seg)
# chin: below nose, the local min x after the lips (lips ~ nose_y+60..)
below = [(edge[y], y) for y in ys if nose_y + 30 < y < int(h * 0.8)]
# deepest point (max x) between nose and chin = subnasale/mouth corner region, then chin = min x after it
xs_b = np.array([b[0] for b in below]); yb = np.array([b[1] for b in below])
# chin: most forward point in lower 40% of the below-segment
lower = len(below) * 2 // 5
ci = lower + int(np.argmin(xs_b[lower:]))
chin_x, chin_y = xs_b[ci], yb[ci]
# neck: where the edge turns sharply back (x jumps > 40px within 15 rows) below the chin
neck_y = next((y for y in ys if y > chin_y + 5 and edge[y] - chin_x > 60), chin_y + 40)
# glabella/nasion: deepest point (max x) between hair_end and nose tip
up = [(edge[y], y) for y in ys if max(hair_end, nose_y - 170) < y < nose_y - 50]
nasion_x, nasion_y = max(up)

sub = [(edge[y], y) for y in ys if nose_y + 10 < y < nose_y + 60]
sub_x, sub_y = max(sub)
lipz = [(edge[y], y) for y in ys if sub_y + 5 < y < chin_y - 25]
lip_x, lip_y = min(lipz)
mento = [(edge[y], y) for y in ys if lip_y + 10 < y < chin_y]
ment_x, ment_y = max(mento)
key = dict(subnasale=[int(sub_x), int(sub_y)], lips_front=[int(lip_x), int(lip_y)], mentolabial=[int(ment_x), int(ment_y)],
           top=int(top), forehead_hairline=int(hair_end), nasion=[int(nasion_x), int(nasion_y)],
           nose_tip=[int(nose_x), int(nose_y)], chin=[int(chin_x), int(chin_y)], neck_y=int(neck_y),
           image_h=h, half_w=w // 2)
json.dump(dict(key=key, edge=[int(e) for e in edge]), open(os.path.join(out, "profile.json"), "w"))

dbg = prof.copy()
for y in rows:
    dbg[y, max(edge[y] - 1, 0):edge[y] + 2] = (0, 0, 255)
for name, (x, y) in dict(nasion=(nasion_x, nasion_y), nose=(nose_x, nose_y), sub=(sub_x, sub_y), lip=(lip_x, lip_y), ment=(ment_x, ment_y), chin=(chin_x, chin_y)).items():
    cv2.circle(dbg, (int(x), int(y)), 7, (0, 255, 0), 2)
    cv2.putText(dbg, name, (int(x) + 10, int(y)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 140, 0), 2)
for name, y in dict(hairline=hair_end, neck=neck_y).items():
    cv2.line(dbg, (0, int(y)), (60, int(y)), (255, 0, 0), 2)
    cv2.putText(dbg, name, (5, int(y) - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
cv2.imwrite(os.path.join(out, "profile_debug.png"), dbg)
print(json.dumps(key))
