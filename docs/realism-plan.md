# Jinnistan: realism plan (1 Dec 2026)

From the two reference videos (Karachi in Unreal Engine 5) compared with our own Unreal renders.
The videos are inspiration for density, light and materials. We build our own streets from OpenStreetMap
and our own models, with fictional shop names, not a copy of that game's scenes.

## What the reference videos do

| # | What you see | Where |
|---|---|---|
| 1 | **A very small area in extreme detail**: one Saddar junction, one apartment street, one courtyard | both |
| 2 | **Every building is different**: pink, teal, ochre, brown stone, cream; curved corner blocks, gables, arches | YouTube 3:40-6:20 |
| 3 | **Balconies are real geometry**: railings, bamboo screens, grilles, laundry, curtains, AC units behind them | both |
| 4 | **Shops have depth**: recessed openings, steel shutters, fascia boards, awnings, steps, counters, dark interiors | both |
| 5 | **Wire chaos**: leaning poles, dozens of sagging cables per pole, cables drooping across shopfronts | both |
| 6 | **Dirt with a cause**: rain streaks under ledges, peeling plaster, damp base, stained walls, hand-painted Urdu | Reddit |
| 7 | **Messy ground**: broken paving slabs, dust along kerbs, litter, yellow/black kerbs, central median | both |
| 8 | **Parked street life**: hatchbacks, pickups, vans, rickshaws, rows of motorbikes, painted buses, plastic chairs | both |
| 9 | **Soft light**: pale hazy sky, low saturation, strong contact shadow under balconies, long shadows | both |

## Why ours looks fake (measured)

| Gap | Ours now | Target |
|---|---|---|
| Facade detail | 18 textures for the whole city, 240 px per cell, flat walls | area kits, 1024-2048 px per storey bay, real depth |
| Building variety | same stone / apartment / tower pattern repeated | 8-12 distinct buildings per hero street |
| Shopfronts | flat painted strip and a signboard | recessed 3D shop units |
| Balconies | 53,485 copies of **one** balcony model | 5-6 types per area, with clutter |
| Trees | one round "ball" tree, 57,117 copies | 4 species: neem, banyan, gulmohar, date palm |
| Paving | one red brick texture everywhere | grey slabs (Saddar), tuff tiles (Clifton), dust verge (Airport) |
| Light | orange, saturated, black shadows | pale haze, lower saturation, filled shadows |
| Scale | 12 x 14 km at the same medium detail | hero streets at full detail, the rest as backdrop |

## Every area gets its own identity

| | Saddar / Burns Road | Clifton | Sea View | Airport / Shahrah-e-Faisal | Mazar / Jamshed Quarters |
|---|---|---|---|---|---|
| Buildings | colonial stone, art-deco corners, painted 4-5 storey walk-ups, continuous row | white villas behind walls, glass plazas | tall slim apartment towers, villas | glass and concrete offices, hotels, terminal, hangars | 1940s-60s bungalows, cream flats with verandas |
| Colours | ochre, pink, teal, brown stone | white, grey, travertine | off-white, salt-stained | grey concrete, blue glass | cream, pale yellow, green trim |
| Ground floor | shops, shutters, awnings, food stalls | boundary walls, gates, guard cabins | cafes, promenade wall | showrooms, petrol pumps, service road | gates, small corner shops |
| Street | narrow, wires, carts, kerb stripes | wide, tree median, tiled pavement | dual road, palms, sand drift | 8 lanes, flyovers, footbridges, billboards | shady, quiet, speed breakers |
| Trees | few, dusty neem / banyan | gulmohar, bougainvillea, hedges | palms | median shrubs, dust | neem avenues, lawn |
| Light mood | dusty, hazy | clean, bright | sea haze, strong glare | dry, flat | dappled shade |

## Order of work

1. **Light and ground pass, whole city** (Claude): softer grade, paving and kerbs per area, less orange.
2. **Hero street 1: Burns Road / Preedy Street, about 250 m** to reference quality.
3. Hero street 2: a Clifton villa street and plaza.
4. Hero street 3: Shahrah-e-Faisal towards the Airport terminal.
5. Use the same kits to lift the rest of each district.

## Who makes what

**Claude:** modular building kits in Blender (walls, windows, balconies, shop units, parapets), wires and poles,
kerbs, road decals, dirt, lighting, placement, per-area look, performance on the M4 Air.

**You, textures and images (most useful first).** Straight-on, flat light, no perspective, no people, no real brands:

| # | Make | Format |
|---|---|---|
| T1 | 6 Saddar wall textures: pink, teal, ochre, cream plaster (peeling, rain-streaked), brown Gizri stone, bare concrete | 2048 px, seamless tile |
| T2 | 6 Saddar facade bays, front view: one storey, one window and surround each (arched colonial, art-deco, 60s grille, wooden shutter, boarded, AC hole) | 2048 px, straight-on |
| T3 | 8 steel shutters and shop doors, straight-on: closed, half open, rusty, painted Urdu lettering | 1024 px |
| T4 | 12 fictional shop boards, Urdu and English: ice cream, chai, tailor, nihari, mobile, pharmacy | 2048 x 512 |
| T5 | 4 ground textures: broken grey slabs, patched asphalt, dusty verge, tuff tiles | 2048 px, seamless |
| T6 | 1 dirt sheet: streaks, leaks, posters, torn bills, on transparent background | 4096 px PNG |
| T7 | 4 Clifton villa fronts and 4 boundary walls with gates, straight-on | 2048 px |

**You, 3D models.** Simple objects in local TRELLIS.2 (transparent-background PNG input); detailed ones on Hugging Face:

| # | Object | Tool |
|---|---|---|
| M1 | Motorbike (Karachi 70cc style, no badge) | Hugging Face |
| M2 | Old boxy hatchback, pickup, hi-roof van (no badges) | Hugging Face |
| M3 | Auto-rickshaw, painted minibus | Hugging Face |
| M4 | Wooden electric pole head with insulators and meter boxes | local TRELLIS.2 |
| M5 | Balcony clutter: laundry line, bamboo screen, dish, water cooler | local TRELLIS.2 |
| M6 | Street clutter: chair stack, stool, handcart, rubbish heap, gas cylinder, ice-cream fridge | local TRELLIS.2 |
| M7 | Street trees: neem, banyan, gulmohar | neither tool is good at leaves: Claude builds these |

Image-to-3D is weak at whole buildings (melted windows, black holes), so buildings come from the Blender kit with
your textures on them. Licences: the Hunyuan3D licence excludes the EU, and TRELLIS's built-in background remover
(RMBG-2.0) is non-commercial, so feed it images that already have a transparent background.

**First batch to unblock hero street 1: T1, T2, T3, T4, M1, M2.**
