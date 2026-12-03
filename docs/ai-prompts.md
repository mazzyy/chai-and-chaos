# AI prompts, in order (copy-paste ready)

Every prompt below is complete on its own: copy the whole block into your image or video model.
Each one already says what to avoid, so it works even in tools without a "negative prompt" box.

- **Prompts 1–22: images** (stills for building textures, ground textures, TRELLIS objects, the character).
- **Prompts 23–36: videos** (slow orbits and tracking shots; I pull the sharpest frames from them, and
  several angles of the same object give TRELLIS and later multi-view tools a better 3D result).
- **Prompts 56–68: the hero character** (face choices, outfit turnarounds, details, Sindhi outfit extras; replaces Prompt 22).

Save each result with the **file name** shown, into the folder shown. Generate 2–3 versions of each and
send them all; I pick the cleanest. Check the model's terms allow commercial use if the game will be sold.

---

# Part 1 · Images

## A. Building fronts → `assets/ref/facades/`  (aspect ratio 3:2 landscape)

### Prompt 1 · `saddar-stone.jpg`
```
Photorealistic straight-on front elevation photograph of an old British colonial-era building in Saddar, Karachi, Pakistan. The wall is built from weathered yellow-ochre Jodhpur sandstone blocks with visible mortar lines, dust, black rain streaks below the window sills and small patches of repaired cement. Two storeys and four window bays are visible. Each bay has a tall arched window with a carved stone surround and faded dark-green wooden louvered shutters, one pair of shutters half open showing dark glass behind. The upper floor has a small cast-iron balcony with a curved railing. A decorative stone cornice runs along the top and a plain stone band between the floors. Camera exactly perpendicular to the wall at the middle height of the building, no perspective, vertical lines perfectly vertical, the wall fills the entire frame edge to edge. Soft flat overcast daylight, no hard shadows, natural colours, high detail, sharp, 8K texture photograph.
Avoid: people, faces, cars, motorbikes, electric wires crossing the wall, readable text, logos, watermark, tilted or wide-angle perspective, fisheye, sky, ground, blur, cartoon, illustration, 3D render.
```

### Prompt 2 · `apartment.jpg`
```
Photorealistic straight-on front elevation photograph of a typical 1980s concrete apartment block in Karachi, Pakistan. Sun-faded beige plaster wall with water stains, hairline cracks and patches of darker repainting. Three storeys and four window bays are visible. Every window is a plain rectangle with an aluminium frame and black steel security grilles in a simple square pattern, and a thin concrete sunshade (chajja) above it. Two windows have white split air-conditioner units mounted below them on metal brackets with a dripping water stain beneath. The middle bays have narrow concrete balconies with black iron railings, one with clothes hanging on a line and a potted plant. A thin concrete band marks each floor. Camera exactly perpendicular to the wall, no perspective, vertical lines perfectly vertical, the wall fills the entire frame. Soft flat overcast daylight, no hard shadows, natural colours, high detail, sharp, 8K texture photograph.
Avoid: people, faces, cars, wires crossing the wall, readable text, logos, watermark, tilted or wide-angle perspective, fisheye, sky, ground, blur, cartoon, illustration, 3D render.
```

### Prompt 3 · `shopfront.jpg`
```
Photorealistic straight-on photograph of the ground floor of a commercial building in Saddar, Karachi, Pakistan, showing three narrow shops side by side between square concrete pillars. Left shop: grey corrugated metal rolling shutter fully closed, scratched and dusty. Middle shop: shutter half raised, showing a dim interior with shelves of colourful packaged goods. Right shop: shutter fully open, a lit interior with a glass counter. Above each shop is a blank rectangular signboard in a different faded colour (red, blue, yellow) with no letters, and a sun-bleached fabric awning. A raised tiled step runs along the front. The upper floor wall starts at the top edge of the frame. Camera exactly perpendicular to the shopfronts at head height, no perspective, vertical lines perfectly vertical, the shopfronts fill the entire frame. Soft flat overcast daylight, natural colours, high detail, sharp, 8K texture photograph.
Avoid: people, faces, shopkeepers, cars, motorbikes, any readable text or letters on the signs, brand logos, watermark, tilted or wide-angle perspective, fisheye, blur, cartoon, illustration, 3D render.
```

### Prompt 4 · `bungalow.jpg`
```
Photorealistic straight-on front elevation photograph of a modern two-storey family house in DHA, Karachi, Pakistan. Smooth white and cream plaster walls with slight dust staining, large rectangular windows with dark grey aluminium frames and tinted glass, a first-floor balcony with a clear glass railing, a flat roof with a short parapet. In front, a 2.5 metre high boundary wall in matching cream plaster with a black steel sliding gate made of vertical bars, and pink bougainvillea flowers spilling over the wall. Camera exactly perpendicular to the house at the middle of the facade, no perspective, vertical lines perfectly vertical, the house and wall fill the entire frame. Soft flat overcast daylight, no hard shadows, natural colours, high detail, sharp, 8K texture photograph.
Avoid: people, faces, cars, readable text, house numbers, logos, watermark, tilted or wide-angle perspective, fisheye, large sky area, blur, cartoon, illustration, 3D render.
```

### Prompt 5 · `block.jpg`
```
Photorealistic straight-on front elevation photograph of a plain concrete commercial office building on Shahrah-e-Faisal, Karachi, Pakistan. Grey-beige exposed concrete wall, four storeys visible, each storey with one long horizontal ribbon of dark tinted glass windows divided by thin aluminium mullions, and a solid concrete band between floors with grey dust streaks running down from each window sill. Camera exactly perpendicular to the wall, no perspective, vertical lines perfectly vertical, the wall fills the entire frame. Soft flat overcast daylight, no hard shadows, natural colours, high detail, sharp, 8K texture photograph.
Avoid: people, faces, cars, readable text, signs, logos, watermark, tilted or wide-angle perspective, fisheye, sky, ground, blur, cartoon, illustration, 3D render.
```

### Prompt 6 · `tower.jpg`
```
Photorealistic straight-on photograph of a section of a modern glass high-rise tower in Clifton, Karachi, Pakistan, showing six floors. Blue-green reflective curtain-wall glass panels in a regular grid with silver aluminium mullions, a thin grey concrete or metal spandrel band at every floor, faint reflections of clouds in the glass, slight dust at the panel edges. Camera exactly perpendicular to the facade, no perspective, vertical lines perfectly vertical, the facade fills the entire frame. Soft daylight, natural colours, high detail, sharp, 8K texture photograph.
Avoid: people, cars, readable text, logos, watermark, tilted or wide-angle perspective, fisheye, sky, ground, blur, cartoon, illustration, 3D render.
```

