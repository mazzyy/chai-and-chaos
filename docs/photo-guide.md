# Photo guide: what to shoot (or generate) for realistic Karachi

Two kinds of images feed the game:

- **Facade photos** become the textures on every building (the "photo stuck on the building" look).
- **Object photos** go into TRELLIS, which turns one photo into a 3D model (~49 min per object on the Air).

Drop files here (create the folders):

```
assets/ref/facades/<style>_<n>.jpg     e.g. assets/ref/facades/saddar-stone_1.jpg
assets/ref/props/<id>.png              e.g. assets/ref/props/charpai.png
assets/ref/landmarks/<name>_<n>.jpg    e.g. assets/ref/landmarks/frere-hall_front.jpg
```

Send 2–3 options per item when you can; I pick the cleanest.

---

## 1. Facades (building textures)

### How to shoot

- **Straight on.** Stand directly in front, phone upright and level, 1x lens (not wide). Step back
  rather than tilting the phone up. Small leftover tilt is fine, I straighten it.
- **Even light.** Cloudy day, or the side of the street in shade. Avoid hard sun and deep shadows across the wall.
- **Clear view.** No people, cars, bikes or wires crossing the wall if you can manage it. Don't include
  people's faces or number plates.
- **Coverage.** At least **one full storey and 3 windows wide**. A whole building front is even better.
  Then one **close-up of a single window**, one of the **front door** and one of the **ground floor / shopfront**.
- **Highest resolution** your phone offers, no filters, no portrait mode.
- Readable shop names or brand logos are fine to shoot. I'll blur or replace them, since the game can't use real brands.

### Shot list (priority order)

| # | File name | What | Where it looks like this |
| --- | --- | --- | --- |
| 1 | `saddar-stone` | Old yellow-stone colonial building, arched windows, wooden shutters, balconies | Saddar, Burns Road, around Empress Market, M.A. Jinnah Road |
| 2 | `apartment` | 4–6 storey apartment block: plaster wall, window grilles, AC units, small balconies, maybe laundry | Saddar back streets, Gulshan, Nazimabad, PECHS |
| 3 | `shopfront` | Ground floor row of shops: rolling shutters (open and closed), signboards, awnings | Saddar, Tariq Road, Burns Road |
| 4 | `bungalow` | DHA / Clifton house front: white or cream plaster, big windows, boundary wall and metal gate | DHA, Clifton |
| 5 | `block` | Plain concrete office / commercial building with horizontal window bands | Shahrah-e-Faisal, I.I. Chundrigar Road |
| 6 | `tower` | Glass high-rise, one section of the facade (a few floors) | Clifton, Shahrah-e-Faisal |
| 7 | `roof` | A rooftop seen from above or from a neighbouring roof: tanks, stair room, parapet, dish | any |

### Ground (optional, nice to have)

`footpath` (pavement tiles), `road` (asphalt with dust and patches), `beach` (Sea View sand), `kerb`
(painted black-and-yellow kerb). Shoot **straight down** from standing height, even light, no shadow of yourself.

---

## 2. Objects for TRELLIS (3D models)

### How to shoot

- **One object**, the whole thing in frame, filling about 70–80% of the picture.
- **3/4 view from slightly above** (stand at a corner, about 30° above the object), not dead side-on.
- **Plain background** if you can (wall, sky, sheet). Even light, sharp focus, no people.
- **Best: remove the background yourself** before sending. On iPhone, long-press the object in Photos
  and choose **Copy Subject / Share** to get a PNG with transparency; on the Mac, open it in Preview and
  use **Tools → Remove Background**. Transparent PNGs skip TRELLIS's own background remover, whose
  licence (RMBG-2.0) doesn't allow commercial use, so this keeps a Steam release clean.

### Shot list (priority order, each ≈ 49 min of TRELLIS time)

| # | File name | Object | Used for |
| --- | --- | --- | --- |
| 1 | `chai-stall` | Chai dhaba counter / tea stall with kettle | street corners, gameplay landmark |
| 2 | `charpai` | Woven rope bed with wooden legs | outside shops and houses |
| 3 | `food-cart` | Bun kebab or ganne ka ras (sugarcane juice) cart | Burns Road feel |
| 4 | `plastic-chair` | White or green plastic chair (and `plastic-table`) | dhabas, roofs |
| 5 | `pmt-transformer` | K-Electric pole-mounted transformer / electric pole with wires | every street |
| 6 | `dish-antenna` | Rooftop satellite dish | roofs |
| 7 | `street-light` | Karachi street light pole (single or double arm) | replaces the simple pole |
| 8 | `tomb-panel` | Chaukhandi-style carved stone tomb (or a photo of one panel) | haunted graveyard |
| 9 | `rickshaw` | Auto rickshaw, parked (only if you want parked vehicles back as props) | street props |

### Characters (later, needs a rig after TRELLIS)

`player-front`: one person, **full body, facing the camera, arms held 30–45° away from the body
(A-pose)**, plain background, even light, feet visible. Shalwar kameez + chappal for the investigator.
You can use yourself or a willing friend (only with their permission), or generate it with AI.

---

## 3. Landmarks (reference only, not textures)

Used to get proportions right when I model them. Front, side, a corner (3/4) view, and any aerial
photo you can find of your own. Mosques and Mazar-e-Quaid stay safe zones and backdrops.

`mazar-e-quaid`, `frere-hall`, `empress-market`, `mohatta-palace`, `abdullah-shah-ghazi`, `teen-talwar`.

---

## 4. Prompts for image and video generation

All prompts are numbered and complete (copy-paste ready) in [ai-prompts.md](ai-prompts.md):
Prompts 1–22 are images (facades, ground, TRELLIS objects, character), 23–36 are videos
(orbits around each object, sideways tracking shots along streets, a rooftop flyover, the beach).

---

## 5. What happens next

- **Facades:** I straighten and crop them, cut one storey × one window bay as a repeatable tile, keep
  separate layers for ground floors and doors, and swap them into the facade atlas. Buildings then
  wear real photo textures, with the 3D balconies, ACs and doors on top.
- **Objects:** each goes through TRELLIS → `tools/props/optimize.py` (about 1–3k triangles, 256–512 px
  texture) → placed by the map builder (chai stalls at corners, charpais outside shops, dishes on roofs, …).
