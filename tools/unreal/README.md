# Jinnistan in Unreal Engine 5

The same map the web viewer shows, rebuilt inside Unreal: real OSM streets and buildings, Karachi facades,
trees, palms, street lights, roof tanks, sea with surf, Lumen lighting and a physical sky.

```
tools/map/build.py ──▶ assets/game/world ──export_for_unreal.py──▶ build/unreal ──import_world.py (in Unreal)──▶ /Game/Jinnistan
```

> Status: the exporter has been run and its GLBs pass the Khronos glTF validator. `import_world.py` has
> **not been run inside Unreal yet** (Unreal wasn't installed when it was written). Expect a first-run
> fix or two; the Output Log lines starting with `[jinnistan]` say how far it got.

## 1. Install (one time)

1. Free about 60 GB, or connect the Samsung SSD.
2. Install the **Epic Games Launcher** from epicgames.com and sign in.
3. Unreal Engine → Library → Engine Versions → **+** → latest 5.x → Install. Pick the SSD as the location;
   under Options keep only the macOS target (skip iOS / Android / Linux) to save space.
4. Install **Xcode** from the App Store (needed to package a Mac build; the editor runs without it).
5. Create a project: **Games → Blank**, Blueprint, no starter content, quality preset Maximum.
6. Edit → Plugins: enable **Python Editor Script Plugin** (glTF import via Interchange is on by default in UE5).
   Restart the editor.

## 2. Export the map (in this repo)

```bash
tools/.venv/bin/python tools/unreal/export_for_unreal.py
```

## 3. Import inside Unreal

Tools → **Execute Python Script…** → pick `tools/unreal/import_world.py`.

First time, try a small slice: open the script and set `ONLY_REGIONS = ["karachi-saddar"]` (or
`MAX_CHUNKS = 40`). The whole of Karachi is 407 chunks + 397 tiles and takes a while to import.

It creates:

| Asset | What |
| --- | --- |
| `/Game/Jinnistan/Maps/L_Karachi` | the level: chunks on the national grid, ground plane, sun, sky atmosphere, sky light, haze, clouds, PlayerStart in Saddar |
| `/Game/Jinnistan/Materials/M_Facade` | facade atlas shader: apartment / old stone / block / glass tower / bungalow / shopfront styles per building, reflective glass, `Night` and `EmissiveStrength` parameters for lit windows and signs |
| `M_Surface` + `MI_*` | textured asphalt, concrete, paving, grass, sand, dirt, gravel (CC0 ambientCG), tinted by vertex colour |
| `M_Water`, `M_Surf`, `M_Ground`, `M_Paint` | sea with panning normals, shoreline foam, world-aligned dusty ground, markings/props |
| `Jinnistan_Instances` actor | hierarchical instanced trees, palms, street lights, water tanks |

Night: open `M_Facade`, set `Night` to 1, and turn the Sun's intensity down (or animate both later).

## How placement works

`world.json` stores every position in metres (east, south) from one origin on the national grid. Before
placing anything the script imports `SM_Calibration` (a triangle 10 m east, 20 m south, 5 m up) and reads
its bounds to learn how Unreal's glTF importer maps axes and units, so chunks line up regardless of
importer version. Unreal's large world coordinates mean the same grid can later hold all of Pakistan;
switch the level to World Partition when more cities are added.

Facade data that the web build keeps in a custom `_FACADE` vertex attribute is moved to UV channel 1 for
Unreal (`u = family + seed`, `v = shopfront family + 1`).

## Web build

Unreal can't export to the web. The three.js viewer (`npm run dev`) stays the web/Devpost build; both
read the same map pipeline output.