### Prompt 7 · `roof.jpg`  (aspect ratio 1:1)
```
Photorealistic top-down photograph looking straight down onto a flat concrete rooftop in Karachi, Pakistan. Grey weathered concrete surface with dust, dark water stains and patched cracks, a low plastered parapet wall around the edge, two black ribbed plastic water tanks on a small brick platform, a small square stair room with a metal door, a white satellite dish, a few loose cables and an old plastic chair. Camera directly overhead, looking straight down, no perspective, the roof fills the entire frame. Harsh midday sunlight with short shadows, natural colours, high detail, sharp, photograph.
Avoid: people, faces, readable text, logos, watermark, angled view, fisheye, blur, cartoon, illustration, 3D render.
```

## B. Ground textures → `assets/ref/facades/`  (aspect ratio 1:1)

### Prompt 8 · `footpath.jpg`
```
Photorealistic photograph looking straight down at a Karachi city footpath: square grey cement pavement tiles about 60 cm wide, some cracked and uneven, a few replaced with a slightly different shade, dust and sand in the joints, small paan and tea stains. Camera directly overhead, no perspective, even soft overcast light, no shadows, the pavement fills the entire frame, high detail, sharp, seamless texture photograph.
Avoid: feet, shoes, people, shadows of people, litter with text, logos, watermark, angled view, blur, cartoon, 3D render.
```

### Prompt 9 · `road.jpg`
```
Photorealistic photograph looking straight down at a worn asphalt road surface in Karachi, Pakistan: dark grey asphalt with lighter dusty patches, a few repaired rectangular patches of newer black asphalt, small cracks, fine sand at the edges, tyre marks. Camera directly overhead, no perspective, even soft overcast light, no shadows, the road fills the entire frame, high detail, sharp, seamless texture photograph.
Avoid: road markings, vehicles, people, shadows, text, logos, watermark, angled view, blur, cartoon, 3D render.
```

### Prompt 10 · `beach.jpg`
```
Photorealistic photograph looking straight down at the sand of Sea View beach, Karachi, Pakistan: fine light-brown sand with gentle wind ripples, scattered footprints, a few small shells, slightly darker damp patches. Camera directly overhead, no perspective, even soft daylight, no shadows, the sand fills the entire frame, high detail, sharp, seamless texture photograph.
Avoid: water, people, litter, text, logos, watermark, angled view, blur, cartoon, 3D render.
```

### Prompt 11 · `kerb.jpg`  (aspect ratio 3:2)
```
Photorealistic straight-on side photograph of a Karachi roadside kerb stone, about 20 cm tall, painted in alternating black and yellow stripes each about 50 cm long, paint chipped and faded, dust on top, a strip of asphalt below and footpath tiles above. Camera at kerb height, exactly perpendicular, no perspective, even soft overcast light, high detail, sharp, texture photograph.
Avoid: people, vehicles, text, logos, watermark, angled view, blur, cartoon, 3D render.
```

## C. Objects for TRELLIS → `assets/ref/props/`  (aspect ratio 1:1)

### Prompt 12 · `chai-stall.png`
```
Photorealistic product photograph of a traditional Pakistani roadside chai dhaba stall as a single object: a waist-high counter made of worn painted wood and dented steel sheet, a large blackened aluminium kettle on a single gas burner, a row of small glass tea cups upside down on a steel tray, a sugar tin and a milk pan. The whole stall is fully visible and centered, filling about 75 percent of the frame, seen in a three-quarter view from the front-left corner, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, no shadow on the background, sharp focus everywhere, realistic materials and wear.
Avoid: people, hands, other objects, text, letters, logos, watermark, cropped edges, busy background, blur, cartoon, illustration, 3D render.
```

### Prompt 13 · `charpai.png`
```
Photorealistic product photograph of a traditional Pakistani charpai bed: four turned and lacquered wooden legs with simple carved rings, a rectangular wooden frame, and a tightly woven natural jute rope surface in a diagonal pattern, slightly sagging and worn. The whole charpai is fully visible and centered, filling about 75 percent of the frame, three-quarter view from one corner, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, no shadow on the background, sharp focus everywhere.
Avoid: people, blankets, pillows, other objects, text, logos, watermark, cropped edges, busy background, blur, cartoon, illustration, 3D render.
```

### Prompt 14 · `food-cart.png`
```
Photorealistic product photograph of a Karachi bun kebab street food cart: a rectangular wooden cart body on two bicycle-style wheels with a front support leg, a flat steel griddle on top, a small glass display box with buns, and side panels painted in colourful Pakistani truck-art style flowers and borders with no lettering. The whole cart is fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front corner, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, no shadow on the background, sharp focus everywhere.
Avoid: people, vendor, text, letters, words, logos, watermark, cropped edges, busy background, blur, cartoon, illustration, 3D render.
```

### Prompt 15 · `plastic-chair.png`
```
Photorealistic product photograph of a single white moulded plastic monobloc chair of the kind used at Pakistani tea stalls, slightly scuffed and dusty, with a slatted back and armrests. The whole chair is fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front-left, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, a very faint contact shadow only, sharp focus everywhere.
Avoid: people, other chairs, text, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 16 · `plastic-table.png`
```
Photorealistic product photograph of a single small square green moulded plastic table of the kind used at Karachi dhabas, slightly faded and scratched. The whole table is fully visible and centered, filling about 75 percent of the frame, three-quarter view, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: people, chairs, cups, text, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 17 · `pmt-transformer.png`  (aspect ratio 2:3 portrait)
```
Photorealistic product photograph of a Karachi electric pole-mounted transformer: a grey square concrete electric pole about 9 metres tall with a weathered grey metal distribution transformer box bolted halfway up, porcelain insulators and a short crossarm at the top, a few short cut cable ends hanging down, rust stains and old posters scraped off the pole. The whole pole is fully visible and centered from base to top, three-quarter view, camera slightly below the middle height. Isolated on a plain pure white seamless background, soft even lighting, sharp focus everywhere.
Avoid: long wires leaving the frame, buildings, people, readable text, logos, watermark, cropped top or bottom, busy background, blur, cartoon, 3D render.
```

### Prompt 18 · `dish-antenna.png`
```
Photorealistic product photograph of a single white rooftop satellite dish antenna about 90 cm wide on a short galvanized metal stand with a cross base, an LNB arm in front of the dish, slightly dusty with a few rusty bolts. The whole dish and stand are fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front-left, camera about 20 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: cables leaving the frame, roof, people, text, brand logos, watermark, cropped edges, blur, cartoon, 3D render.
```

