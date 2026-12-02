"""Lay the Jinnistan world out on Pakistan's real shape -> tools/mapplan/geo.js (window.GEO).
Real lon/lat are scaled down (S metres of game world per degree) around Karachi, so every city sits in its real
direction and the cities are several km apart (time for streaming). Karachi stays the magnified city it is.
Playable land = Karachi + city boxes + a 600 m road strip between them; mountains / forests / deserts are scenery
(seen from the roads, not walkable, very cheap) and do not count toward the 100 km² cap."""
import json, math
from pathlib import Path
from shapely.geometry import LineString, Polygon, box
R = Path(__file__).resolve().parents[2]; H = Path(__file__).parent
K = json.loads((R / "build/mapplan/karachi.json").read_text())
emp = next(l for l in K["landmarks"] if l["name"] == "Empress Market")
S = 1800.0                                      # game metres per degree north of Karachi (shape simplified, not exact)
LON0, LAT0 = 67.0295, 24.8625                   # Empress Market
LATTOP, LATBOT = 25.0, 23.6                     # Karachi's north edge / the southernmost coast
fx0, fy0, fx1, fy1 = K["frame"]
kframe = box(fx0, fy0, fx1, fy1)
def piece(v, v0, brk, s_lo, s_hi):
    """distance from v0 in metres: s_lo per degree up to brk, s_hi beyond (the plains squeezed harder than the north)"""
    d = v - v0
    if (brk - v0) * d <= 0 or abs(d) <= abs(brk - v0):
        return d * s_lo
    return (brk - v0) * s_lo + (v - brk) * s_hi
SP, SN = 1100.0, 2000.0                         # plains (Sindh, Punjab, Balochistan) / north (Lahore–Islamabad, mountains)
def P(lon, lat):
    """north of Karachi: plains squeezed, north kept roomier; south of Karachi's north edge: squeezed into the Karachi frame"""
    e = emp["e"] + piece(lon, LON0, 72.5, SP, SN)
    s_ = fy0 - piece(lat, LATTOP, 31.5, SP, SN) if lat >= LATTOP else fy0 + (LATTOP - lat) / (LATTOP - LATBOT) * (fy1 - fy0)
    return [round(e), round(s_)]

# rough outline of Pakistan incl. AJK and Gilgit-Baltistan (lon, lat), clockwise from Jiwani
OUT = [(61.6, 25.2), (62.3, 25.1), (63.5, 25.2), (64.7, 25.25), (66.2, 25.4), (66.7, 24.95), (67.2, 24.75), (67.5, 24.1), (68.2, 23.7),
       (68.8, 23.9), (69.5, 24.3), (70.5, 24.4), (71.0, 24.7), (70.9, 25.7), (70.3, 26.4), (70.2, 27.0), (70.8, 27.8), (71.9, 28.0),
       (72.9, 29.0), (73.4, 29.9), (74.0, 30.4), (74.6, 31.0), (74.6, 31.9), (75.3, 32.3), (74.7, 32.8), (74.2, 33.4), (74.2, 33.8),
       (74.5, 34.0), (74.1, 34.6), (74.6, 34.8), (75.6, 34.7), (76.5, 35.0), (77.8, 35.5), (77.0, 36.0), (75.8, 36.8), (75.0, 37.05),
       (74.5, 37.1), (73.7, 36.9), (72.5, 36.8), (71.5, 36.5), (71.2, 36.0), (71.6, 35.4), (71.1, 34.6), (70.0, 34.0), (69.9, 33.1),
       (69.3, 32.5), (69.3, 31.9), (68.6, 31.7), (67.7, 31.5), (66.9, 31.2), (66.3, 30.3), (66.2, 29.8), (64.5, 29.6), (63.0, 29.5),
       (61.5, 29.6), (62.5, 28.3), (63.3, 27.2), (62.8, 26.6), (61.8, 26.2), (61.6, 25.2)]
PROV = [("Balochistan", 65.3, 28.3), ("Sindh", 68.9, 26.2), ("Punjab", 72.6, 30.6), ("Khyber Pakhtunkhwa", 71.7, 34.1),
        ("Islamabad", 73.05, 33.85), ("Azad Kashmir", 73.75, 34.25), ("Gilgit-Baltistan", 75.2, 35.9)]
