---
inclusion: always
---

# How the project fits together

## Map (whole city)
`world/regions.json` → `tools/map/fetch.py` (OSM) → `tools/map/build.py` (chunks) → `tools/map/compact_world.py` →
`tools/unreal/export_for_unreal.py` → `build/unreal/` → `tools/unreal/import_world.py` (in Unreal) → level.
In-place level fixes: `tools/unreal/fix_world.py`. Look/light: `tools/unreal/look_upgrade.py`, `hero_place.look()`.

## Hero streets (high detail) – the main way forward
| Step | File |
|---|---|
| Materials (procedural + the owner's ChatGPT images) | `tools/hero/textures.py`, `tools/hero/user_textures.py`, `tools/hero/user_cutouts.py` → `assets/staging/hero/tex/` |
| Building kit (styles, facades, balconies, shops, decals) | `tools/hero/kit.py`, 3D shop stock `tools/hero/goods.py` |
| Street generator (real OSM footprints) | `tools/hero/burns_road.py` → `build/hero/burns_road/` (+ `layout.json`) |
| Cut old buildings out of map chunks | `tools/hero/strip_chunks.py <street>` (cuts by original building outline, whole walls) |
| Import to Unreal | `tools/unreal/hero_import.py` (env `JINNISTAN_STREET`) |
| Place / look / save | `tools/unreal/hero_place.py`, `hero_commit.py` (saves), `hero_verify.py` (reload + checks) |
| Vehicles + trees (own designs) | `tools/hero/vehicles.py` (vehicles await owner approval: `JINNISTAN_PREVIEW=1`) |
| Trees, palms, grass, bushes | `tools/hero/nature.py` → `tools/unreal/nature_build.py` → `nature_place.py`; run-time grass `AJinnistanGrass` (C++) |
| Owner's towers | `tools/blender/tower_prep.py`, `tools/hero/towers.py`, `tools/blender/tower_project.py` (paints ChatGPT elevations onto the model), `tools/unreal/tower_import.py`, `tower_place.py` |

| Clifton / DHA (offline, not yet in Unreal) | `tools/hero/villa_kit.py` (V1-V3 villas, walls, gates, guard rooms), `tools/hero/dha_district.py` (33 lanes around 27th Street → `build/hero/dha_district`), `tools/hero/clifton_mall.py` (seafront mall block → `build/hero/clifton_mall`), `tools/hero/clifton_textures.py` (owner's images → `c*` texture sets, `bougain.png`, `conoc.png`) |
| Trees from Unreal | scratch project `/Volumes/CrucialSSD/ue_scratch/TreeExport` exports the engine's Procedural Vegetation sample tree; `tools/blender/tree_dress.py` adds leaf twigs → `build/hero/vegetation/TR_Neem_*.glb` (instances in layout.json) |
| Offline preview | `tools/hero/preview.py <build dir> <out prefix> [shots]` (Blender; reads layout `shots`, `instances`, `preview_towers`) |
| Clifton props | `docs/clifton-prop-prompts.md`, `tools/props/queue_clifton.sh` (Apple Vision cut-out → TRELLIS → `assets/staging/props/cl-*.glb`) |

A new hero street = copy `burns_road.py` as a new street script with its own styles, then the same import/place/verify chain.

## City-wide layers (saved in the level, 3–4 Dec)
| Layer | Offline → Unreal |
|---|---|
| Houses on OSM house land (DHA, PECHS; 12 types, 4,194 plots) | `tools/city/house_*.py` → `tools/unreal/house_import.py`, `house_commit.py` (`CityHouses_*`); plan `docs/houses-plan.md` |
| Forest valley 4 km north of the city (lake, jetties, pink grove; streams in only when near) | `tools/city/valley_terrain.py`, `valley_kit.py`, `valley_prep.py`, `valley_plant.py` → `tools/unreal/valley_import.py` (`VALLEY_ONLY=kit|materials`), `valley_commit.py` (`Valley_*`); fast travel "Green Valley" |
| Street people (NPCs, Burns Road first) | `tools/character/npc_inspect.py`, `npc_prep.py` (Blender: 2 baked atlas materials per person, no decimation), `npc_lineup.py`, ids `tools/character/npc_ids.json` → `tools/unreal/npc_import.py` (`/Game/Jinnistan/NPC/<id>`: SK, 4 LODs, IK rig, retargeted Manny idle + walk) → `tools/city/npc_burns.py` writes `Source/Jinnistan/JinnistanCrowdData.inc`; C++ `JinnistanCrowd.h/.cpp` (walkers, talking groups, shop workers, tea makers; spawned by the player controller within 350 m) |
| Street dressing (road wear, zebras, kerb paint, signals, signs, shelters, boundary walls, gates) | `tools/city/dress_kit.py`, `dress_roads.py`, `dress_plots.py` → `tools/unreal/dress_import.py`, `dress_commit.py` (`CityDress_*`, `CityDressOverlay_*`); plan `docs/city-roads-roadmap.md` |

## Game code (C++) – `~/UnrealBuild/Jinnistan/Source/Jinnistan/`
`JinnistanPlayerController` (walk/drive, minimap, 3D map with zoom buttons, fast travel `Places[]`, quality, perf flags),
`JinnistanWeather` (time of day, presets, rain, fog), `JinnistanGrass` (grass around the player), `JinnistanGameMode`.

## Docs
`docs/realism-plan.md` (reference-video analysis, per-area identity, asset list), `docs/clifton-study.md` (Clifton research + build plan, read before any Clifton work), `docs/*-prompts.md` (ChatGPT prompts),
the hackathon roadmap `.docx` in the repo root.

## Status (2 Dec 2026)
Done: Burns Road hero street; city lighting/blotch fix; real trees/palms/grass; 3D shop goods; 3 towers (Bahria Icon,
Emaar, Parsa) painted with the owner's images; minimap + 3D map zoom. Frame rate 50–60 fps on Medium.
Next (agreed with owner): 1) softer light: deeper balcony shade, dustier brighter sky; 2) Clifton street: research real
Clifton/DHA houses first, then white villas, boundary walls, gates, bougainvillea; 3) Airport road: glass offices,
flyovers, billboards. Vehicles on Burns Road still waiting for approval.