### Prompt 19 · `street-light.png`  (aspect ratio 2:3 portrait)
```
Photorealistic product photograph of a single Karachi street light: a tall tapered grey galvanized steel pole about 9 metres high on a small concrete base, with a curved double arm at the top holding two flat LED lamp heads facing opposite directions, light dust and rust near the base. The whole pole is fully visible and centered from base to top, three-quarter view. Isolated on a plain pure white seamless background, soft even lighting, sharp focus everywhere.
Avoid: wires, buildings, trees, people, text, logos, watermark, cropped top or bottom, busy background, blur, cartoon, 3D render.
```

### Prompt 20 · `tomb-panel.png`
```
Photorealistic product photograph of a single Chaukhandi-style tomb from Sindh, Pakistan: a stepped rectangular sandstone grave monument about 1.5 metres tall built from stacked yellow sandstone slabs, every slab covered in intricately carved geometric rosettes, zigzags and floral patterns, weathered edges and darker sand in the grooves. The whole tomb is fully visible and centered, filling about 75 percent of the frame, three-quarter view from one corner, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: people, religious inscriptions or readable script, other graves, ground clutter, logos, watermark, cropped edges, blur, cartoon, 3D render.
```

### Prompt 21 · `rickshaw.png`  (optional, only if you want parked rickshaws back)
```
Photorealistic product photograph of a single Pakistani three-wheel auto rickshaw parked, with a green lower body and yellow upper panels, black canvas roof, chrome trim, decorative tassels and reflective stickers with no lettering, one front wheel and two rear wheels, slightly dusty. The whole rickshaw is fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front-left, camera about 25 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: driver, passengers, people, number plate, text, letters, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

## D. Character → `assets/ref/props/`  (aspect ratio 2:3 portrait)

### Prompt 22 · `player-front.png`  (old: replaced by Prompts 56–68)
```
Photorealistic full-body studio photograph of a young Pakistani man in his mid-twenties with short black hair and a short trimmed beard, wearing a plain light-blue cotton shalwar kameez with a knee-length kameez and loose shalwar trousers, and brown leather chappal sandals. He stands straight and still, facing the camera directly, in an A-pose with both arms held about 40 degrees away from his body, palms facing inward, feet shoulder-width apart, neutral calm expression. The whole body from head to feet is visible and centered, camera at chest height, 50mm lens look, no perspective distortion. Plain pure white seamless background, soft even studio lighting from the front, sharp focus everywhere, realistic skin and fabric detail.
Avoid: other people, props in hands, bags, watches, sunglasses, crossed arms, arms touching the body, cropped head or feet, text, logos, watermark, busy background, blur, cartoon, illustration, 3D render.
```

---

# Part 2 · Videos

Settings for every video prompt: **8–10 seconds, no cuts, steady camera, 24–30 fps, highest
resolution the tool offers.** Save to the same folder as the matching image, file name ending in `.mp4`.

### Prompt 23 · `chai-stall-orbit.mp4`
```
A slow, smooth 360-degree orbit around a traditional Pakistani roadside chai dhaba stall standing alone: a waist-high worn wooden and steel counter, a large blackened aluminium kettle on a gas burner, small glass tea cups upside down on a steel tray. The camera circles the stall once at a constant distance and a constant height about 30 degrees above it, always keeping the whole stall centered and fully in frame. The stall does not move. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: people, hands, steam or smoke, text, logos, watermark, motion blur, changing lighting, cartoon, 3D render look.
```

### Prompt 24 · `charpai-orbit.mp4`
```
A slow, smooth 360-degree orbit around a traditional Pakistani charpai bed standing alone: four turned wooden legs, a wooden frame and a woven jute rope surface in a diagonal pattern. The camera circles once at a constant distance and a constant height about 30 degrees above, always keeping the whole charpai centered and fully in frame. The charpai does not move. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: people, blankets, text, logos, watermark, motion blur, changing lighting, cartoon, 3D render look.
```

### Prompt 25 · `food-cart-orbit.mp4`
```
A slow, smooth 360-degree orbit around a Karachi bun kebab street food cart standing alone: a wooden cart body on two bicycle-style wheels, a steel griddle on top, a small glass display box, and side panels painted in colourful truck-art flowers with no lettering. The camera circles once at a constant distance and a constant height about 30 degrees above, always keeping the whole cart centered and fully in frame. The cart does not move. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: people, vendor, smoke, text, letters, logos, watermark, motion blur, changing lighting, cartoon, 3D render look.
```

### Prompt 26 · `plastic-chair-orbit.mp4`
```
A slow, smooth 360-degree orbit around a single white moulded plastic monobloc chair standing alone, slightly scuffed and dusty. The camera circles once at a constant distance and a constant height about 30 degrees above, always keeping the whole chair centered and fully in frame. The chair does not move. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: people, other furniture, text, logos, watermark, motion blur, changing lighting, cartoon, 3D render look.
```

### Prompt 27 · `pmt-transformer-orbit.mp4`  (portrait 9:16)
```
A slow, smooth 360-degree orbit around a single grey square concrete electric pole about 9 metres tall with a weathered grey metal pole-mounted transformer box halfway up, porcelain insulators and a short crossarm on top, a few short cut cable ends. The camera circles once at a constant distance, slightly below the middle height of the pole, always keeping the whole pole from base to top centered and fully in frame. Nothing moves. Plain pure white seamless background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: long wires, buildings, people, readable text, logos, watermark, motion blur, cartoon, 3D render look.
```

### Prompt 28 · `dish-antenna-orbit.mp4`
```
A slow, smooth 360-degree orbit around a single white rooftop satellite dish about 90 cm wide on a short galvanized metal stand with an LNB arm. The camera circles once at a constant distance and a constant height about 20 degrees above, always keeping the whole dish and stand centered and fully in frame. Nothing moves. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: cables, roof, people, brand logos, text, watermark, motion blur, cartoon, 3D render look.
```

### Prompt 29 · `street-light-orbit.mp4`  (portrait 9:16)
```
A slow, smooth 360-degree orbit around a single Karachi street light: a tall tapered grey galvanized steel pole on a small concrete base with a curved double arm and two flat LED lamp heads. The camera circles once at a constant distance, at about one third of the pole height, always keeping the whole pole from base to top centered and fully in frame. Nothing moves. Plain pure white seamless background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: wires, buildings, trees, people, text, logos, watermark, motion blur, cartoon, 3D render look.
```

### Prompt 30 · `tomb-orbit.mp4`
```
A slow, smooth 360-degree orbit around a single Chaukhandi-style stepped sandstone tomb from Sindh, about 1.5 metres tall, every yellow sandstone slab covered in carved geometric rosettes and floral patterns. The camera circles once at a constant distance and a constant height about 30 degrees above, always keeping the whole tomb centered and fully in frame. Nothing moves. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: people, readable inscriptions, other graves, logos, watermark, motion blur, cartoon, 3D render look.
```

### Prompt 31 · `player-orbit.mp4`  (portrait 9:16)
```
A slow, smooth 360-degree orbit around a young Pakistani man standing perfectly still in an A-pose, arms held about 40 degrees away from his body, feet shoulder-width apart, wearing a plain light-blue cotton shalwar kameez and brown leather chappal sandals, short black hair and a short trimmed beard, neutral expression. The camera circles him once at a constant distance at chest height, always keeping his whole body from head to feet centered and fully in frame. He does not move, blink or breathe visibly. Plain pure white seamless studio background, soft even lighting, no camera shake, no zoom, no cuts, photorealistic, sharp focus throughout.
Avoid: other people, walking, gestures, hair or clothes blowing, props, text, logos, watermark, motion blur, cartoon, 3D render look.
```

### Prompt 32 · `saddar-street-track.mp4`  (landscape 16:9)
```
A slow, steady sideways tracking shot moving parallel to a row of old colonial yellow sandstone buildings in Saddar, Karachi, Pakistan. The camera faces the buildings exactly perpendicular, at the height of the first floor, and slides smoothly to the right at walking speed at a constant distance, showing arched windows with faded green wooden shutters, small iron balconies, stone cornices and closed metal shop shutters with blank coloured signboards on the ground floor. Soft flat overcast daylight, early morning with empty streets, photorealistic, sharp, no camera shake, no cuts.
Avoid: people, cars, motorbikes, readable text, logos, watermark, camera rotation, zoom, tilted perspective, motion blur, cartoon, 3D render look.
```

### Prompt 33 · `apartment-street-track.mp4`  (landscape 16:9)
```
A slow, steady sideways tracking shot moving parallel to a row of 1980s concrete apartment blocks in Karachi, Pakistan. The camera faces the buildings exactly perpendicular, at the height of the second floor, and slides smoothly to the right at walking speed at a constant distance, showing faded beige plaster walls with water stains, windows with black steel grilles and concrete sunshades, split AC units, narrow balconies with iron railings and laundry. Soft flat overcast daylight, quiet early morning, photorealistic, sharp, no camera shake, no cuts.
Avoid: people, cars, readable text, logos, watermark, camera rotation, zoom, tilted perspective, motion blur, cartoon, 3D render look.
```

### Prompt 34 · `dha-street-track.mp4`  (landscape 16:9)
```
A slow, steady sideways tracking shot moving parallel to a quiet residential street of modern two-storey houses in DHA, Karachi, Pakistan. The camera faces the houses exactly perpendicular at head height and slides smoothly to the right at walking speed at a constant distance, showing white and cream plaster houses, high boundary walls with black steel gates, bougainvillea over the walls, neem and palm trees. Soft late-afternoon golden light, empty street, photorealistic, sharp, no camera shake, no cuts.
Avoid: people, cars, guards, readable text, house numbers, logos, watermark, camera rotation, zoom, tilted perspective, motion blur, cartoon, 3D render look.
```

### Prompt 35 · `karachi-rooftops-flyover.mp4`  (landscape 16:9)
```
A slow, smooth drone flyover looking straight down at dense flat concrete rooftops in an old Karachi neighbourhood, moving forward at a constant low speed and constant height. The rooftops show black ribbed plastic water tanks, small stair rooms, satellite dishes, low parapet walls, laundry lines and dusty concrete, with narrow streets between the buildings. Warm late-afternoon sunlight with soft long shadows, photorealistic, sharp, no camera shake, no cuts.
Avoid: people, cars, readable text, logos, watermark, camera rotation, tilting, zoom, motion blur, cartoon, 3D render look.
```

### Prompt 36 · `sea-view-beach.mp4`  (landscape 16:9)
```
A slow, steady sideways tracking shot along Sea View beach in Karachi, Pakistan, looking out to sea from the dry sand at head height. Gentle Arabian Sea waves roll in and break into white foam on wet light-brown sand, turquoise shallow water turning deep blue further out, a hazy horizon. The camera slides smoothly to the right at walking speed at a constant distance from the water line. Warm late-afternoon golden light, photorealistic, sharp, no camera shake, no cuts.
Avoid: people, camels, horses, boats, buildings, litter, text, logos, watermark, camera rotation, zoom, motion blur, cartoon, 3D render look.
```

---

## Landmarks

For Mazar-e-Quaid, Frere Hall, Empress Market, Mohatta Palace, Abdullah Shah Ghazi and Teen Talwar,
please use **your own photos** (front, side, corner and any aerial view) rather than AI images: generators
change the proportions of real buildings, and these get modelled to match the real thing.

---

# Part 3 · Building details for TRELLIS → `assets/ref/props/`  (aspect ratio 1:1)

These replace the simple box versions the game draws on every building today. Same rules as Prompts
12–21: one object, whole thing in frame, three-quarter view from slightly above, plain background.

### Prompt 37 · `ac-unit.png`
```
Photorealistic product photograph of a single outdoor unit of a split air conditioner as seen on Karachi apartment walls: an off-white sheet-metal box about 85 cm wide and 55 cm tall, a large round fan grille on the front, louvred side panel, two copper pipes with grey insulation coming out of one side, slightly yellowed and dusty with faint rust streaks, mounted on a small black steel wall bracket. The whole unit is fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front-left, camera about 20 degrees above. Isolated on a plain medium grey seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: wall, building, people, text, brand names, logos, stickers, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 38 · `balcony.png`
```
Photorealistic product photograph of a single small concrete balcony module taken from a Karachi apartment building, shown on its own as an object: a thin cantilevered concrete slab about 2.6 m wide and 1.1 m deep with weathered beige plaster edges, and a waist-high painted steel railing along the front and both sides made of simple vertical bars with a flat top rail, paint slightly chipped, a little dust and rain staining. No wall behind it. The whole balcony is fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front-left, camera about 30 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: building wall, windows, doors, plants, laundry, people, text, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 39 · `door.png`
```
Photorealistic product photograph of a single painted steel street door of the kind used on Karachi houses and apartment stairwells, shown on its own with its steel frame: a door about 1.2 m wide and 2.3 m tall, sheet steel lower half, decorative welded geometric grille in the upper half, painted dark green with chipped paint and dust, a simple latch and handle. Standing upright, no wall around it. The whole door and frame are fully visible and centered, filling about 75 percent of the frame, slight three-quarter view from the front-left, camera at chest height. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: wall, building, people, text, numbers, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 40 · `gate.png`
```
Photorealistic product photograph of a Karachi DHA bungalow driveway gate shown on its own as an object: two square plastered concrete gate pillars about 2.6 m tall with small cap tops, and between them a double-leaf black painted steel gate about 3.5 m wide and 2 m tall made of vertical bars with a decorative top band and solid lower sheet panels, slightly dusty. No boundary wall beyond the pillars, no house behind. The whole gate and both pillars are fully visible and centered, filling about 75 percent of the frame, three-quarter view from the front-left, camera about 20 degrees above. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: house, wall, plants, cars, people, guard, text, house numbers, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 41 · `door-wood.png`  (the everyday door: most apartments and offices)
```
Photorealistic product photograph of a single plain wooden front door of the kind used on Karachi apartment buildings and houses, shown on its own with its wooden frame: a solid door about 1.2 m wide and 2.3 m tall made of medium-brown varnished sheesham wood with four simple raised rectangular panels, the varnish slightly faded and worn near the handle and the bottom, a plain brass handle and a small brass latch. Standing upright, no wall around it. The whole door and frame are fully visible and centered, filling about 75 percent of the frame, slight three-quarter view from the front-left, camera at chest height. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: wall, building, glass, people, text, numbers, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 42 · `door-carved.png`  (old Saddar / Burns Road stone buildings)
```
Photorealistic product photograph of a single old carved wooden double door from a colonial-era stone building in Saddar, Karachi, shown on its own with its heavy wooden frame: about 1.5 m wide and 2.6 m tall, dark weathered teak with carved geometric and floral panels, rows of round iron studs, a semicircular wooden fanlight with radiating bars above the doors, a heavy iron ring knocker and chain latch, dusty and sun-faded. Standing upright, no wall around it. The whole door, fanlight and frame are fully visible and centered, filling about 75 percent of the frame, slight three-quarter view from the front-left, camera at chest height. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: wall, stone, building, people, text, numbers, religious symbols, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

### Prompt 43 · `door-steel.png`  (shops' side doors, stairwells, back entrances)
```
Photorealistic product photograph of a single plain sheet-steel door of the kind used on Karachi stairwells and back entrances, shown on its own with its steel frame: about 1.1 m wide and 2.2 m tall, flat steel sheet with a few horizontal pressed ribs, painted maroon-brown with chipped and faded paint, rust at the bottom edge, a simple steel handle and a padlock hasp. Standing upright, no wall around it. The whole door and frame are fully visible and centered, filling about 75 percent of the frame, slight three-quarter view from the front-left, camera at chest height. Isolated on a plain pure white seamless background, soft even studio lighting, sharp focus everywhere.
Avoid: wall, building, glass, grille, people, text, numbers, logos, watermark, cropped edges, busy background, blur, cartoon, 3D render.
```

---

# Part 4 · Saddar hero dioramas (image → 3D set pieces)

Whole blocks or lanes turned into one 3D model each (TRELLIS here, or Hunyuan3D / TRELLIS on Hugging
Face), placed by hand on the real street like GTA's hero locations. Rules that make image-to-3D work:
one block only, the whole thing in frame on a flat base, 3/4 aerial view, plain background, soft light
(no hard shadows: they get baked into the texture), no people or vehicles, no readable text or brands.
Square 1:1, highest resolution. Save as `assets/ref/setpieces/<name>.png`.

### Prompt 44 · `saddar-corner-block.png`
```
Photorealistic isometric three-quarter aerial view of a single old corner building block in Saddar, Karachi, Pakistan, shown as a detailed diorama on a flat square base of cracked pavement: a four-storey colonial-era building of weathered yellow Gizri stone with a chamfered corner, rows of tall arched windows with green wooden shutters, carved cornices and a balustrade parapet, small wrought-iron balconies, black plastic water tanks and a stair room on the flat roof, split AC units and tangled electric wires on the walls, and a ground floor of narrow shops with half-open rolling steel shutters, faded blank signboards and sagging cloth awnings. The whole block and its base fully visible and centered, camera about 35 degrees above, from the corner. Isolated on a plain white background, soft even overcast lighting, no hard shadows, sharp focus everywhere, realistic weathering, dust and stains.
Avoid: people, cars, motorbikes, readable text, letters, brand names, logos, watermark, cropped edges, other buildings, busy background, cartoon, low-poly look.
```

### Prompt 45 · `burns-road-food-street.png`
```
Photorealistic isometric three-quarter aerial view of a short stretch of Burns Road food street in Karachi, Pakistan, shown as a detailed diorama on a flat rectangular base: a row of four attached old buildings, three to four storeys, weathered yellow stone and faded plaster with arched and rectangular windows, iron balconies and hanging wires, and at street level open food shops with steel counters, big cooking pots and tawas, glass display cases, plastic chairs and small tables on the pavement, colourful blank signboards and striped awnings. The whole row and its base fully visible and centered, camera about 35 degrees above, from the front-left. Isolated on a plain white background, soft even evening light without hard shadows, sharp focus everywhere, realistic dust and wear.
Avoid: people, cars, rickshaws, readable text, letters, brand names, logos, food packaging text, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 46 · `empress-market-back-lane.png`
```
Photorealistic isometric three-quarter aerial view of a narrow back lane beside Empress Market in Saddar, Karachi, shown as a detailed diorama on a flat rectangular base: a cracked concrete lane about six metres wide between two rows of old two- and three-storey buildings with stone and plaster walls, rolling shutters, wooden handcarts, stacked crates of fruit and vegetables, sacks, plastic tubs, tarpaulin sheets strung overhead, tangled electric wires, a pole-mounted transformer and a few drains. The whole lane and both building rows fully visible and centered, camera about 40 degrees above, looking along the lane. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere, realistic grime.
Avoid: people, animals, vehicles, readable text, brand names, logos, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 47 · `bohri-bazaar-lane.png`
```
Photorealistic isometric three-quarter aerial view of a narrow covered bazaar lane in Bohri Bazaar, Saddar, Karachi, shown as a detailed diorama on a flat rectangular base: a lane about four metres wide lined on both sides with tiny cloth and bangle shops, rolls of colourful fabric, hanging garments and dupattas, glass display counters, old three-storey buildings above with small balconies and wooden windows, plastic sheets and tin awnings partly covering the lane, wires crossing overhead. The whole lane fully visible and centered, camera about 40 degrees above, looking along the lane. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere.
Avoid: people, mannequins with faces, vehicles, readable text, brand names, logos, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 48 · `aram-bagh-residential-lane.png`
```
Photorealistic isometric three-quarter aerial view of a quiet residential lane near Aram Bagh, old Karachi, shown as a detailed diorama on a flat rectangular base: a narrow concrete lane between two rows of three-storey houses with faded pastel plaster (cream, pale green, light blue), small cantilevered balconies with steel railings, laundry drying, potted plants, window grilles, split AC units, black water tanks on the roofs, painted steel and carved wooden front doors with a step, a charpai beside one door and a small neem tree. The whole lane fully visible and centered, camera about 40 degrees above. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere.
Avoid: people, vehicles, readable text, logos, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 49 · `jinnah-road-colonial-block.png`
```
Photorealistic isometric three-quarter aerial view of a grand old colonial commercial building on M.A. Jinnah Road, Karachi, shown as a detailed diorama on a flat rectangular base of pavement: a three-storey façade of yellow Jodhpur stone, a ground-floor arcade of round arches over a covered walkway with shops behind, upper floors with tall arched windows, carved pilasters, a projecting balcony with stone balusters, a decorative parapet with small domed corner turrets, weathered and dusty with patched plaster, wires and a few AC units added later. The whole building and its base fully visible and centered, camera about 30 degrees above, from the front-left. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere.
Avoid: people, vehicles, readable text, brand names, logos, religious symbols, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 50 · `saddar-apartment-block.png`
```
Photorealistic isometric three-quarter aerial view of a 1970s six-storey apartment building in Saddar, Karachi, shown as a detailed diorama on a flat square base: grey-beige concrete and plaster walls streaked by rain, rows of small balconies with steel grilles, laundry and plants, many split AC units, window sunshades, a ground floor of shops with rolling shutters and blank signboards, black water tanks and a stair room on the roof, a tangle of cables down the façade. The whole building and its base fully visible and centered, camera about 35 degrees above, from the corner. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere.
Avoid: people, vehicles, readable text, brand names, logos, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 51 · `saddar-shop-row.png`
```
Photorealistic isometric three-quarter aerial view of a row of five narrow ground-floor shops on a Saddar street in Karachi, shown as a detailed diorama on a flat rectangular base of pavement with a painted black-and-yellow kerb: an electronics repair shop, a tea dhaba with a kettle and plastic chairs, a tyre shop with stacked tyres, a closed shop with a rusty shutter and a small general store, each with its own blank signboard and awning, under two upper floors of old plastered apartments with balconies and wires. The whole row and its base fully visible and centered, camera about 30 degrees above, from the front-left. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere.
Avoid: people, vehicles, readable text, letters, brand names, logos, watermark, cropped edges, busy background, cartoon, low-poly look.
```

## Landmark: Empress Market (Saddar)

Real footprint from OpenStreetMap: about 70 × 73 m, centre 24.8625 N, 67.0295 E, turned ~28°. The map has
no building there yet, so the landmark fills it. Photos are reference only (they belong to their
photographers): the game's model and textures must come from generated images or our own photos.

### Prompt 52 · `empress-market.png`  (whole building as one diorama)
```
Photorealistic isometric three-quarter aerial view of Empress Market in Saddar, Karachi, Pakistan, shown as a detailed diorama on a flat square base of dusty pavement: a Victorian Gothic market building of honey-yellow Jodhpur sandstone arranged as four long single-storey halls around an open square courtyard, each hall with rows of tall pointed-arch windows with iron grilles and green doors, decorative corbel bands and crenellated cornices, low pitched roofs of faded salmon-pink corrugated sheets; square corner pavilions with steep pyramid roofs and small dormer gables; and on the main front a tall square clock tower about 40 metres high with a round white clock face on each side, pairs of pointed-arch windows with small iron balconies, rows of corbels, and a steep four-sided spire roof with dormer vents and an iron finial. The whole building and its base fully visible and centered, camera about 35 degrees above, from the front-left corner. Isolated on a plain white background, soft even daylight without hard shadows, sharp focus everywhere, realistic weathering and dust.
Avoid: people, cars, motorbikes, stalls, banners, readable text, letters, logos, flags, birds, other buildings, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 53 · `empress-market-clock-tower.png`  (the tower alone, sharper)  (aspect ratio 2:3 portrait)
```
Photorealistic product-style photograph of the clock tower of Empress Market, Karachi, as a single isolated object: a tall square Victorian Gothic tower of honey-yellow Jodhpur sandstone, a plain lower shaft with a pointed-arch entrance, a middle stage with pairs of tall pointed-arch windows and small iron balconies on corbels, a clock stage with a round white clock face with black Roman numerals on each side framed by stepped stone gables, bands of corbels and crenellations, and a steep four-sided spire roof of weathered copper-brown sheets with small dormer vents and an iron weather-vane finial. The whole tower fully visible and centered from base to finial, filling about 85 percent of the frame height, three-quarter view from the front-left corner, camera slightly above the base looking straight, no lens distortion. Isolated on a plain pure white background, soft even daylight without hard shadows, sharp focus everywhere.
Avoid: the market halls, people, vehicles, readable text, logos, flags, birds, other buildings, watermark, cropped edges, busy background, cartoon, low-poly look.
```

