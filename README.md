# Jinnistan: Karachi in Unreal Engine 5

An open-world game set in a realistic Karachi, built in **Unreal Engine 5.8** on a **MacBook Air M4 (16 GB)**.
The whole city comes from real OpenStreetMap data. A few streets are then rebuilt by hand-tuned generators to a much
higher level of detail. The long-term goal is to grow it district by district, and later to cover all of Pakistan in
one world.

![Unreal 5.8](https://img.shields.io/badge/Unreal%20Engine-5.8-black)
![Python](https://img.shields.io/badge/Python-tools-3776AB)
![Blender](https://img.shields.io/badge/Blender-headless-F5792A)
![Kiro](https://img.shields.io/badge/Built%20with-Kiro-7B61FF)
![Platform](https://img.shields.io/badge/Mac-Apple%20silicon-lightgrey)

> Working title: **Jinnistan**. Repository name: `chai-and-chaos`. Started as a Kiroween 2026 hackathon project.

---

## Contents

- [At a glance](#at-a-glance)
- [Gallery](#gallery)
- [How it started](#how-it-started)
- [What I built](#what-i-built)
- [Architecture](#architecture)
- [Workflows](#workflows)
- [How I used Kiro](#how-i-used-kiro)
- [How I used Unreal Engine](#how-i-used-unreal-engine)
- [Graphs](#graphs)
- [Repository layout](#repository-layout)
- [Running the tools](#running-the-tools)
- [Rules the project follows](#rules-the-project-follows)
- [What's next](#whats-next)
- [Credits](#credits)

---

## At a glance

| | |
|---|---|
| City in the level | 12.3 × 14.7 km frame, 401 map chunks of 400 × 400 m (64 km² of built land) |
| Districts | Saddar, Mazar-e-Quaid & Jamshed Quarters, Clifton, Sea View, Airport |
| Buildings | 19,413 from OSM. 14,853 of them carry 3D facades (1.53 million facade pieces) |
| Roads | 1,200 km of OSM roads, correct centre and edge lines, 6,246 street lights |
| Roof detail | 29,910 water tanks, 5,838 satellite dishes |
| Houses | 4,194 houses on real DHA and PECHS plots, 12 house types, 102 meshes |
| Hero detail | Burns Road (about 300 m), a DHA district of 33 lanes, a Clifton seafront mall block |
| Landmarks | Bahria Icon, Emaar and Parsa towers, Empress Market, Mazar-e-Quaid |
| Outside the city | Green Valley: a forest valley with a lake, jetties and a pink blossom grove |
| Fast travel | 9 places: Saddar, Empress Market, Burns Road, Mazar-e-Quaid, Jamshed Quarters, Clifton, Sea View, Airport, Green Valley |
| Code | about 31,700 lines of Python tools, 2,600 lines of Unreal C++, 2,000 lines of JavaScript, 780 lines of shell |
| Assets in the repo | 1,708 files (textures, reference images, previews, models) |

City numbers are from 3 December 2026 (`docs/city-roads-roadmap.md`, `docs/houses-plan.md`).

---

## Gallery

| | | |
|---|---|---|
| ![Burns Road before and after](assets/ref/previews/burns_road/before_after.jpg) | ![Burns Road street](assets/ref/previews/burns_road/street.jpg) | ![Shops in Unreal](assets/ref/previews/ue_shops_dec3.jpg) |
| Burns Road, before and after the hero street work | Burns Road at street level | Shops in Unreal (3 Dec) |
| ![Petrol stations in Unreal](assets/ref/previews/ue_petrol_dec3.jpg) | ![Facade atlas](assets/ref/previews/facade_atlas2.jpg) | ![Hero character](assets/ref/hero_character/hero-mood-burns-road.png) |
| Petrol stations in Unreal (3 Dec) | Facade atlas v2 | Hero character reference |

More previews are in [`assets/ref/previews/`](assets/ref/previews/).

---

## How it started

The first plan (24 Nov, the roadmap `.docx` in the repo root) was a night-time ghost hunt in a small three.js game.
It used OSM streets and props made by AI image-to-3D. The early web viewer is still in `src/` (Vite + three.js, with a
chunk streamer and LODs).

Within days I moved to Unreal Engine 5, because the look I wanted needed Lumen, Nanite and real materials. I also
changed the goal. The reference became the "Karachi in Unreal Engine 5" videos, so the target is now a realistic
daytime city. I work on one hero street at a time and bring it to reference quality before thin coverage everywhere.

---

## What I built

### 1. The whole city from OpenStreetMap
- `world/regions.json` defines each district as a box on one national grid for all of Pakistan (1 unit = 1 m), so
  new regions line up without manual alignment.
- `tools/map/fetch.py` downloads OSM data, and `tools/map/build.py` turns it into 400 m chunks with extruded
  buildings, roads, pavements and kerbs.
- `tools/map/compact_world.py` pulls the five districts closer together so the level has less empty space.
- `tools/map/markings.py` paints centre and edge lines, including dual carriageways and medians.
- Buildings get roof clutter (water tanks, dishes, stair rooms). Most also get 3D facade pieces. Towers, mosques,
  Clifton and the hero streets are skipped.

### 2. Hero street: Burns Road
The first street brought to reference quality, in Saddar's old colonial food street.
- A building kit (`tools/hero/kit.py`) with styles, facades, balconies, recessed shop units and decals.
- Materials from my own ChatGPT images (`tools/hero/user_textures.py`, `user_cutouts.py`) plus procedural ones.
- 3D shop stock (`tools/hero/goods.py`): counters, shelves, fridges, tea stalls, mithai counters.
- The street generator (`tools/hero/burns_road.py`) builds on the real OSM footprints. `strip_chunks.py` cuts the
  old map buildings out by their original outline.
- Messy wires, poles and grime that has a cause, and fictional shop boards in Urdu and English.

### 3. Clifton and DHA (offline in Blender, not in Unreal yet)
I researched real Clifton and DHA streets first (`docs/clifton-study.md`) and found that Clifton has five different
looks, not one.
- `tools/hero/villa_kit.py`: villas in several styles, boundary walls, gates and guard rooms.
- `tools/hero/dha_district.py`: 33 DHA lanes around 27th Street with 342 plots (314 villas in 8 styles, empty plots,
  building sites). It also adds hedges, bougainvillea, poles, wires, transformers, generators and 294 trees, for
  2.2 million triangles in 75 blocks.
- `tools/hero/clifton_mall.py`: a seafront mall block with a lit podium, glass atria, 3 glass towers, 40+ OSM blocks,
  dual roads, parking bays and 155 palms.
- Clifton street furniture made from my images through TRELLIS: AC units, barriers, benches, kiosks, planters, water
  coolers, generators.

### 4. City-wide layers (in the Unreal level)
| Layer | What it adds | Tools |
|---|---|---|
| Houses | 4,194 houses on real DHA and PECHS plots, 12 types (from 1950s PECHS to new luxury villas), gates, palms, cars | `tools/city/house_*.py`, `tools/unreal/house_import.py`, `house_commit.py` |
| Street dressing | road wear, zebra crossings, kerb paint, signals, signs, bus shelters, boundary walls, gates | `tools/city/dress_*.py`, `tools/unreal/dress_import.py`, `dress_commit.py` |
| Flyovers | raised road decks, with roof clutter kept clear of them | `tools/hero/flyovers.py`, `tools/unreal/flyover_commit.py` |
| Sea fix | cuts roads and pavements that fell on water, keeps the buildings | `tools/hero/sea_fix.py` |
| Petrol stations and shops | fictional-brand petrol stations and shop fixtures | `tools/props/`, `tools/unreal/` |
| Map underlay | a ground map under the city | `tools/hero/map_underlay.py` |

### 5. Towers
I made three tower models (Bahria Icon, Emaar, Parsa). `tools/blender/tower_project.py` paints my ChatGPT elevation
images onto the models before they go to Unreal.

### 6. Green Valley
A forest valley 4 km north of the city, reached by fast travel. It has terrain, a lake, a stream, boardwalk jetties,
green trees, a pink blossom grove and green and gold grass. It only streams in when the player is close.
Tools: `tools/city/valley_*.py`, `tools/unreal/valley_import.py`, `valley_commit.py`.

### 7. Trees and nature
- Neem trees start from Unreal's own Procedural Vegetation sample tree. I export it and add leaf twigs in Blender
  (`tools/blender/tree_dress.py`).
- Palms, conocarpus and bougainvillea come from my cut-out images.
- `AJinnistanGrass` (C++) grows grass around the player at run time.

### 8. Player character and street people
- More than 60 reference images for the hero: turnarounds, three face options, detail sheets (collar, cuff, chappal)
  and 8 outfits (`assets/ref/hero_character/`).
- The body and head are built in MetaHuman. My tools compare it with the references and reshape it:
  `body_ratio.py` checks body proportions, and `edit_warp.py` reshapes the head towards my paint-overs of its render.
- `tools/character/garments/` drapes a shalwar kameez on the body with Blender cloth and exports a skinned FBX.
- Burns Road has street people: shop workers, tea makers, talking groups and people walking along set lanes. They have
  retargeted idle and walk animations and 4 LODs each.

### 9. Game code (C++, in the Unreal project)
| Class | Lines | What it does |
|---|---|---|
| `JinnistanPlayerController` | 1,215 | walk and drive, get in and out on **E**, minimap, 3D map with zoom buttons, fast travel, quality settings, frame-rate log |
| `JinnistanCrowd` | 605 | street people on Burns Road |
| `JinnistanWeather` | 299 | time of day, weather presets, rain, fog |
| `JinnistanBike` | 169 | arcade 70cc motorbike that follows the ground and leans into turns |
| `JinnistanHeli` | 143 | arcade helicopter |
| `JinnistanGrass` | 126 | grass around the player |
| `JinnistanGameMode` | 27 | game mode |

The Unreal project (3.7 GB of content and the C++ source) lives outside this repo at `~/UnrealBuild/Jinnistan`.

---

## Architecture

Everything is generated by scripts. Real data and my images go in at the left. Python and Blender turn them into
meshes and textures, and headless Unreal scripts place them in the level.

```mermaid
flowchart LR
    subgraph Sources
        OSM["OpenStreetMap<br/>roads, buildings, land use"]
        GPT["My ChatGPT images<br/>textures, facades, cut-outs"]
        TR["TRELLIS.2 on the Mac<br/>image to 3D"]
        PV["Unreal sample tree<br/>Procedural Vegetation"]
        MH["MetaHuman<br/>hero body and head"]
    end
    subgraph Offline["Offline tools: Python + Blender"]
        MAP["tools/map<br/>chunks, roads, markings"]
        HERO["tools/hero<br/>building kit, streets, towers"]
        CITY["tools/city<br/>houses, dressing, valley"]
        BL["tools/blender<br/>clean-up, trees, tower paint"]
        CH["tools/character<br/>body, head, garments"]
    end
    BUILD[("build/<br/>GLB, FBX, JSON, textures")]
    subgraph UE["Unreal Engine 5.8"]
        IMP["tools/unreal<br/>headless import and place"]
        LVL["L_KarachiCity<br/>World Partition level"]
        CPP["C++ game module<br/>walk, drive, map, weather"]
    end
    GAME["Mac game build"]

    OSM --> MAP
    GPT --> HERO
    GPT --> CITY
    GPT --> BL
    TR --> BL
    PV --> BL
    MH --> CH
    MAP --> BUILD
    HERO --> BUILD
    CITY --> BUILD
    BL --> BUILD
    CH --> BUILD
    BUILD --> IMP --> LVL
    LVL --> GAME
    CPP --> GAME
```

---

## Workflows

### Map pipeline (whole city)

```mermaid
flowchart LR
    R["world/regions.json<br/>district boxes"] --> F["map/fetch.py<br/>download OSM"]
    F --> B["map/build.py<br/>400 m chunks"]
    B --> C["map/compact_world.py<br/>pull districts together"]
    C --> E["unreal/export_for_unreal.py<br/>build/unreal"]
    E --> I["unreal/import_world.py<br/>runs inside Unreal"]
    I --> L["L_KarachiCity level"]
    L --> X["fix_world.py + look_upgrade.py<br/>in-place fixes and light"]
```

### Hero street pipeline

Every new street copies `burns_road.py` with its own styles and goes through the same chain. Nothing goes into the
level before I have seen a render and approved it.

```mermaid
flowchart TD
    T["textures.py + user_textures.py<br/>materials from my images"] --> K["kit.py<br/>styles, facades, balconies, shops"]
    G["goods.py<br/>3D shop stock"] --> K
    K --> S["burns_road.py<br/>street on real OSM footprints"]
    S --> P["preview.py<br/>Blender preview render"]
    P --> A{"Approved?"}
    A -- no --> K
    A -- yes --> X["strip_chunks.py<br/>cut old buildings out"]
    X --> HI["hero_import.py<br/>import into Unreal"]
    HI --> HP["hero_place.py<br/>place and set the look"]
    HP --> R["check/render.sh<br/>check renders"]
    R --> A2{"Approved?"}
    A2 -- no --> HP
    A2 -- yes --> HC["hero_commit.py<br/>save the level"]
    HC --> HV["hero_verify.py<br/>reload and check"]
```

### Asset pipeline (my images to 3D props)

```mermaid
flowchart LR
    P["Exact prompt<br/>docs/*-prompts.md"] --> C["ChatGPT image<br/>template attached"]
    C --> V["Apple Vision cut-out<br/>transparent PNG"]
    V --> T["TRELLIS.2 MLX<br/>image to 3D on the M4"]
    T --> B["Blender headless<br/>scale, pivot, decimate, bake"]
    B --> PR["Preview sheet"]
    PR --> OK{"Approved?"}
    OK -- no --> P
    OK -- yes --> UE["Unreal import<br/>prop_import.py"]
```

The prompts are in `docs/texture-prompts.md`, `asset-prompts.md`, `clifton-prop-prompts.md`,
`shop-prop-prompts.md`, `billboard-prompts.md` and `tower-texture-prompts.md`. Batches run through queue scripts such as
`tools/props/queue_clifton.sh`.

### Character pipeline

```mermaid
flowchart LR
    S["Reference sheets<br/>turnarounds, faces, outfits"] --> M["MetaHuman<br/>body and head"]
    M --> PR["mh_probe.py<br/>front and side renders"]
    PR --> BR["body_ratio.py<br/>compare proportions"]
    PR --> EW["edit_warp.py<br/>reshape head from my paint-overs"]
    BR --> M
    EW --> M
    M --> D["garments/drape.py<br/>shalwar kameez, Blender cloth"]
    D --> EX["garments/export_outfit.py<br/>skinned FBX"]
    EX --> UE["Unreal"]
```

---

## How I used Kiro

I used Kiro as the engineering partner that writes and runs the pipeline. I decide what the city should look like,
make the images and approve every result. Kiro turns that into scripts, runs Python, Blender and headless Unreal from
the terminal, and shows me renders before anything is saved.

### Steering files are the project's memory
The three files in [`.kiro/steering/`](.kiro/steering/) are loaded into every Kiro chat. They mean Kiro starts each
session knowing the project without me explaining it again.

| File | What it holds |
|---|---|
| `product.md` | what we are building, the quality bar, how I work with the AI (preview first, no game build unless asked), the respect rules |
| `tech.md` | every path, how to run Unreal headless, build commands, and the hard-won Unreal gotchas |
| `structure.md` | how the pipelines fit together, which script does which step, current status and what's next |

I keep `structure.md` up to date after each big step, so the status in it is always current.

```mermaid
flowchart LR
    P["product.md<br/>goal + rules"] --> K(("Kiro chat"))
    T["tech.md<br/>paths + gotchas"] --> K
    S["structure.md<br/>pipelines + status"] --> K
    K --> W["Scripts and runs"]
    W --> U["structure.md updated"]
    U --> S
```

### Specs for big jobs, Vibe chats for small ones
From my guide [`docs/kiro-guide.md`](docs/kiro-guide.md):
- **Spec** (requirements, then design, then tasks done one by one) for big jobs like a new hero street.
- **Vibe chat** for small fixes, for example "make the pink walls less pink".
- Every request ends with the same rule: *show me renders before saving the level, and don't make a game build unless
  I ask.*

### The working loop

```mermaid
sequenceDiagram
    actor Me as Owner
    participant K as Kiro
    participant T as Python and Blender
    participant U as Unreal headless
    Me->>K: Request in a Vibe chat or a Spec
    K->>K: Reads the steering files
    K->>T: Writes or changes a script and runs it
    T-->>K: Meshes, textures, preview renders
    K->>U: headless.sh imports, render.sh check shots
    U-->>K: Renders in build/check
    K-->>Me: Renders and a plain-language report
    Me->>K: Approve, or ask for changes
    K->>U: Commit script saves the level
    K->>K: Updates structure.md
```

### Kiro as a reviewer
Before building Clifton I asked Kiro to review my plan. It raised 11 points, and I checked each one against the code
and the data. All 11 were correct, and the plan changed because of them (`docs/clifton-study.md`, section 8):
- The hero chain was hard-wired to Burns Road. Kiro confirmed it in the code, so the first job became making it work
  for any street.
- The first piece was too big, so I cut it down to three villa styles on a 250 m street.
- OSM misses many DHA houses, and tag patterns can come from one mapper's batch, not from reality.
- Plot sizes, by-law sources, patterned textures, the frame-rate baseline and the walking direction (so the Bahria
  Icon tower stays in view) were all fixed.

### Work Kiro did in the city
- **Softer light pass**: deeper soft shade under balconies and awnings, a paler and dustier sky
  (`hero_place.look()` and the weather defaults).
- **3D facades on the whole city**: 1.53 million facade pieces on 14,853 generic OSM buildings.
- Running the import, place, render and commit scripts in Unreal, following the rules in `tech.md` (back up the level
  first, keep distance fields off for bulk imports).

### Automatic game build after a Kiro session
[`tools/unreal/check/after_kiro_build.sh`](tools/unreal/check/after_kiro_build.sh) waits until Kiro has been quiet for
15 minutes, meaning no Unreal or build process is running and no files have changed. It then makes a fresh Mac game
build, but only if the current build is older than the latest change.

```mermaid
flowchart LR
    W["after_kiro_build.sh"] --> Q{"Kiro quiet for 15 min?<br/>no Unreal jobs, no changed files"}
    Q -- no --> S["wait 1 min"] --> Q
    Q -- yes --> N{"Game build older<br/>than the latest change?"}
    N -- no --> E["skip"]
    N -- yes --> C["cook_and_copy.sh<br/>fresh Mac build"]
```

---

## How I used Unreal Engine

### Setup
- **Unreal Engine 5.8.4** on a MacBook Air M4 with 16 GB. The engine sits on a portable SSD.
- One **World Partition** level, `/Game/Jinnistan/Maps/L_KarachiCity`, so districts stream in and out as you move.
- Plugins: Python Editor Script, Editor Scripting Utilities, Chaos Vehicles, Gameplay State Tree, Modeling Tools.
- Rendering: **Lumen** for light, **Nanite** for the detailed hero meshes, volumetric clouds and fog, and
  time-of-day weather from `JinnistanWeather`.

### Everything is placed by scripts
I don't drag things into the level by hand. About 8,400 lines of Python in `tools/unreal/` drive the editor:
- `tools/unreal/check/headless.sh <script.py>` runs `UnrealEditor-Cmd` with no window to import, place and save.
- `tools/unreal/check/render.sh <script.py> <name>` renders check images to `build/check/<name>/` without saving,
  so I can look before anything changes.
- Each layer has an import script and a separate commit script (`hero_commit.py`, `house_commit.py`,
  `valley_commit.py`, `dress_commit.py`), and `hero_verify.py` reloads the level and checks it.
- `tools/unreal/placement/cook_and_copy.sh` cooks and signs the Mac game build.

### Lessons learned on the M4
These are recorded in `tech.md` so they are never relearned:

| Problem | Fix |
|---|---|
| Bulk import took 90 minutes | `r.GenerateMeshDistanceFields=False` during import: 4 minutes |
| Lumen painted black blotches on wide meshes | `affect_distance_field_lighting=False` plus simple proxy volumes |
| Hero meshes looked spiky or half loaded | Nanite `target_minimum_residency_in_kb = 16384` |
| Two-sided leaves went black | world-space normals (`VertexNormalWS`, tangent-space normal off) |
| Cloud shadows cost 41 ms per frame | `r.VolumetricCloud.ShadowMap 0`, set in C++ |
| Packaged game showed the default material | set `used_with_nanite=True` on materials made headless |
| Re-import kept old textures | delete the asset folder or use a new file name |
| The SSD broke the app signature | the cook script re-signs the app (`._` files) |

### In the game
- Walk, ride the 70cc bike, drive, or fly the helicopter.
- The minimap and a 3D map with zoom buttons.
- Fast travel to 9 places, plus start options such as `-JinnPlace="Burns Road" -JinnYaw=-95`.
- `-JinnPerf` writes the frame rate to the log, and `tools/unreal/check/perf.sh` measures it.

---

## Graphs

### Code by language

```mermaid
pie showData
    title Lines of code by language
    "Python tools" : 31703
    "C++ game module" : 2622
    "JavaScript web viewer" : 2024
    "Shell scripts" : 779
```

### Where the tool code is

```mermaid
xychart-beta
    title "Lines in each tools folder"
    x-axis [unreal, hero, city, character, map, props, blender, mapplan]
    y-axis "Lines" 0 --> 9000
    bar [8418, 7341, 6546, 3922, 3803, 2218, 1511, 691]
```

### Buildings per district

```mermaid
pie showData
    title Buildings per district
    "Saddar" : 6894
    "Sea View" : 6328
    "Clifton" : 3137
    "Mazar-e-Quaid" : 2020
    "Airport" : 383
    "Other" : 651
```

### Houses by type

```mermaid
pie showData
    title Houses placed on DHA and PECHS plots
    "dha80 (1980s DHA)" : 1298
    "warm (beige modern)" : 815
    "medit (Spanish villa)" : 586
    "cubist (white boxes)" : 553
    "seventies" : 411
    "V1 and V2 Clifton villas" : 229
    "pechs50 (1950s PECHS)" : 99
    "newbuild" : 81
    "bahria" : 63
    "luxe" : 58
```

### Frame rate on the MacBook Air M4

Measured in the game with `-JinnPerf` on 4 December, after the houses, street dressing and valley were added.
On 2 December, before the city-wide 3D facades, it ran at 50 to 60 fps on Medium.

```mermaid
xychart-beta
    title "Frames per second (4 Dec)"
    x-axis ["Burns Road", "Sea View", "Green Valley, lake path", "Green Valley, from above"]
    y-axis "fps" 0 --> 60
    bar [36, 33, 25, 50]
```

### Timeline

Dates before 2 December come from file dates. The git history starts on 2 December.

```mermaid
gantt
    title Build timeline, 2026
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Plan
    Roadmap and pitch                           :done, 2026-11-24, 1d
    section Prototype
    three.js viewer and first TRELLIS models     :done, 2026-11-25, 2d
    section Unreal
    Whole city from OSM in Unreal               :done, 2026-11-26, 5d
    Realism plan and Burns Road hero street     :done, 2026-12-01, 1d
    Clifton study, DHA, mall, towers, markings  :done, 2026-12-02, 1d
    Flyovers, sea fix, shops, petrol, houses    :done, 2026-12-03, 1d
    Green Valley, dressing, character, people   :done, 2026-12-04, 1d
```

---

## Repository layout

```
.kiro/steering/        Kiro steering: product.md, tech.md, structure.md
world/                 regions.json (district boxes on the Pakistan grid), setpieces.json
tools/
  map/                 OSM fetch, chunk build, compaction, road markings
  mapplan/             Karachi extraction and planning helpers
  hero/                building kit, hero streets, villas, DHA district, mall, towers, vehicles, nature
  city/                houses, street dressing, valley, forest, sea fix, map underlay
  blender/             headless Blender: clean-up, tree dressing, tower painting
  props/               image-to-3D prop queues (cut-out, TRELLIS, clean-up)
  character/           MetaHuman probes, body and head tools, garments
  unreal/              everything that runs inside Unreal: import, place, commit, verify, render, cook
  mlx-spatial/         TRELLIS.2 on Apple silicon (separate repo)
assets/
  ref/                 my reference images, previews, hero character sheets
  staging/             textures and models ready for Unreal
  game/                assets for the web viewer
docs/                  plans, research and ChatGPT prompt lists
src/                   early three.js web viewer
3d models/             first TRELLIS test models (Saddar)
```

`build/`, `dist/`, `node_modules/` and the downloaded OSM data are not in git. They are rebuilt by the tools.

### Docs worth reading
| Doc | About |
|---|---|
| `docs/realism-plan.md` | analysis of the reference videos, why ours looked fake (measured), each area's identity |
| `docs/clifton-study.md` | Clifton and DHA research and build plan, with Kiro's review |
| `docs/city-roads-roadmap.md` | ordinary city and roads: gaps, phases, frame-rate budget |
| `docs/houses-plan.md` | where houses belong, the 12 types, placement rules |
| `docs/characters-vehicles-npc-plan.md` | player, vehicles and NPC plan |
| `docs/mini-pakistan-roadmap.md` | how the world could grow to all of Pakistan |
| `docs/kiro-guide.md` | how to continue the project in Kiro |

---

## Running the tools

### Requirements
- A Mac with Apple silicon
- Unreal Engine 5.8, Blender 5.x, Python 3, Node.js (for the web viewer)

### Python tools
```bash
python3 -m venv tools/.venv
tools/.venv/bin/pip install numpy shapely pillow scipy pyproj
npm run map:fetch      # download OSM for the regions in world/regions.json
npm run map:build      # build the map chunks with a preview
```

### Unreal (headless)
```bash
tools/unreal/check/headless.sh tools/unreal/hero_import.py              # import, place, save
tools/unreal/check/render.sh  tools/unreal/hero_place.py check_name     # renders only, no save
```

> **Warning:** do not run `npm run unreal:export` (`export_for_unreal.py main()`) on an existing build. It deletes
> `build/unreal`, including the compacted `world.json`. Use `tools/unreal/reconvert_colors.py` instead.

### Web viewer (early prototype)
```bash
npm install
npm run dev            # http://localhost:5173
```

---

## Rules the project follows

- **Fictional shop names and brands only.** No real logos.
- **Mosques, shrines and Mazar-e-Quaid are respected.** They are never damaged and never used as fight locations, and
  no religious imagery goes on torn posters or dirty walls.
- **Preview first.** No new model, vehicle or street goes into the game before I've seen a render and approved it.
- **Realistic, not game-like.** Soft hazy daylight, dust, grime that has a cause, messy wires and real materials.

---

## What's next

- Bring the Clifton and DHA streets (built offline) into Unreal.
- An Airport road hero street with glass offices, flyovers and billboards with fictional brands.
- Vehicles: 19 of my own designs are made and waiting for approval.

---

## Credits

- Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, available under the
  [ODbL](https://opendatacommons.org/licenses/odbl/).
- Image to 3D: TRELLIS.2 running on Apple silicon through `mlx-spatial`. Its bundled background remover (RMBG-2.0)
  is non-commercial, so I feed it images that already have transparency.
- Character: Epic Games MetaHuman. Trees: Unreal Engine's Procedural Vegetation sample.
- Built with Unreal Engine, Blender, three.js and [Kiro](https://kiro.dev).
