# Map pipeline: OSM → game world

Turns real OpenStreetMap data into streamable GLB chunks that all sit in **one national grid**, so every
district, city and province you add slots into the same game world without manual alignment.

```
world/regions.json  ──fetch.py──▶  data/osm/<region>.json  ──build.py──▶  assets/game/world/
 (province > city > region,        (Overpass, cached,                     chunks/<cx>_<cz>.glb   200 m detail
  bbox, detail, status)             fetched in ~1 km tiles)                tiles/<tx>_<tz>.glb    1600 m base (sea, main roads)
                                                                           manifest.json
```

## Run

```bash
npm run map:fetch     # download every region with "status": "build" (resumes from cached tiles)
tools/.venv/bin/python tools/map/textures.py   # textures -> assets/game/textures (needs data/textures_src, see below)
npm run map:build     # rebuild the whole world + preview PNG per city
npm run dev           # three.js viewer at http://localhost:5173
```

## Grid

- Projection: transverse Mercator centred on 69°E, 30°N (`world/regions.json → grid.proj`).
  Scale error stays under ~1% across Pakistan.
- Game axes: x = east, z = south, y = up, 1 unit = 1 m.
- Chunk `(cx, cz)` covers x ∈ [cx·200, cx·200+200), z ∈ [cz·200, cz·200+200). Vertices inside a GLB are
  relative to that corner, so they stay float32-precise anywhere in the country. The viewer keeps a
  floating origin (`WorldStreamer.rebase`).

## Adding a place

Add a region to `world/regions.json` with `"status": "build"`, run fetch and build. Overlapping regions are
de-duplicated by OSM id. `"detail": "roads"` regions only add main roads and water as base tiles; use them
to connect districts (e.g. `karachi-roads`) or, later, as the motorway network between cities.

## What gets built

| OSM | Game |
| --- | --- |
| `building=*` | Extruded footprint. Height from `height`, else `building:levels` × 3.2 m, else a seeded city default by building type. Window facade texture tinted per building, flat roof, black water tank on most roofs. |
| `highway=*` | Ribbon by road class (or `lanes`/`width`), raised sidewalks on car roads, footways as paving. Tunnels skipped. |
| `natural=coastline` | Sea polygons (land is on the left of a coastline way). |
| water, rivers, nullahs | Water surface in base tiles. |
| parks, grass, beach, scrub, mangrove, cemetery, parking | Flat coloured ground layers. |
| `aeroway` runway / taxiway / apron | Runway with centre-line dashes, taxiways, aprons. |
| `railway` | Ballast strip. |
| `natural=tree`, `tree_row`, parks | Low-poly trees. |

Per-region `"look"` in regions.json steers the style mix: `stone` (old Saddar stone facades), `shops`
(shopfront ground floors + awnings), `streetTrees`, `palms`, `bungalows`, `openTrees` (trees per m² of open land).

Chunks carry only material *names* and vertex tints; the viewer swaps them for shared PBR materials
(`src/world/materials.js`). Each chunk also has a `<cx>_<cz>.json` sidecar with trees, palms, vehicles,
streetlights and roof water tanks, drawn as large instanced batches (`src/world/instances.js`).

## Textures

CC0 PBR sets from ambientCG (Asphalt031, Concrete034, Plaster001, Ground054, Ground097, Grass004, Gravel043,
CorrugatedSteel009), downloaded as `<id>_1K-JPG.zip` from `https://ambientcg.com/get?file=<id>_1K-JPG.zip`
and unzipped into `data/textures_src/<id>/`. `textures.py` resizes them and paints the Karachi facade
array (apartments with grilles and AC units, old Saddar stone, concrete blocks, glass towers, bungalows,
shopfronts with shutters and signboards), leaf/frond cards, pavement slabs and a water normal map.

**Trimming:** each full region only covers land within ~60 m of its buildings plus parks, beaches and the
airfield, so empty plots are not built; connector roads and sea are kept to a 1.5 km corridor around them.

**Facade details:** street-facing, free-standing walls get balconies (stacked per floor), split AC units
and a front door or house gate (party walls get none). They are written to the chunk sidecar as
`details: [x, z, y, yaw, kind]` (0 balcony, 1 AC, 2 door, 3 gate) and drawn instanced near the camera.

**TRELLIS props:** `tools/props/gen3d.sh <image> <id>` makes a raw GLB (~49 min on the Air), then
`tools/.venv/bin/python tools/props/optimize.py assets/raw/<id>.glb assets/game/props/<name>.glb --tris 1500 --tex 256`
shrinks it (the roof water tank went 200k tris / 12 MB -> 1.3k tris / 82 KB).