## Landmark: Mazar-e-Quaid (Jinnah Mausoleum)

National monument: a safe, respected place in the game (never damaged, never haunted, no combat). Real
size for scaling: the mausoleum is about 54 m square and about 43 m high, on a raised platform about 4 m
high, in a large park. It lies at about 24.8753 N, 67.0409 E, just north of the current Saddar map area, so
the map needs that area added (one line in world/regions.json) before it can be placed.

### Prompt 54 · `mazar-e-quaid.png`  (mausoleum on its platform, as one diorama)
```
Photorealistic isometric three-quarter aerial view of Mazar-e-Quaid, the Jinnah Mausoleum in Karachi, Pakistan, shown as a respectful detailed diorama on a flat square base: a monumental square mausoleum of smooth white marble with gently sloping walls, on each of its four sides one tall recessed Moorish pointed arch with a fine copper-green geometric grille, a crisp white cornice, and a single large smooth white dome on a low drum rising from the centre of the flat roof; the building stands on a wide raised square platform of white and light grey stone with broad steps leading up on each side, and a narrow band of manicured green lawn and low terraced walls around the base of the platform. The whole monument, platform and base fully visible and centered, camera about 30 degrees above, from one corner, symmetrical. Isolated on a plain light grey background, soft even daylight without hard shadows, sharp focus everywhere, clean and well kept.
Avoid: people, guards, vehicles, flags, readable text, inscriptions, logos, birds, trees in front, other buildings, watermark, cropped edges, busy background, cartoon, low-poly look.
```