# where each region box is centred (real place); size stays as in plan.js
CENTRE = {"lahore": (74.33, 31.55), "islamabad": (73.05, 33.69), "kashmir": (73.95, 34.65), "hunza": (74.70, 36.32), "balochistan": (65.45, 25.45)}
SIZE = {"lahore": (2200, 2200), "islamabad": (2000, 1870), "kashmir": (2280, 2770), "hunza": (3000, 2700), "balochistan": (3020, 2700)}
regions = {}
for k, (lo, la) in CENTRE.items():
    c = P(lo, la); w, h = SIZE[k]
    regions[k] = [c[0] - w // 2, c[1] - h // 2, c[0] + w // 2, c[1] + h // 2]
# keep every pair of places at least GAP apart (time to stream the next one; hills / forest fill the gap):
# later regions are pushed away from whatever they crowd, Karachi / Lahore / Islamabad stay where geography puts them
GAP = 2000
fixed = {"karachi": [fx0, fy0, fx1, fy1]}
for _ in range(60):
    moved = False
    for k in ("islamabad", "kashmir", "hunza", "balochistan"):
        r = regions[k]
        for o, q in list(regions.items()) + list(fixed.items()):
            if o == k:
                continue
            if box(*r).distance(box(*q)) < GAP:
                c1 = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2); c2 = ((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
                dx, dy = c1[0] - c2[0], c1[1] - c2[1]; n = math.hypot(dx, dy) or 1
                st_ = 150
                r = [r[0] + dx / n * st_, r[1] + dy / n * st_, r[2] + dx / n * st_, r[3] + dy / n * st_]; moved = True
        regions[k] = [round(v) for v in r]
    if not moved:
        break
# Balochistan coast must sit west of Karachi: push it clear of the Karachi frame
b = regions["balochistan"]
if b[2] > fx0 - 400:
    d = b[2] - (fx0 - 400); regions["balochistan"] = [b[0] - d, b[1], b[2] - d, b[3]]

WID = {1: 600, 2: 500}
ROADS = [  # name, kind, phase, lon/lat points (real route, simplified)
    ("Karachi–Lahore motorway (M-9 / M-5 style)", "motorway", 1, [(67.15, 25.05), (68.37, 25.40), (68.86, 27.70), (70.20, 28.90), (71.47, 30.16), (73.10, 31.20), (74.20, 31.50)]),
    ("Lahore–Islamabad motorway (M-2 style, Salt Range)", "motorway", 1, [(74.30, 31.62), (73.60, 32.10), (72.95, 32.55), (72.75, 32.85), (72.90, 33.30), (73.00, 33.62)]),
    ("Karakoram Highway", "highway", 2, [(73.10, 33.78), (73.20, 34.15), (72.95, 34.85), (73.60, 35.40), (74.30, 35.75), (74.65, 36.20)]),
    ("Neelum valley road", "highway", 2, [(73.12, 33.75), (73.47, 34.37), (73.80, 34.55)]),
    ("Makran Coastal Highway", "highway", 2, [(66.70, 25.00), (66.10, 25.40), (65.70, 25.45)])]
roads, strips = [], []
for n, kind, ph, ll in ROADS:
    pts = [P(*q) for q in ll]
    L = LineString(pts)
    inside = [Polygon(box(*regions[k])) for k in regions] + [kframe]
    outside = L
    for g in inside:
        outside = outside.difference(g)
    km2 = outside.length * WID[ph] / 1e6
    roads.append(dict(n=n, kind=kind, phase=ph, pts=pts, km2=round(km2, 2), wid=WID[ph], len_km=round(outside.length / 1000, 1)))
RIVERS = [
    ("Indus", 1, 160, [(67.55, 24.15), (68.20, 25.10), (68.37, 25.45), (68.86, 27.70), (69.70, 28.40), (70.40, 28.95), (70.90, 31.80), (71.50, 32.95), (72.25, 33.90), (72.70, 34.10), (72.95, 34.90), (74.10, 35.40), (74.60, 35.70), (75.60, 35.30), (76.80, 34.90)]),
    ("Jhelum", 1, 70, [(73.47, 34.37), (73.50, 33.30), (73.00, 32.60), (72.10, 31.30), (71.80, 31.15)]),
    ("Chenab", 1, 70, [(74.65, 32.60), (73.80, 32.20), (73.00, 31.60), (71.80, 30.80), (71.40, 29.40)]),
    ("Ravi", 1, 60, [(74.70, 32.10), (74.30, 31.62), (73.30, 31.10), (72.00, 30.80)]),
    ("Sutlej", 1, 60, [(74.60, 30.95), (73.30, 30.10), (72.00, 29.60), (71.10, 29.30)]),
    ("Kabul", 2, 60, [(71.00, 34.10), (71.70, 34.00), (72.25, 33.90)]),
    ("Neelum", 2, 60, [(74.50, 34.80), (74.00, 34.70), (73.47, 34.37)]),
    ("Hunza", 2, 60, [(74.90, 36.60), (74.75, 36.30), (74.40, 35.95), (74.30, 35.85)])]
rivers = [dict(n=n, phase=ph, w=w, pts=[P(*q) for q in ll]) for n, ph, w, ll in RIVERS]
# scenery: seen from the road, not walkable. kind -> colour in the page
TERR = [
    ("Karakoram & Himalaya (snow peaks)", "snow", [(71.5, 36.3), (73.5, 36.8), (75.0, 37.0), (76.5, 36.0), (77.6, 35.5), (76.0, 35.0), (74.8, 35.1), (73.4, 35.5), (72.0, 35.6)]),
    ("Hindu Kush & Swat mountains (forest)", "mountain", [(71.1, 34.7), (71.7, 35.5), (72.9, 35.4), (73.2, 34.8), (72.4, 34.4)]),
    ("Kashmir pine forest", "forest", [(73.4, 34.0), (74.1, 33.9), (74.5, 34.4), (74.2, 34.9), (73.5, 34.8)]),
    ("Margalla Hills (forest)", "forest", [(72.80, 33.74), (73.35, 33.74), (73.40, 33.86), (72.85, 33.86)]),
    ("Salt Range (rocky hills)", "mountain", [(71.70, 32.45), (72.40, 32.55), (73.40, 32.75), (73.45, 32.95), (72.60, 32.95), (71.75, 32.75)]),
    ("Changa Manga forest", "forest", [(73.90, 30.98), (74.08, 30.98), (74.08, 31.16), (73.90, 31.16)]),
    ("Sulaiman Range", "mountain", [(69.2, 29.6), (70.2, 29.9), (70.4, 31.4), (69.6, 32.2), (69.3, 31.0)]),
    ("Kirthar Range", "mountain", [(66.9, 25.7), (67.5, 25.9), (67.8, 27.3), (67.3, 27.6), (66.9, 26.6)]),
    ("Balochistan plateau (desert hills)", "desert", [(62.2, 26.5), (65.5, 26.0), (66.6, 27.5), (66.6, 30.0), (63.0, 29.3), (61.7, 29.4)]),
    ("Thar desert", "desert", [(69.6, 24.5), (70.9, 24.8), (70.8, 25.9), (70.2, 26.6), (69.6, 26.0)]),
    ("Punjab farmland & canals", "farm", [(71.0, 29.3), (73.0, 29.3), (74.4, 30.8), (74.4, 31.9), (73.0, 32.4), (71.6, 31.6)])]
terrain = [dict(n=n, kind=k, pts=[P(*q) for q in ll]) for n, k, ll in TERR]
STOPS = [("Toll plaza & trumpet interchange", 67.75, 25.22, "Motorway starts: toll booths, green signs, a trumpet interchange.", 1),
         ("Indus bridge near Hyderabad", 68.37, 25.43, "Long multi-span concrete bridge over the wide brown Indus.", 1),
         ("Sukkur on the Indus", 68.86, 27.70, "Barrage gates across the river and old bridges beside it.", 1),
         ("Canal country near Multan", 71.47, 30.16, "Brick-lined canals, mud-plaster farm houses, wheat and sugarcane.", 1),
         ("Changa Manga forest", 74.00, 31.07, "Large planted forest right beside the motorway near Lahore.", 1),
         ("Salt Range climb (Kallar Kahar)", 72.80, 32.80, "Motorway climbs rocky hills: rock cuttings, hairpin carriageways, a long viaduct.", 1),
         ("Jhelum river bridge", 73.00, 32.62, "Motorway bridge over the Jhelum.", 1)]
stops = [dict(n=n, at=P(lo, la), a=a, phase=ph, own=True) for n, lo, la, a, ph in STOPS]
# the coast must hold all of Karachi: grow the country outline round the city's built land (shape stays stylised)
from shapely.ops import unary_union
kl = unary_union([box(c[0], c[1], c[0] + K["chunk"], c[1] + K["chunk"]) for c in K["chunks"]]).buffer(700, join_style="mitre").buffer(-400, join_style="mitre")
land = Polygon([P(*q) for q in OUT]).buffer(0).union(kl).union(unary_union([box(*r).buffer(600, join_style="mitre") for r in regions.values()])).buffer(150).buffer(-150)
if land.geom_type != "Polygon":
    land = max(land.geoms, key=lambda g: g.area)
outline = [[round(x), round(y)] for x, y in land.simplify(60).exterior.coords]
geo = dict(scale=[SP, SN], stops=stops, outline=outline, provinces=[dict(n=n, at=P(lo, la)) for n, lo, la in PROV],
           regions=regions, roads=roads, rivers=rivers, terrain=terrain)
(H / "geo.js").write_text("window.GEO = " + json.dumps(geo) + ";\n")
c = {k: [(v[0] + v[2]) / 2, (v[1] + v[3]) / 2] for k, v in regions.items()}
d = lambda a, b: math.dist(c[a], c[b]) / 1000
print("Lahore–Islamabad", round(d("lahore", "islamabad"), 1), "km;  Karachi–Lahore", round(math.dist(c["lahore"], [emp["e"], emp["s"]]) / 1000, 1), "km")
for r in roads: print(r["n"], r["len_km"], "km outside cities ->", r["km2"], "km²")
print("outline span km", round((max(p[0] for p in geo["outline"]) - min(p[0] for p in geo["outline"])) / 1000, 1), "x", round((max(p[1] for p in geo["outline"]) - min(p[1] for p in geo["outline"])) / 1000, 1))
