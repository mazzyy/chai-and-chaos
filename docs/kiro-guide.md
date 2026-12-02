# Continuing Jinnistan in Kiro

## 1. Set up (once)
1. Install Kiro from https://kiro.dev and sign in.
2. **File → Open Folder** → `Desktop/Projects/GTA Pakistan` (this folder, not the Unreal project).
3. Connect the Crucial SSD before every session: Unreal lives on it.
4. In the Kiro panel, open **Steering**. You should see `product.md`, `tech.md`, `structure.md`. Kiro reads them in every
   chat; they hold everything it needs (paths, how to run Unreal, the rules you set, what is done, what is next).
   Do **not** press "Generate Steering Docs": it would overwrite them with a weaker guess.
5. Allow Kiro to run terminal commands (it asks the first time). The work is mostly commands: Python, Blender, Unreal.

## 2. How to ask
- Use a **Spec** (Kiro writes requirements → design → tasks, then does the tasks one by one) for a big job like a new street.
- Use a normal **Vibe** chat for small things ("make the pink walls less pink").
- Always end with: *"Show me renders before saving the level. Don't make a game build unless I ask."*

## 3. First three jobs (paste one at a time)

**Softer light (Vibe chat):**
> Make the daylight softer and more like the reference videos: deeper soft shade under balconies and awnings, a brighter,
> dustier, hazier sky (pale, not dark blue), less contrast. Change `hero_place.look()` and the weather defaults in
> `JinnistanWeather.cpp`. Render Burns Road and the Mazar with `tools/unreal/check/render.sh` before and after, and show me
> both. Don't save the level until I approve.

**Clifton street (Spec):**
> New hero street in Clifton / DHA, like Burns Road but a posh residential area. First research how real Clifton and DHA
> houses look (white and cream modern villas, high boundary walls with gates, guard rooms, bougainvillea, neem and palm
> trees, wide tree-lined roads, tiled footpaths) and write it into the design. Pick a real street near Bahria Icon from the
> OSM data. Build it with a new script like `tools/hero/burns_road.py` and the same import / place / verify chain.
> Tell me which textures or models to make in ChatGPT, with exact prompts.

**Airport road (Spec):** same, for Shahrah-e-Faisal near the airport: glass offices, flyovers, billboards (fictional brands).

## 4. Tips
- Kiro doesn't know our chat history; if something seems forgotten, point it to the steering files or `docs/realism-plan.md`.
- One AI at a time on the same files: don't let me and Kiro change the Unreal level at the same moment.
- Before big changes ask Kiro to back up: *"Back up the level like tech.md says."*
- Long Unreal jobs take 2–15 minutes; that's normal.
- Kiro hackathon: the `.kiro` folder must be in the repo you submit, and Kiro work should be done in Kiro.