### Prompt 55 · `mazar-e-quaid-close.png`  (the mausoleum alone, sharper)
```
Photorealistic architectural photograph of the Jinnah Mausoleum (Mazar-e-Quaid) in Karachi as a single isolated object without its platform: a square monument of smooth white marble with gently sloping walls, on each side one tall recessed Moorish pointed arch filled with a fine copper-green geometric grille, a crisp cornice, and one large smooth white dome on a low drum at the centre of the roof. The whole building fully visible and centered, filling about 80 percent of the frame, three-quarter view from one corner, camera slightly above the base, no lens distortion, symmetrical. Isolated on a plain light grey background (not white, so the marble edges stay visible), soft even daylight without hard shadows, sharp focus everywhere.
Avoid: platform, steps, people, flags, readable text, inscriptions, logos, birds, trees, other buildings, watermark, cropped edges, busy background, cartoon, low-poly look.
```

---

# Hero character (Prompts 56–68) → `assets/ref/hero_character/`

These replace Prompt 22. I sculpt the hero in **MetaHuman Creator** by eye from these sheets, and model his
clothes in Blender from the turnarounds. That only works if **the same face and body appear in every
view**, so work in this order:

1. **Prompts 56–58:** three face options. Make 2–3 of each and pick **one** face (or tell me what to mix).
2. **Prompts 59–66:** start each one in a chat where you **attach the chosen face image** first. The
   prompts say "the man in the attached photo" so ChatGPT keeps him the same.
