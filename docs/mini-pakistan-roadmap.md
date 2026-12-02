# Mini Pakistan: roadmap (2 Dec 2026, discussion draft, nothing built yet)

Goal: one seamless world that reads as a small Pakistan map. Karachi stays the big detailed city. Add small Lahore and
Islamabad (a few family neighbourhoods + landmarks), Balochistan desert, Kashmir valley and the Himalaya / Karakoram
in the north, with the Indus and its rivers running from the mountains down to the delta next to Karachi.
No loading screens when moving between them. Characters, trains and story come after this.

## 1. Where we are now (measured)
| | Value |
|---|---|
| Karachi frame (whole level area) | 12.3 x 14.7 km = **180 km²** |
| Karachi land that has map in it | 401 chunks x 0.16 km² = **64 km²** |
| Empty inside the frame | **~116 km²**: sea, plus the 300 m gaps that `compact_world.py` left between the 5 districts |
| Hero detail (Burns Road level) | Burns Road ~0.3 km, DHA district ~0.3 km², mall block ~0.2 km² |
| Rest of Karachi | generic OSM buildings, now with Kiro's 1.5 M 3D facade pieces |

## 2. Compared with GTA (fan-measured total areas; Rockstar publishes none)
| Map | km² |
|---|---|
| GTA III Liberty City | 8 |
| Vice City | 9 |
| GTA IV Liberty City | 16 |
| San Andreas | 38 |
| **Our Karachi, land with buildings** | **64** |
| GTA V | 76 |
| GTA VI (fan estimate) | ~125 |
| **Our Karachi, whole frame** | **180** |
| **Mini Pakistan plan, whole world** | **~770 (24 x 32 km)** |

Honest reading: our Karachi already has about as much built land as GTA V, but GTA V is hand-made everywhere and ours
is hand-made only on a few streets; the rest is generated. Mini Pakistan would be ~10x GTA V's area, but most of
the added area is terrain (desert, plains, mountains), like San Andreas' countryside: cheap to make, cheap to run.
Driving end to end (Karachi to the Himalaya, ~40 km) takes about 25 minutes at 100 km/h.

## 3. Layout (south at the bottom, not to real scale: squeezed so it fits ~24 x 32 km)
```
 y 32 km ┌─────────────────────────────────────────┐   far backdrop ring beyond the edge: K2 / Nanga Parbat skyline
         │   KARAKORAM / HIMALAYA snow peaks         │   (low-poly, never reachable, costs almost nothing)
 y 28    │            Indus source ▼   KASHMIR valley │   pine forest, Neelum river, wooden village (Muzaffarabad-
         │                  │          + Jhelum ▼    │   style centre)
 y 24    │   BALOCHISTAN    │  ISLAMABAD + Margalla  │   F-6/F-7 family houses, Faisal Mosque, hill road
         │   desert hills,  │        │               │
 y 20    │   Quetta-style   │   PUNJAB plains        │   fields, canals, a highway
         │   town, mud      │        LAHORE ●        │   Walled City + Badshahi / Minar area + Model-Town-style
 y 15    │   villages,      INDUS ═══╗              │   family houses (Mall Road strip)
         │   Makran coast   ║  SINDH  ╚══ delta      │
 y  0    │ ── KARACHI (existing 12 x 15 km) ── mangroves, sea
         └─────────────────────────────────────────┘
         x 0                                     x 24 km
```

