## Inspiration
Karachi is a city of more than 20 million people, and it almost never appears in games. When it does, it looks like a generic desert town. I wanted to walk down Burns Road and see the colonial balconies, the tangled wires, the tea stalls and the dust in the afternoon light. I wanted to drive from there to Clifton's white villas and towers and feel that each place is different. Then I saw the "Karachi in Unreal Engine 5" videos and realised one person could get close to that look with today's tools. My question was whether one developer, working with Kiro on a MacBook Air, could build a real city instead of a fake one.

## What it does
**Chai and Chaos** (working title *Jinnistan*) is an open-world game set in a realistic Karachi, built in **Unreal Engine 5.8**. You can walk or drive through a city built from real OpenStreetMap data:

- **About 64 km² of the real city:** 19,413 buildings, 1,200 km of roads with correct lane markings and 6,246 street lights. Rooftops carry about 30,000 water tanks and 5,800 satellite dishes.
- **Five districts that each look different:** Saddar, Mazar-e-Quaid and Jamshed Quarters, Clifton, Sea View and the Airport.
- **Burns Road, a hero street at high detail:** colonial facades, recessed shops stocked with 3D goods, tea stalls, messy wires, fictional shop boards in Urdu and English, and street people (walkers, talking groups, shop workers and tea makers).
- **4,194 houses on real DHA and PECHS plots,** in 12 house types from 1950s PECHS homes to new luxury villas.
- **Landmarks:** the Bahria Icon, Emaar and Parsa towers, Empress Market and Mazar-e-Quaid.
- **Green Valley:** a forest valley with a lake, jetties and a pink blossom grove.
- **Game features:** a minimap, a 3D city map with zoom, fast travel to 9 places, time of day, weather and rain, and quality settings.
- **Runs at 50–60 fps** on Medium on a MacBook Air M4 (16 GB).

## How I built it
I joined tools that don't normally work together into one pipeline, and Kiro was the engineer that wrote and ran every step:

1. **OpenStreetMap → Python.** I put every district on one national grid for all of Pakistan. Python scripts turn the map data into 400 m chunks with buildings, roads, pavements, kerbs and facades.
2. **ChatGPT → materials.** I made wall, shop-front and tower images in ChatGPT. Kiro wrote the scripts that turn them into tileable materials and cut-outs.
3. **Photos → TRELLIS and Apple Vision → 3D props.** AC units, barriers, kiosks and water coolers went from a picture to a 3D model.
4. **Blender, run headless.** It paints my elevation images onto the tower models, adds leaves to trees exported from Unreal, and prepares the street people.
5. **Unreal Engine 5, headless and in C++.** Kiro ran the imports, placement and render checks from the terminal. It also wrote the game code: player controller, weather, grass, crowds and the map.

### How I used Kiro
- **Steering files are the project's memory.** `product.md`, `tech.md` and `structure.md` load into every chat. They hold the quality bar, the respect rules, every path and command, and a list of Unreal problems we solved the hard way. Kiro starts each session already knowing the project, and it updates the status in `structure.md` after each big step.
- **A preview-first loop.** Kiro writes a script, runs it, renders check shots and shows me the images. Nothing is saved to the level until I approve it.
- **Kiro as a reviewer.** Before Clifton I asked Kiro to review my plan. It raised 11 points, I checked every one against the code and the data, and all 11 were correct. The plan changed because of them.
- **Automation.** A script waits until Kiro has been idle for 15 minutes, then makes a fresh game build only if something changed.

## Challenges I ran into
- **A 16 GB laptop.** I had to build a whole city on a MacBook Air with 10–25 GB of free disk. A bulk import took 90 minutes until we found that turning off distance fields brought it down to 4 minutes.
- **Unreal problems that only show up in a real build:**
  - Lumen painted black blotches on wide meshes.
  - Leaves went black until they used world-space normals.
  - Nanite buildings looked spiky until we set a minimum memory size.
  - Re-imported textures silently kept their old pixels.
  - Cloud shadows cost 41 ms per frame on the M4.

  Each fix went into the steering file so it never had to be found twice.
- **Making it look real, not game-like.** The first version looked fake. We measured why: the light was too hard, the colours too clean, and every area looked the same. Then we rebuilt one street at a time to the quality of the reference videos.
- **OSM gaps.** OpenStreetMap is missing many DHA houses, and some patterns in the data come from one mapper's batch, not from the real city.

## Accomplishments that I'm proud of
- One person built a playable, recognisable Karachi in about a month.
- Burns Road looks like Burns Road. The before-and-after is the clearest proof.
- The pipeline can rebuild the whole city from map data, and a new hero street is a new script, not a new project.
- Every district has its own identity: the Saddar bazaar, Clifton villas, the Sea View seafront and the Airport road.
- The rules held throughout. All brands and shop names are fictional. Mosques, shrines and Mazar-e-Quaid are treated with respect and are never damaged.

## What I learned
- Steering files changed how I work with AI. Once the rules and gotchas were written down, Kiro stopped repeating old mistakes.
- Showing a render before saving matters more than anything else in a 3D project. Most problems are only visible in a picture.
- Detail in one small area beats thin coverage everywhere.
- You don't need to be a programmer to direct a large technical project. You need clear goals, clear rules and the discipline to approve every step.

## What's next for Chai and Chaos
- Bring the finished Clifton and DHA district (33 lanes, 314 villas) and the seafront mall block into Unreal.
- Airport road: glass offices, flyovers and billboards.
- Rickshaws, buses and cars on Burns Road (designs are waiting for approval), and street people across the city.
- More hero streets, district by district, and in the end all of Pakistan in one world. The national grid is already set up for it.

---

*Map data © OpenStreetMap contributors ([ODbL](https://opendatacommons.org/licenses/odbl/)).*