3. Save with the file names shown. Keep every version; I pick the cleanest.

Checklist for each sheet:
- the face matches across views;
- the arms are clear of the body (A-pose);
- the head and feet are not cropped;
- the views line up at the same height and scale;
- the background is plain grey.

## Face options  (aspect ratio 3:2 landscape)

### Prompt 56 · `hero-face-A.png`  (lean, stubble)
```
Photorealistic casting reference photo sheet of one young Pakistani man from Karachi, about 25 years old, shown twice side by side at the same size: on the left a straight-on front head-and-shoulders portrait, on the right an exact left side profile of the same man. Lean face with defined cheekbones, warm brown sun-tanned skin with natural texture and slight unevenness, short black hair neatly cut and slightly messy on top, dark brown tired but sharp eyes, thick natural eyebrows, a few days of black stubble on the jaw and upper lip, a small old scar through the left eyebrow. He wears a plain off-white cotton kameez collar visible at the bottom. Neutral calm expression, mouth closed, looking straight ahead in both views. Both heads at exactly the same height and scale. Plain light grey (#d9d9d9) seamless background, soft even studio light from the front, no hard shadows, sharp focus, realistic skin pores, natural colours.
Avoid: smiling, head tilt, jewellery, glasses, caps, other people, text, labels, logos, watermark, beauty filter, airbrushed skin, model-like glamour, cartoon, illustration, 3D render, different faces in the two views.
```

