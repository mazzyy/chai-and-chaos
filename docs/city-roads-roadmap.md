# Ordinary city and roads: roadmap (3 Dec 2026)

Goal: lift the generated city (everything outside the hero streets) and its roads towards Burns Road quality, using
real map data and instanced kit pieces, so the whole map gets detail without hand-building every street.
Clifton/DHA is worked on by another session and stays out of this plan.

## 1. Where we stand (measured)
| | Now |
|---|---|
| Buildings in the map | 19,413 (Saddar 6,894, Sea View 6,328, Clifton 3,137, Mazar 2,020, Airport 383) |
| With 3D facades | 14,853 (1.53 M units). Towers, mosques, Clifton and hero strips skipped |
| Building shapes | one straight box per footprint, flat roof; 61 % have no height in OSM and get random 3-5 storeys |
| Roof detail | 29,910 water tanks, 5,838 dishes, a few stair rooms |
| Ground between buildings | bare dirt plane; no plots, boundary walls, yards, driveways, parking bays |
| Roads | 1,200 km of OSM roads; tarmac + 2.5 m pavements with plain kerbs; centre and edge lines correct since 2 Dec |
| Road surface | one asphalt texture with large-scale tint noise and rain puddles; no cracks, patches, potholes, edge dust |
| Road furniture | 6,246 street lights (main roads only), wires in Saddar only; no signals, signs, medians, zebras, speed breakers, bus stops, billboards |
| Vehicles | none in the city; 19 own-design meshes made, never approved |
| Frame rate | 50-60 fps on Medium **before** the 3D facades; not measured in the game since |

## 2. What Burns Road has that the city lacks
| Burns Road | City now | City plan |
|---|---|---|
| Painted yellow/black kerbs, broken edges | plain concrete kerbs | paint kerbs near junctions, bus stops, medians (P2) |
| Road texture with cracks, patches, potholes | clean asphalt | crack / patch / pothole / tyre-wear / edge-dust layers in the road material + pothole and manhole pieces (P2) |
| Leaning poles, cable bundles, drops to houses | Saddar only | poles + wires on all shop streets (P3) |
| Parked cars, bikes in rows, rickshaws | none | parked vehicles along kerbs, density by area (P4, after approval) |
| Chairs, crates, sacks, litter, rubble along kerbs | some chai stalls / tables | litter, rubble, crates by shop fronts (P2/P5) |
| Roof tanks on legs, stair rooms, antennas, dishes | tanks + dishes only | richer roof kit + rooftop rooms for height variety (P6) |
| Every house different | 10 facade styles | more styles later; this plan focuses on ground, roads and roofs |

## 3. Gaps and how to close them

### Ordinary city
| # | Gap | Approach | Data |
|---|---|---|---|
| C1 | Houses stand on bare dirt | **Plots**: split each city block (area enclosed by roads) between its buildings; plot front faces the road | OSM roads + footprints |
| C2 | No boundary walls / gates | walls along plot edges (2.1-2.7 m, coping, grime), gate where the plot meets the road, guard hut on big plots; bungalows always, apartments sometimes | plots |
| C3 | No yards / driveways | front yard paved (concrete / tiles), driveway to the gate, a car or bikes on it, potted plants; back yard dirt | plots |
| C4 | Gaps between buildings are clean | rubble, broken bricks, litter, drain lines, cement bags, small bushes | gaps < 4 m |
| C5 | Flat, equal skyline | rooftop rooms (part-storey), tin sheds, laundry lines, solar panels, more stair rooms, mobile masts, rooftop billboards on main roads | footprints, heights |
| C6 | Wrong house types | fix `building=bunglows` (219) to houses; `building=construction` (43) becomes a site with scaffolding | OSM tags |
| C7 | Bare back walls | pipes, meter boxes, cable runs on hidden walls (facade units already reach them) | facade plan |

### Roads
| # | Gap | Approach | Data |
|---|---|---|---|
| R1 | Clean, even tarmac | road material: crack network, patch repairs, darker tyre lanes, oil spots, dust at the edge (world-position masks, no new meshes) | road edge distance baked per vertex |
| R2 | No potholes / manholes / drains | small instanced pieces: potholes, manhole covers, drain grates, patched squares | road lines |
| R3 | Plain kerbs | yellow/black paint on kerbs within ~25 m of main junctions and along medians | junctions (747 main-main) |
| R4 | No zebras or stop lines | zebra + stop line on each arm of main junctions | `markings.py` |
| R5 | No medians | kerbed median with dust and shrubs on wide dual roads; Jersey barriers on trunk roads | dual-road halves (already detected) |
| R6 | No signals | signal poles at main-main junctions, using our own traffic kit | 747 junctions |
| R7 | No road signs | name boards (real road names are fine), speed / no-parking signs, all own artwork | OSM `name` (2,132), `maxspeed` (2,541) |
| R8 | No speed breakers | painted humps on residential streets near junctions and schools | road graph, 42 schools |
| R9 | No bus stops / billboards | bus shelters every ~500 m on primary roads; billboards (fictional brands) on main roads | road class |
| R10 | Empty roads | parked cars, bikes, rickshaws along kerbs (P4); moving traffic is a later, separate job | kerbs |

## 4. How it is built
- **One new "street dressing" layer**, like the 3D facades: offline Python makes instance lists
  (`build/city/dress/*.json`, world.json metres) and small kit meshes (`build/city/dress/meshes/`); Unreal places them
  as instanced components in `CityDress_<cx>_<cz>` actors (800 m cells), with cull distances per kind.
  The map chunks stay untouched, except road paint (R4) and kerb paint (R3), which reuse the road-line pipeline.
- Road surface (R1) is a material change plus one extra vertex value; no new meshes.
- Every phase: offline preview render → rate and improve → **owner approval** → backup to the SSD → Unreal import →
  placement check → save → reload check → renders.
- Rules kept: fictional brands only; nothing placed on mosque, shrine or Mazar plots; one AI on the Unreal level at a time.

## 5. Phases
| Phase | What | Time | Owner gate |
|---|---|---|---|
| P0 | Game build + frame-rate baseline at Burns Road, Saddar, Sea View | 0.5 h | - |
| P1 | Vehicle line-up render (19 existing designs) | 0.5 h | approve vehicles |
| P2 | Roads surface: R1, R2, R3, R4 + kerb litter | 4-5 h | preview |
| P3 | Road furniture: R5-R9 + wires on all shop streets | 4-5 h | preview |
| P4 | Parked vehicles along kerbs | 2 h | needs P1 approval |
| P5 | Plots, boundary walls, gates, yards, gap rubble (C1-C4) | 5-6 h | preview |
| P6 | Roofs and skyline (C5, C6) | 3 h | preview |
| P7 | Back-wall services (C7) | 2 h | preview |
| P8 | Soft light, with a bluer sky than the first try | 1 h | preview |
| P9 | Game build, frame rate, city tour renders, docs | 1 h | - |
| | **Total** | **about 23-27 h** | |

## 6. Frame-rate budget (MacBook Air M4, 16 GB)
- Measure first (P0). If the game is already below 45 fps on Medium, the new layers get short cull distances
  (clutter 120-250 m, vehicles 300 m, walls 400 m) and lower density before anything else.
- Every kit piece is small (50-2,000 triangles) and instanced; no per-building unique meshes.
- Re-measure after P2, P5 and P9.