## 4. How we build it (fast, reuse what exists)
| Piece | How | Reuses |
|---|---|---|
| **Terrain** | Real elevation of Pakistan (free SRTM / Copernicus DEM tiles, no account needed via AWS terrain tiles), squeezed into the layout above, heights compressed (mountains up to ~2.5 km instead of 8 km so they still look huge). One UE5 Landscape with World Partition streaming | our heightmap code, `export_for_unreal` |
| **Rivers** | Indus, Jhelum, Chenab, Ravi, Sutlej, Kabul centre-lines from OpenStreetMap / HydroSHEDS, squeezed with the same warp, carved into the terrain, water as spline meshes with our `M_Water` (wider and browner in Sindh, fast and blue-white in the mountains) | `M_Water` |
| **Biomes** | Landscape material painted by height + slope + river distance: sand / dry scrub (Sindh, Balochistan), green fields + canals (Punjab), pine + grass (Kashmir), rock + snow (north) | Unreal's conifer and shrub samples (already exported), our palms / neem |
| **Lahore, Islamabad, Quetta, Muzaffarabad, Peshawar** | **Already listed in `world/regions.json` as planned areas (2–4 km each).** Run our existing OSM chain on them (fetch → build → export → import), then lift 1–2 streets per city with the kits | OSM chain, `villa_kit` (family houses), Burns Road kit (old bazaars), Kiro's facades |
| **Landmarks** | Badshahi Mosque, Minar-e-Pakistan, Faisal Mosque: the owner makes images / models (ChatGPT + TRELLIS or Hugging Face), I paint and place them like the towers. Mosques are respected sites: no fights there | tower pipeline |
| **Roads between regions** | A few spline highways (M-9, M-2, Karakoram Highway style), no traffic yet | road kit |
| **Empty Karachi space** | Re-run `compact_world.py` with smaller gaps so Karachi gets tighter; fill the remaining land gaps with low-rise filler from Kiro's facade units; the sea stays sea | `compact_world.py`, Kiro's city facades |

## 5. No loading when moving around
- **One level**, World Partition already streams Karachi; the landscape streams the same way in 2 km cells.
- **HLOD** (simple far versions) for the landscape and each city, so Lahore can be seen from the motorway without loading it.
- Cities are far apart and roads are long, so streaming has time to bring the next city in before you reach it.
- Far Himalaya ring = one cheap backdrop mesh, always loaded.
- Memory budget for the M4 Air (16 GB): only the cell you are in + neighbours at full detail; tested with the
  existing `-JinnPerf` flag at each region.
- Fast travel (`Places[]`) already works; later the train ride becomes the travel between cities.

## 6. Time estimate (AI building, based on today's pace: the DHA district + mall + monuments took about a day)
| Piece | Time |
|---|---|
| Terrain + rivers + biome material + backdrop | 1–1.5 days |
| Balochistan (desert, rock formations, mud houses, a small town) | 0.5 day |
| Kashmir valley + snow peaks (pine forests, wooden houses, Neelum river) | 0.5–1 day |
| Lahore mini (Walled City + one family neighbourhood + 2 landmarks) | 1 day |
| Islamabad mini (F-6/F-7 houses + Faisal Mosque + Margalla road) | 0.5–1 day |
| Tighten Karachi + fill empty gaps | 0.5 day |
| Streaming, HLOD, performance, minimap / fast travel | 1 day |
| **Full plan** | **about 5–6 days** |

For comparison, GTA V took a team of over a thousand people several years; that is why our approach is "real data +
generators + a few hand-made hero spots", not hand-made everywhere.

### If the hackathon deadline (4 Dec, 23:00 Berlin) is the limit: ~2 days
1. Terrain + rivers + biomes for the whole mini map, far mountain ring (day 1).
2. Lahore and Islamabad as **one landmark + one street each** from the OSM chain (day 2 morning).
3. Balochistan + Kashmir as landscape + scattered villages only (day 2).
4. Streaming / perf check, fast-travel entries for each region (day 2 evening).
Skip for now: Peshawar, Quetta detail, interiors, traffic, trains, characters, story.

## 7. Things to decide
- World size: 24 x 32 km (recommended) or smaller (16 x 24 km, faster, more squeezed).
- Kashmir: geography only (valley, river, forest, village). No borders, flags of conflict, or politics.
- Who does what with Kiro: one AI on the Unreal level at a time.