### Prompt 57 · `hero-face-B.png`  (trimmed full beard)
```
Photorealistic casting reference photo sheet of one young Pakistani man from Karachi, about 27 years old, shown twice side by side at the same size: on the left a straight-on front head-and-shoulders portrait, on the right an exact left side profile of the same man. Medium-lean face, warm brown skin with natural texture, short black hair with a low fade at the sides, dark brown steady eyes, thick eyebrows, a neatly trimmed short full black beard with a clean cheek line and a lightly trimmed moustache. He wears a plain off-white cotton kameez collar visible at the bottom. Neutral calm expression, mouth closed, looking straight ahead in both views. Both heads at exactly the same height and scale. Plain light grey (#d9d9d9) seamless background, soft even studio light from the front, no hard shadows, sharp focus, realistic skin pores, natural colours.
Avoid: smiling, head tilt, jewellery, glasses, caps, other people, text, labels, logos, watermark, beauty filter, airbrushed skin, model-like glamour, cartoon, illustration, 3D render, different faces in the two views.
```

### Prompt 58 · `hero-face-C.png`  (clean-shaven, moustache)
```
Photorealistic casting reference photo sheet of one young Pakistani man from Karachi, about 26 years old, shown twice side by side at the same size: on the left a straight-on front head-and-shoulders portrait, on the right an exact left side profile of the same man. Slim face with a strong nose and jaw, warm medium-brown sun-tanned skin with natural texture, wavy black hair combed back and a little long at the neck, dark brown alert eyes, clean-shaven cheeks and chin with a thick black moustache. He wears a plain off-white cotton kameez collar visible at the bottom. Neutral calm expression, mouth closed, looking straight ahead in both views. Both heads at exactly the same height and scale. Plain light grey (#d9d9d9) seamless background, soft even studio light from the front, no hard shadows, sharp focus, realistic skin pores, natural colours.
Avoid: smiling, head tilt, jewellery, glasses, caps, other people, text, labels, logos, watermark, beauty filter, airbrushed skin, model-like glamour, cartoon, illustration, 3D render, different faces in the two views.
```

## Outfit turnarounds  (aspect ratio 16:9 landscape; attach the chosen face first)

### Prompt 59 · `hero-turnaround-kameez.png`  (default outfit)
```
Photorealistic character turnaround reference sheet of the man in the attached photo, same face and hair, full body, shown four times side by side at exactly the same scale and height: front view, left side view, back view, and three-quarter front view. He is lean and of average height (about 175 cm), not muscular. He wears an off-white plain cotton shalwar kameez: a loose knee-length kameez with a short band collar, a three-button placket, side slits from the hip down, sleeves rolled to mid-forearm, a little creased from wear; loose shalwar trousers gathered at the ankle; brown leather Peshawari chappal sandals. A cheap steel wristwatch on the left wrist. He stands in a relaxed A-pose with both arms held about 40 degrees away from his body, palms facing inward, feet shoulder-width apart, neutral expression. Head to feet fully visible in every view. Plain light grey (#d9d9d9) seamless background, soft even studio light, no hard shadows, sharp focus everywhere, realistic fabric folds and skin.
Avoid: different faces between views, props in hands, bags, other people, cropped head or feet, arms touching the body, dramatic poses, text, labels, logos, watermark, busy background, cartoon, illustration, 3D render, muscular superhero body.
```