**TRELLIS props in the world:** `build.py` places props into the chunk sidecar as
`props: [x, z, y, yaw, kind]` with `kind` indexing `manifest.propKinds` (chai stalls with plastic chairs and
charpais on shop-street pavements, bun kebab carts on main roads, pole transformers on residential streets,
charpais beside front doors, satellite dishes on roofs, rows of tombs in graveyards). The viewer loads
`assets/game/props/<kind>.glb` when it exists (checking again every minute), scales it to the real size in
`PROP_SPECS` (src/world/instances.js) and draws it instanced near the camera. `street-light.glb` replaces the
simple pole.

Full prop flow: reference image -> `assets/ref/props/<id>.png` -> `tools/props/cutout` (Apple Vision
background removal, free and local) -> `tools/props/queue.sh` (TRELLIS one at a time + optimize.py) ->
`assets/game/props/<id>.glb`. Progress log: `data/trellis-queue.log`.

Not yet: terrain (DEM) for hilly regions (`"terrain": true` entries), bridges/flyovers at height, landmark
slots, props along roads, gameplay layer/navmesh.

Data © OpenStreetMap contributors, ODbL. Credit it in the game and README.

## Streaming and the low-detail city (HLOD)

Like open-world games, the viewer only shows full detail near the player:

- `build.py` also writes `world/lod/<tx>_<tz>.glb`: one merged mesh per 1600 m tile with a cheap copy of
  every chunk (simplified building blocks, main roads, parks; `tools/map/lod.py`). Each vertex stores its
  chunk id (`_CHUNK`); no normals or UVs (the viewer flat-shades and paints windows from world position).
- The viewer (`src/world/WorldStreamer.js`, `src/world/lod.js`) loads all low-detail tiles first (a few MB,
  one draw call each), then full-detail chunks only within ~1–1.6 km, chunks in front of the camera first.
  A mask texture hides the low-detail copy of every chunk whose full detail is on screen.
- From high up (> 7 km) no full-detail chunks load at all.
- `?nolod` in the URL restores the old behaviour, for comparison.

Not done yet: meshopt compression of chunk files. gltfpack drops our custom `_FACADE` / `_CHUNK`
attributes, so this needs those moved into standard attributes first; it only matters for hosting online.

## Set pieces (hand-placed hero models)

`world/setpieces.json` places whole models (image-to-3D blocks such as `3d models/saddar1.glb`) on real
streets, like GTA's landmark locations. Workflow:

1. `tools/.venv/bin/python tools/props/optimize.py "3d models/<id>.glb" assets/staging/setpieces/<id>.glb --tris 60000 --tex 2048`
   (look at `assets/ref/previews/<id>.png` to see which side is the street front: +x / -x / +z / -z)
2. add an entry: road (OSM way key, e.g. `w204400380`), `at` (0..1 along it), `side`, `width` (street
   front in metres), `front` — see `tools/map/setpieces.py` for all fields, or use `center` + `heading`.
3. `npm run map:build`: the OSM buildings under the footprint are trimmed (neighbours keep the rest), trees
   and street props inside are removed, a cheap block goes into the low-detail city, and the chunk lists
   the model; the viewer loads it with that chunk, collisions included.

Placed now: `saddar3` (Burns Road food street), `saddar1` (Preedy Street, near Empress Market).

## Shop signs and overhead wires

- **Signs**: `tools/props/signs.json` (48 fictional shops: 32 English + Urdu, 16 Urdu-only) rendered by
  `tools/props/signs` (Swift + CoreText, proper Nastaliq shaping) into `assets/game/textures/signs.jpg`
  (4 x 16 atlas, weathered). `build.py` puts one board per ~5.5 m above street-facing shop awnings
  (detail kind 4); the viewer draws them all as one instanced mesh, lit at night.
  Rebuild the atlas: `swiftc -O tools/props/signs.swift -o tools/props/signs` then run it (see the file header).
- **Wires**: `overhead_wires()` in `build.py`, only on shop streets (look `shops` >= 0.6, ~3 in 4 of them):
  bundles between street-light / transformer poles, spans across the street, drops to facades. Thin crossed
  ribbons in each chunk (`wire` material), not collidable.

## Landmarks

`world/setpieces.json` entries with `"landmark": true` are loaded once and visible from anywhere.
Mazar-e-Quaid: 43 m above its plinth (`height`), plinth kept above ground (`sit: bottom`), all OSM
"buildings" of the terrace removed (`clear: 120`), open lawns near it (`open: 95`).
