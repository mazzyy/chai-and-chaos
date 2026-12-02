# Clifton study and build plan (v2, 2 Dec 2026)

v2 changes: new first street (27th Street, DHA) because Lane 3/6 sits in the Bilawal House security zone; OSM gaps
checked on satellite; plot sizes fixed; Kiro's review points answered (section 8).

**Goal (owner, 2 Dec):** one street at Burns Road detail, *inspired by* real DHA/Clifton houses. Not an exact copy of
real buildings and not the whole of Clifton. The real street gives the layout, plot sizes and the view of Bahria Icon.
The houses are our own designs in the local style.

Research only, nothing built yet. It covers what real Clifton/DHA looks like, which real street we build first, how we
build it with our existing pipeline, and which images the owner makes in ChatGPT.

Sources:
- Drone video [Clifton Karachi Drone View](https://www.youtube.com/watch?v=2US8iZk-Z8o) (4:12). Timestamps below are from it.
- The two "Karachi in UE5" reference videos. They are mostly Saddar-type streets: the bar for detail, not for Clifton's look.
- Our OpenStreetMap data `data/osm/karachi-clifton.json`.
- Web sources at the end. Points marked *(own knowledge)* are general knowledge of Karachi that the sources here don't
  prove. Check them against the owner's photos.

---

## 1. Clifton is not one look, it is five

From the drone video, Clifton changes every few hundred metres. A believable Clifton needs all five faces, mixed like
the real city: a quiet villa lane, a busy boulevard behind it, towers on the skyline.

| # | Face | What it looks like | Video |
|---|---|---|---|
| A | **Villa lanes** | 2-storey flat-roof houses behind high walls, lots of trees, quiet lanes, water tanks on every roof | 2:00, 2:15, 3:15, 3:30 |
| B | **Apartment blocks** | 5-12 storey slabs in cream, white, beige, salmon-pink; balcony stacks; cluttered flat roofs | 0:20, 0:34, 1:16, 4:00 |
| C | **Towers and malls** | glass towers on white podiums, mall podiums with roof gardens, half-built towers in green netting with cranes | 0:48, 1:45, 2:30, 2:45, 4:00 |
| D | **Boulevards** | 3 lanes each way, planted median, flyovers and underpasses, billboard gantries over the road, red paver footpaths | 1:02, 1:16, 1:30, 2:45, 3:00 |
| E | **Seafront** | Sea View: red-brick roundabout, palms, big parking, flat sand, stalls, sea haze | 3:45 |

What runs through all five (this is what makes it look *real*, not posh-and-clean):
- **Empty plots everywhere**: bare sand, rubble, dug foundations, blue/green sheet fences (0:20, 2:30, 3:30).
- **Construction**: towers in green safety netting, tower cranes, exposed concrete frames (0:48, 3:30).
- **Billboards**: huge wraps on building sides, gantries spanning the road (0:34, 1:02, 1:16, 4:00), fictional brands only.
- **Roof clutter**: black and blue plastic water tanks, stair towers, dishes, sheds (0:20, 4:00).
- **Trees**: thick, dark green canopy hiding the villa lanes, much greener than Saddar (2:00, 2:15).
- **Colours**: white, off-white, cream, beige and light grey, with black glass. A few accents: salmon-pink and brick-red
  apartments, teal roof trims, wood-look cladding.
- **Air**: pale, milky sky; the far city fades to grey-blue; sea haze near the coast. This matches step 1, "softer light".

## 2. Villa lanes in detail (face A, the first hero street)

### 2.1 What the numbers say
| Measure | Value | Source |
|---|---|---|
| Buildings in our Clifton data | 3,603: 219 tagged `bunglows`, 332 `house`, 103 `apartments`, the rest plain `yes` | OSM |
| Villa (house + bungalow) footprint | middle 350-480 m² in Clifton blocks, 283 m² on 27th Street (DHA) | OSM |
| Storeys | 804 buildings tagged 2 storeys, 2,576 untagged. The tags come in whole-area batches (one mapper's default), so "2" is a fair guess, not a fact | OSM + satellite |
| 27th Street plots | houses 11.6 m wide (median), front face 12.8 m from the street centre, back at 35.8 m, so plots are about **13.7 x 30.5 m = 45 x 100 ft = 500 sq yd** | OSM, checked on satellite |
| Lane 3/6 plots (Clifton) | 21 m frontage with 350-480 m² houses: about 1000 sq yd plots | OSM |
| Height cap | 30-43 ft (9-13 m) incl. stair tower and tank. *DHA City (a separate scheme on the M-9), only a rough guide* | Zameen by-law summary |
| Boundary wall | 6-8 ft (1.8-2.4 m), same weak source | same |

**OSM is incomplete in DHA.** On 27th Street OSM has 36 buildings on one side and 12 on the other. The satellite
image shows both sides fully built, and whole neighbouring blocks have no OSM buildings at all (our map shows sand
there today). The generator must therefore make plots from the street layout and use OSM footprints only where they
exist. A gap in OSM is not an empty plot. Empty plots are chosen from the satellite image (about 1 in 12 on 27th
Street) or at random at that rate.

### 2.2 One plot, front to back
1. **Street edge**: lane asphalt, often no kerb; a sandy or broken-tile verge where cars park; an open drain or slab-covered
   drain in some lanes *(own knowledge)*.
2. **Boundary wall** across the full frontage: 2.1-2.4 m, sometimes plus a 0.6-0.9 m steel grille or glass panel. Painted
   plaster, grey textured paint, or stone/"Spanish slab" cladding. On it: a house-number plaque, an electricity meter box,
   a gas meter box, a doorbell, and a bougainvillea or conocarpus hedge spilling over.
3. **Car gate**: 4.5-5.5 m sliding or swing steel gate, in black powder-coat, wood-look slats or older ornamental iron.
   Next to it a **pedestrian gate** and a **guard room** (about 2 x 2 m, small window, plastic chair outside).
4. **Front yard**: car porch slab (cantilevered or on columns), tiled drive, a lawn strip, a few palms or a neem.
5. **House**: 2 storeys (ground + first) plus a roof stair tower (*mumty*). Flat roof with parapet. Big windows with black
   aluminium frames on new houses; older houses have sunshades (*chhajja*) and grilles on every window.
6. **Roof**: 2-4 black/blue plastic water tanks on a stand, satellite dish, solar panels on a steel frame (the satellite
   image of 27th Street shows them on many roofs), AC outdoor units on the parapets.
7. **Back of the plot**: servant quarters and a small back yard against the back neighbour's wall *(own knowledge)*.

**What the player sees at eye level** *(own knowledge, to check against the owner's photos)*: razor wire, spikes or an
electric fence on top of some walls; a generator in a steel box by the gate; pole-mounted transformers and cable/internet
wires (fewer than Saddar); a water tanker parked in the lane; guards' motorbikes next to the family cars.

### 2.3 Six villa styles for the kit
New styles sit next to old ones. A real lane mixes 1980s houses with brand-new boxes, and that mix is what sells it.

| Style | Era | Look | Share in a lane |
|---|---|---|---|
| V1 **Modern box** | 2015-2026 | white/grey cubes, a cantilevered first floor, vertical fins, wood-look strips, large glass, black frames | 30% |
| V2 **Stone & stucco** | 2010-2026 | ground floor and wall clad in large beige stone panels, white upper floor, glass railings | 20% |
| V3 **Clifton modernist** | 1970s-80s | cream plaster, deep horizontal sunshades, breeze-block screen (*jaali*) walls, grilles, rain stains | 20% |
| V4 **Mediterranean** | 1990s-2000s | arches, a terracotta tile edge on the parapet, pergola, cream or peach | 10% |
| V5 **Neo-classical** | 2000s-2010s | columns, balustrades, cornices, a small dome on the stair tower, ivory | 10% |
| V6 **Old bungalow** | 1940s-60s | stone or plaster, verandah, sloping tile roof, big old trees | 10% |
| — **Empty / building site** | — | sand plot with rubble, or a concrete frame behind blue sheets | about 1 in 8 plots (drone estimate) |

Weathering on the coast is its own kind *(own knowledge)*: black algae streaks under parapets and sunshades,
salt-dulled paint, a damp line at the foot of walls. It is cleaner than Saddar but never spotless.

### 2.4 Trees and plants
- **Conocarpus**: about 62% of Karachi's street trees in a survey. Dense dark-green columns and clipped hedges, used as
  privacy walls in DHA/Clifton. Must have.
- **Neem**: the next most common, a broad shade tree. We already have it.
- **Bougainvillea**: magenta/orange shrub growing over boundary walls. The signature of a Clifton lane (an ornamental, not
  a street tree).
- **Palms**: date and royal palms in front yards and on boulevard medians (video 4:00). Already have `NT_Palm`.
- Also lignum vitae (guaiacum), white fig, eucalyptus, and lawns in parks. Gulmohar/amaltas for colour (newer planting).

### 2.5 Street character
- Villa lanes: 2 lanes, quiet, parked cars on sandy verges, speed breakers, galvanised street lights. Far fewer overhead
  wires than Saddar, but still some poles *(to confirm with the owner's photos)*.
- Some lanes have barriers or a guard post at the entrance (Dawn reports on DHA/Clifton barriers; courts have ordered
  many removed). Use it at most once, as a movable barrier, and never block the player.

## 3. The other faces (for later streets)

| Face | Real examples (we use fictional names) | Kit notes |
|---|---|---|
| Apartments | Park View Apartments (6 fl), Sea Breeze Heights (11), Clifton Tower Apartments (10) | slab with stacked balconies, shopfront base, roof tanks; reuse `kit.py` balconies in a cleaner style |
| Malls | Dolmen Mall Clifton (waterfront, 2011, towers ~150 m), Ocean Mall (120 m tower on a mall podium, 2014), Park Towers (5 fl, the first big mall) | podium box + glass tower; the podium has a big glass atrium and a canopy; a roof garden (video 1:45) |
| Towers | Bahria Icon (62 fl, already in), Emaar (in), Sky Towers (video 4:00) | the owner's GLB + `tower_project.py` route works |
| Boulevards | Khayaban-e-Saadi, Shahrah-e-Firdousi, Khayaban-e-Iqbal, Zamzama Boulevard | median planting, gantry billboard, red/grey pavers, flyover ramps |
| Landmarks | Teen Talwar (three white sword pillars at a junction), Mohatta Palace (1927, pink stone), Abdullah Shah Ghazi shrine (next to Bahria Icon), Bagh Ibne Qasim | Teen Talwar is simple geometry we can model. The shrine follows our respect rule (never a fight location). |

**Sensitivity:** some real houses near our site belong to known people (Bilawal House is at Bilawal Chowk, 160 m away).
We build **generic** villas from OSM footprints only: no copied facades, real names or house numbers of real residents.

## 4. Which street first

**Lane 3/6 is dropped.** OSM tags Lane 3 `access=no`, it is 160 m from Bilawal Chowk, and the satellite image shows a large
guarded compound right next to Lane 6. News reports describe years of security barriers around Bilawal House in
Clifton Block 2. A playable street around a real politician's guarded home is the wrong place for a game. (Kiro and the
first draft both missed this.)

New ranking from our OSM data: villa streets more than 450 m from Bilawal Chowk, not access-restricted, scored by
villas per 100 m and how straight the street points at Bahria Icon. Maps: `build/check/clifton_study/clifton_map.png`
and `dha27_osm.png` (the same area as the satellite check).

| Option | Street | Length | Buildings in OSM | Plot | Icon view |
|---|---|---|---|---|---|
| **A (recommended)** | **27th Street, DHA**, between Khayaban-e-Shamsheer and E Street | 576 m | 48 | 500 sq yd (13.7 m wide) | walking north-west the Icon is **1° off straight ahead**, 785 m past the end of the street |
| B | 28th Street (the parallel street, 77 m away) | 559 m | 42 | same | same |
| C | 29th Street, DHA (further south) | 712 m | 34 | ~1000 sq yd | none |

**Why 27th Street:** it is the typical DHA lane (500 sq yd plots, a dense row of 2-storey houses behind walls, trees,
a few sand plots, solar on the roofs), the Icon closes the end of the street, and it ends at **E Street**, a café street
(OSM: several cafés and an art gallery on the corner). The block and phase are not in our data. The owner should
confirm the area name before taking photos.

**First piece (keep it small):** 250 m of 27th Street, starting near Khayaban-e-Shamsheer and walking north-west
towards the Icon. That is about 36 plots, styles **V1-V3 only** (70% of a real lane), one empty plot, one building site,
conocarpus and bougainvillea. The E Street corner, V4-V6 and the boulevard come after the first approval.

World position (game metres, east/south): 27th Street runs (-934, 3412) → (-1403, 3077).

## 5. How we build it

### 5.0 First: make the hero chain work for more than one street (Kiro's point 1, confirmed in the code)
Today only `hero_import.py` and `hero_place.py` read `JINNISTAN_STREET`. Burns Road is hard-wired elsewhere:
- `hero_render.py`, `hero_verify.py` and `light_render.py` load `burns_road/layout.json`.
- `hero_place.py` switches collision off for `BR_Poles`/`BR_Clutter`, and lets only `BR_Proxy` meshes into Lumen distance
  fields. It also deletes `SetPiece_saddar3/5` on every run.
- `look()` and `MI_Paving` are city-wide.
- `nature_place.py` picks tree types by a hash, with no district rule.

Fix: each street's `layout.json` carries its own `prefix`, `no_collision`, `proxy_prefix`, `remove_setpieces`,
`shots` (camera spots) and `ground_material`. The Unreal scripts read those instead of `BR_` names. `nature_place`
gets a district rule (Clifton/DHA: conocarpus + neem; Saddar: neem + banyan). Per-district look goes in material
instances (`MI_Paving_DHA`), not in global settings. **This waits until Kiro's light work is finished**, because it touches
`hero_place.py`, which Kiro is editing now.

### 5.1 Steps
| Step | File (new in **bold**) | What it does |
|---|---|---|
| 1 | **`tools/hero/plots.py`** | cut each street side into plots **square to the street** at the measured width (13.7 m), with a shared back line. OSM footprints are assigned to plots; plots without a footprint get a generated house; chosen plots stay empty |
| 2 | **`tools/hero/villa_kit.py`** | V1-V3 houses (2 floors + stair tower, parapets, windows, sunshades, porch, roof tanks and solar) + plot kit (wall, car gate, pedestrian gate, guard room, meter boxes, number plaque) |
| 3 | **`tools/hero/dha_street.py`** | the street script (copied from `burns_road.py`): lane, sandy verges, speed breakers, light poles, a few wires, empty plot, building site, `layout.json` with the new fields |
| 4 | `tools/hero/preview.py` (Blender) | offline preview renders, no Unreal needed, so it can run while Kiro uses Unreal |
| 5 | `nature.py` | **conocarpus** (column + clipped hedge), **bougainvillea** (wall spill) |
| 6 | 5.0 fix, then `strip_chunks.py` → `hero_import.py` → `hero_place.py` → `nature_place.py` | into Unreal, with `JINNISTAN_STREET=dha_27th` |
| 7 | `hero_render.py` (reads `shots` from layout.json) | preview renders in Unreal. **Owner approves, then save** |

Light: `look()` is city-wide, so Clifton gets no separate sun. If the sea haze is wanted, it becomes a local
Post Process Volume over Clifton/DHA (fog colour, slight haze), placed by `hero_place.py`.

### 5.2 Kit rules
- Every wall a closed solid with thickness; floors never level with the ground outside (no flicker).
- Seeded style, colour shift and weathering per house: no two neighbours match.
- Gates are **real geometry** (slats, frames, rails). The ChatGPT gate images are **references for shape and colour**, not
  cutout cards. A flat card would fall apart in a gate close-up.
- Walls, gates, guard rooms, tanks and solar frames are **instanced** (few unique meshes). Unique meshes = one per house.
- `affect_distance_field_lighting=False` + a box proxy per house.
- Patterned textures (stone slabs, jaali, pavers) are cropped to whole pattern repeats, like `rows()` does for slats.
  The 150 px edge blend in `user_textures.py` is only for plaster.

### 5.3 Performance budget
Baseline: Burns Road at 52-60 fps on Medium. Measured with `tools/unreal/check/perf.sh` (game launched with
`-JinnPlace="Burns Road" -JinnYaw=-95 -JinnPerf`, `[jinn-perf]` log lines, trace/crash servers killed). The same command
with `-JinnPlace="27th Street"` gives a fair comparison.
| Item | Budget |
|---|---|
| Unique meshes | 36 houses + about 10 instanced kit pieces (walls, gates, guard room, tank, solar, pole) |
| Foliage cards in view | ≤ 1,500 |
| New textures | ≤ 10 sets at 2K |
| Target | ≥ 50 fps, measured before asking for approval |

## 6. Images the owner makes in ChatGPT
Same rules as before: one image per request, straight-on, flat light, no people, no real brands. Save as PNG in
`assets/staging/hero/user/clifton/`. Ready-to-paste prompts go into `docs/clifton-prompts.md` when that step starts.
**10 images for the first piece** (in this order):

| # | File | What |
|---|---|---|
| C1 | `cl_plaster_white.png` | seamless clean white exterior plaster, faint coastal weathering |
| C2 | `cl_plaster_cream_old.png` | seamless 1980s cream plaster with black algae streaks and a damp base line |
| C3 | `cl_paint_grey.png` | seamless grey textured (rough) exterior paint |
| C4 | `cl_stone_slab.png` | large beige stone cladding panels, thin joints, exactly 3 x 3 panels (pattern texture) |
| C5 | `cl_wood_cladding.png` | wood-look cladding strips, warm brown, exactly 12 strips (pattern texture) |
| C6 | `cl_gate_refs.png` | reference sheet: a modern black slatted sliding gate and an 1980s ornamental iron gate (shape guide, not used as a texture) |
| C7 | `cl_jaali.png` | cream concrete breeze-block screen, exactly 4 x 4 blocks (pattern texture) |
| C8 | `cl_verge.png` | seamless sandy verge with tyre marks and small stones |
| C9 | `cl_bougainvillea.png` | magenta bougainvillea sprays on a transparent background |
| C10 | `cl_conocarpus.png` | conocarpus leaf sprays on a transparent background |

Later (E Street / boulevard): red-grey pavers, 4 fictional billboards, café fronts.
Photos from the owner would help most with: one gate + wall close-up, a lane at eye level, and the top of a boundary wall.

## 7. Recheck log

**Pass 1, things that were wrong or missing in the first draft:**
- I had assumed "white villas" everywhere. The video shows cream, beige and grey as much as white, plus salmon/brick-red
  apartments. Fixed the colour list and the style mix.
- I left out empty plots and building sites. They are in almost every drone shot. Added them as 1 in 8 plots.
- The setback was a guess. Replaced it with values measured from OSM (house front 11-16 m from the street centre line).
- The first draft put the park at the end of Lane 3. The measurement says it is 170-200 m further east, so the park edge
  is now a later extension, not part of the first piece.
- Empty frontage measured on Lane 3/6 is 23-36% per side (gaps between houses plus empty plots). That supports leaving
  real gaps and an empty plot, and not closing the lane into a solid wall of houses.
- Khayaban-e-Saadi in the data is a dual carriageway, 3 lanes each way: matches the boulevard plan.
- First street choice was 29th Street (the most villas). Changed to Lane 3/6: Bahria Icon in view, a park, a boulevard,
  and our towers already standing there. The same work gives a much stronger picture.

**Pass 2, checks against the sources and our data:**
- Heights: OSM says 2 storeys, and the by-law cap is 9-13 m: consistent (2 floors at about 3.4 m, parapet, stair tower).
- Wall height: the by-law says 1.8-2.4 m. The drone video is too high up to measure it, so this needs street-level photos.
- Trees: the survey's 62% conocarpus matches the dark, clipped green in the video. Bougainvillea is ornamental, so it
  goes on walls, not along the road.
- Bahria Icon is at the same place in OSM and our level (-2057, 2644): the view from Lane 3 is right.
- The world was squeezed together (`compact_world.py`; Clifton moved by +1278, -1243 m). The OSM → game conversion here
  uses the same shift as `burns_road.py`, and the map chunks exist at Lane 3.
- Sensitivity: no real residences copied (Bilawal House and named private houses are nearby); shrine rules kept.

**Pass 3 (after Kiro's review and the satellite check):**
- Lane 3/6 dropped (security zone, see section 4). 27th Street chosen.
- OSM tag patterns checked: the bungalow/house split and "2 storeys" come in whole-area batches. Satellite shows OSM misses
  about two thirds of the houses on one side of 27th Street. The generator now fills plots itself.
- Plot size worked out from the footprints and checked on satellite: 45 x 100 ft (500 sq yd). It matches the 500 sq yd
  listings used as sources.
- Plots cut square to the street, not by Voronoi. Voronoi can't make empty plots and gives slanted side lines.
- First piece cut down to V1-V3. The contradictions Kiro found are fixed: the park shot is gone, gates are geometry,
  mesh count, image count (10), and how the light applies.

**Still open (needs the owner):**
- Street-level look of gates, walls and wires: the drone video is all from above. Photos or a street-level video of a
  Clifton Block 4 or DHA lane would close this.
- The name of the area around 27th Street / E Street (DHA phase), and street-level photos there.

---

Web sources:
[Zameen DHA 500 yd listing](https://www.zameen.com/Property/dha_defence_dha_phase_8_architect-designed_two_unit_bungalow_phase_8_dha_karachi-52890138-1485-1.html),
[Lamudi DHA Phase 8 villa](https://www.lamudi.pk/property/dha-phase-8-modern-500-sq-yard-villa-5-bedrooms-lush-lawn-basement-dha-phase-8-53865923.html),
[DHA City Karachi by-laws (Zameen)](https://www.zameen.com/blog/construction-bylaws-dha-city-karachi.html),
[DHA Karachi by-laws (Zameen)](https://www.zameen.com/blog/construction-bylaws-dha-karachi.html),
[From Bungalows To Boxes (Friday Times)](https://thefridaytimes.com/15-Aug-2022/from-bungalows-to-boxes-how-architecture-in-pakistan-changed-over-75-years),
[Architexturez on Karachi houses](https://architexturez.net/pst/az-cf-177774-1460531741),
[NED colonial bungalow paper](https://jrap.neduet.edu.pk/arch-journal/JRAP_2014(SecondIssue)/03.pdf),
[Dolmen City](https://en.wikipedia.org/wiki/Dolmen_City), [Ocean Mall](https://en.wikipedia.com/wiki/Ocean_Mall),
[Dawn: mega mall culture](https://www.dawn.com/news/1434335),
[Clifton, Karachi](https://www.wikipedia.com/wiki/Clifton_Block-7), [Teen Talwar](https://wanderlog.com/place/details/11159552/teen-talwar-monument),
[Bahria Icon Tower](https://www.wikipedia.com/wiki/Bahria_Icon_Tower),
[Profit: the shrine and the tower](https://profit.pakistantoday.com.pk/2023/03/05/between-a-saint-and-a-shrine-the-curse-of-bahria-icon-tower/),
[Dawn: exotic street trees](https://www.dawn.com/news/1525023), [Dawn: a single species](https://www.dawn.com/news/1984783),
[Tribune: KMC replacing conocarpus](https://tribune.com.pk/story/2368744/entertainment),
[Dawn: DHA barriers](https://dawn.com/news/1761909), [Tribune: no-go streets](https://tribune.com.pk/story/772389/no-go-streets-barriers-in-defence-and-clifton-distress-residents),
[Tribune: Clifton apartments and water](https://tribune.com.pk/story/1479024/entertainment),
[Tribune: Clifton high-rise boom](https://tribune.com.pk/story/2639377/clifton-residents-cry-foul-over-high-rise-boom).
Map data © OpenStreetMap contributors (ODbL).

## 8. Kiro's review, point by point
| Kiro's point | Verdict | What changed |
|---|---|---|
| Hero chain is Burns-Road-specific | correct, checked in code | section 5.0, done first (after the light work) |
| Voronoi can't give empty plots | correct | square cuts at measured width (5.1 step 1) |
| OSM tags may be mapper batches | correct, and worse: OSM misses many DHA houses | section 2.1 |
| Plot sizes vs 500 yd sources | correct for Lane 3/6 (1000 yd) | new street is 500 yd, matching the sources |
| DHA City by-laws are a weak guide | correct | marked as a rough guide |
| Contradictions (park shot, gate PNG, mesh count, image count, light) | correct | fixed |
| Street-level details missing | correct | added to 2.2, to be checked against photos |
| First piece too big | correct | V1-V3 only, 250 m |
| Patterned textures and the edge blend | correct | 5.2 rule |
| fps baseline not documented | correct | 5.3 says how it is measured |
| Icon visible only one way | correct | start at the south-east end, walking north-west |
| Missed by both reviews | Lane 3/6 is next to the Bilawal House security zone | street changed |

## 9. Built so far (2 Dec 2026, offline in Blender, not in Unreal yet)
- `dha_district.py`: 33 DHA lanes around 27th Street, 342 plots (314 villas in 8 styles, 19 empty plots, 9 building
  sites), walls, gates (6 designs), guard rooms, hedges, bougainvillea, poles, wires, transformers, generators,
  294 trees. 2.2 M triangles in 75 blocks.
- `clifton_mall.py`: the seafront mall block (fictional name): mall podium with lit shopfronts, canopy and glass atria;
  3 glass towers; 40+ apartment/office blocks from OSM; dual roads with kerbs, footpaths, parking bays, 155 palms, lamps.
- Trees: Unreal's own sample tree (Procedural Vegetation plugin) exported and dressed with its leaf twigs (1.8 M
  triangles each, for Nanite). Conocarpus and bougainvillea use the owner's cut-outs.
- Still to do before Unreal: make the hero chain street-generic (section 5.0), Unreal materials for the new `c*`
  textures and `conoc`/`bougain` cut-outs, and import + preview renders for approval.