### Prompt 60 · `hero-turnaround-street.png`
```
Photorealistic character turnaround reference sheet of the man in the attached photo, same face, hair and lean body, full body, shown four times side by side at exactly the same scale and height: front view, left side view, back view, and three-quarter front view. He wears a plain faded charcoal-grey crew-neck cotton T-shirt, slim faded blue jeans slightly worn at the knees, and dusty white canvas sneakers, with a cheap steel wristwatch on the left wrist. Relaxed A-pose with both arms held about 40 degrees away from his body, palms facing inward, feet shoulder-width apart, neutral expression. Head to feet fully visible in every view. Plain light grey (#d9d9d9) seamless background, soft even studio light, no hard shadows, sharp focus everywhere, realistic fabric folds.
Avoid: brand logos, prints or text on the clothes, different faces between views, props in hands, other people, cropped head or feet, arms touching the body, watermark, busy background, cartoon, illustration, 3D render.
```

### Prompt 61 · `hero-turnaround-waistcoat.png`
```
Photorealistic character turnaround reference sheet of the man in the attached photo, same face, hair and lean body, full body, shown four times side by side at exactly the same scale and height: front view, left side view, back view, and three-quarter front view. He wears a crisp cream cotton shalwar kameez with full-length sleeves and a band collar, and over it a fitted sleeveless dark charcoal wool waistcoat (sadri) with a short mandarin collar and five small dark buttons, plus polished black leather Peshawari chappal. Relaxed A-pose with both arms held about 40 degrees away from his body, palms facing inward, feet shoulder-width apart, neutral confident expression. Head to feet fully visible in every view. Plain light grey (#d9d9d9) seamless background, soft even studio light, no hard shadows, sharp focus everywhere, realistic fabric folds.
Avoid: different faces between views, props in hands, other people, cropped head or feet, arms touching the body, text, logos, watermark, busy background, cartoon, illustration, 3D render.
```

### Prompt 62 · `hero-turnaround-winter.png`
```
Photorealistic character turnaround reference sheet of the man in the attached photo, same face, hair and lean body, full body, shown four times side by side at exactly the same scale and height: front view, left side view, back view, and three-quarter front view. He wears a dark olive-brown shalwar kameez and over it a plain beige-brown woollen shawl (chadar) wrapped around his shoulders, one end thrown over the left shoulder, plus brown Peshawari chappal. Relaxed A-pose with both arms held about 40 degrees away from his body under the shawl edges, feet shoulder-width apart, neutral expression. Head to feet fully visible in every view. Plain light grey (#d9d9d9) seamless background, soft even studio light, no hard shadows, sharp focus everywhere, realistic wool texture and folds.
Avoid: different faces between views, props in hands, other people, cropped head or feet, text, logos, watermark, busy background, cartoon, illustration, 3D render.
```

## Details and textures

### Prompt 63 · `hero-details.png`  (aspect ratio 16:9; attach the default turnaround)
```
Photorealistic close-up detail reference sheet for the off-white cotton shalwar kameez outfit in the attached image, arranged as a neat grid of six separate close-up photos on a plain light grey (#d9d9d9) background: 1) the band collar and three-button placket from the front, 2) a rolled sleeve at mid-forearm, 3) the side slit of the kameez at the hip, 4) the shalwar trouser cuff gathered at the ankle, 5) a brown leather Peshawari chappal sandal from above, 6) the same chappal from the side. Soft even studio light, sharp focus, realistic cotton weave, stitching and leather texture, natural colours.
Avoid: people's faces, text, labels, numbers, logos, watermark, busy background, cartoon, illustration, 3D render.
```

### Prompt 64 · `hero-kameez-fabric.png`  (aspect ratio 1:1)
```
Seamless tileable flat texture photograph of plain off-white handloom cotton lawn fabric used for a shalwar kameez, shot exactly top-down with the fabric laid perfectly flat, fine visible weave, very slight natural colour variation, no folds or wrinkles. Even soft flat lighting with no shadows or highlights, sharp focus edge to edge, 2048 by 2048, natural colour.
Avoid: folds, wrinkles, seams, buttons, prints, embroidery, shadows, vignette, perspective, text, logos, watermark.
```

### Prompt 65 · `hero-rotation.gif`  (attach the default turnaround)
```
A smooth looping 360-degree turntable rotation GIF of the man in the attached image, in the same off-white shalwar kameez and Peshawari chappal, standing still in the same relaxed A-pose on a plain light grey (#d9d9d9) background, rotating slowly and evenly one full turn, full body always visible, camera fixed at chest height, soft even studio light, photorealistic, same face throughout.
Avoid: walking, arm movement, camera movement, other people, cropped head or feet, text, logos, watermark, cartoon, 3D render.
```

### Prompt 66 · `hero-mood-burns-road.png`  (aspect ratio 16:9; attach the chosen face)
```
Cinematic photorealistic street photograph of the man in the attached photo, in an off-white shalwar kameez with rolled sleeves and Peshawari chappal, walking along Burns Road in old Karachi at golden-hour evening, looking slightly off camera. Behind him: weathered colonial stone shop-houses with balconies, bright food stall lights, tangled overhead wires, parked motorbikes, warm dusty haze. Shot at eye level with a 35mm lens, shallow depth of field, natural colours, realistic and grounded, like a modern open-world game key art but photographic.
Avoid: readable signs, brand logos, guns, cartoon, illustration, 3D render, glamour, watermark.
```

## Sindhi outfit extras

### Prompt 67 · `hero-ajrak-texture.png`  (aspect ratio 1:1)
```
Seamless tileable flat texture photograph of a traditional Sindhi ajrak block-printed cotton cloth, shot exactly top-down with the cloth laid perfectly flat: deep madder red and indigo blue ground with fine white and black geometric star, circle and trefoil motifs in a repeating grid, the slight irregularity of hand block printing and natural indigo dye, fine cotton weave visible. Even soft flat lighting, no shadows or highlights, sharp focus edge to edge, 2048 by 2048, rich natural colours.
Avoid: folds, wrinkles, borders, fringes, perspective, shadows, vignette, text, logos, watermark, digital-print look.
```

### Prompt 68 · `hero-sindhi-topi.png`  (aspect ratio 3:2)
```
Photorealistic product reference sheet of a traditional Sindhi topi cap, shown three times side by side at the same scale: front view, side view and top view. A stiff round cylindrical cap with a distinctive arch-shaped cut-out at the front where it sits over the forehead, covered in dense colourful embroidery in red, orange, yellow, green and white with many small round mirror pieces (shisha work) set into geometric patterns, a dark red base fabric. Plain light grey (#d9d9d9) background, soft even studio light, sharp focus, realistic thread and mirror reflections.
Avoid: a person wearing it, plain cap without the front cut-out, text, logos, watermark, busy background, cartoon, 3D render.
```
