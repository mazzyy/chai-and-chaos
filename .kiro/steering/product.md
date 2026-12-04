---
inclusion: always
---

# Jinnistan: what we are building

An open-world game set in a realistic Karachi, built in **Unreal Engine 5.8** on a MacBook Air M4 (16 GB).
Long-term goal: district by district, then all of Pakistan in one world. Working title: Jinnistan.

## The quality bar
- Target look: the "Karachi in Unreal Engine 5" reference videos. Small areas in extreme detail, every area clearly
  different (Saddar colonial bazaar ≠ Clifton/DHA villas and towers ≠ Sea View seafront ≠ Airport road).
- Realistic, never "game-y": soft hazy daylight, dust, grime with a cause, messy wires, real materials.
- Work **one hero street at a time** to reference quality, not thin coverage everywhere.
- **Street people (NPCs):** owner asked for them on 4 Dec. Use the owner's character models (`~/Downloads/charactors`), hero streets first (Burns Road), then the rest after approval.

## How the owner works with the AI
- The owner makes images in ChatGPT and 3D models on Hugging Face / local TRELLIS when asked.
  Give exact prompts (see `docs/texture-prompts.md`, `docs/tower-texture-prompts.md`, `docs/asset-prompts.md`).
  ChatGPT must get the **picture attached**, one image per request, same size as the template.
- **Show a preview render and wait for approval** before a new model, vehicle or street goes into the game.
- **Do not package a game build unless asked.** Save the Unreal level, show renders, report.
- Explain in plain language; the owner is not a programmer.

## Rules
- Fictional shop names and brands only. No real logos.
- Mosques, shrines and Mazar-e-Quaid are respected: never damaged, never fight locations; no religious imagery
  on torn posters or dirty walls.
- Map data © OpenStreetMap contributors (ODbL) – keep the credit.
- TRELLIS's bundled background remover (RMBG-2.0) is non-commercial: feed it images that already have transparency.
