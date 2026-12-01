# Texture prompts for Burns Road (ChatGPT)

Save every image as PNG with the file name shown, in `assets/staging/hero/user/`.
I crop, colour-match, remove the seams and make the depth (normal) maps, so small mistakes are fine.

Two rules for every image: **straight-on, no perspective** and **no real brands, no people**.

---

## A. Shop interiors (your image)

Best result: **8 separate square images**, one per shop. Attach the sheet image and paste one prompt at a time.
(One big sheet also works, see A9, but each shop then gets only an eighth of the detail.)

**Paste this first, once, in the same chat:**

> I am making game textures. I will attach a rough sheet of 8 shop back walls in a 4 x 2 grid. For each message, make ONE photorealistic square image (1:1, highest resolution) of the shop I name, keeping the same shelf layout as that cell of the sheet. It is the back wall of a small old shop in Saddar, Karachi, photographed perfectly straight-on: flat orthographic view, no perspective, no vanishing point, no floor, no ceiling, no side walls. The shelves fill the whole frame edge to edge. Soft even indoor tube-light, no strong shadows, no bright spots, no vignette. Slightly dusty and used, real materials, natural muted colours. No people, no real brands or logos, no readable text, no watermark.

| File | Prompt |
|---|---|
| `shop_0_grocery.png` | Top row, cell 1: GROCERY / general store. Seven worn wooden shelves packed with generic unlabelled food packets, spice boxes, biscuit packets, tins, tea packs, soap, small oil bottles and glass jars of lentils and sweets, some stacks untidy, strips of small sachets hanging from the top shelf. |
| `shop_1_cloth.png` | Top row, cell 2: CLOTH shop. Six wooden shelves stacked tightly with folded bolts and rolls of lawn, cotton and silk fabric in many colours, plain and small floral prints, folds and edges visible, a few pieces hanging over the shelf edge. |
| `shop_2_pharmacy.png` | Top row, cell 3: PHARMACY. Nine narrow white metal and glass shelves full of small generic white and pastel medicine boxes, syrup bottles and blister packs in neat crowded rows, one shelf slightly messy. |
| `shop_3_books.png` | Top row, cell 4: OLD BOOK shop. Seven dark wooden shelves overloaded with worn old books, cracked spines, faded cloth and paper covers, some lying flat on top of others, a few bundles tied with string. |
| `shop_4_electronics.png` | Bottom row, cell 1: ELECTRONICS and mobile shop. Five grey shelves with generic old televisions, table fans, radios, irons, speakers, boxed phones and chargers in plastic packs hanging on hooks, loose cables. |
| `shop_5_hardware.png` | Bottom row, cell 2: HARDWARE and auto parts. Eight steel racks with paint tins, coils of wire and rope, pipes and taps, cans of oil, boxes of bolts, tools hanging on nails, greasy and dusty. |
| `shop_6_food.png` | Bottom row, cell 3: small EATING PLACE / chai hotel kitchen wall. Lower half green and white ceramic tiles, stained by smoke and oil, upper half cream painted wall with two hand-painted menu boards with unreadable scribbled lines, a shelf across the middle with six big aluminium cooking pots, ladles hanging on hooks, steel glasses. |
| `shop_7_shoes.png` | Bottom row, cell 4: SHOES and WATCH shop. Eight cream shelves with neat rows of leather chappals, sandals and closed shoes, two shelves with watches on small stands and sunglasses. |

**A9. All in one sheet (backup):**

> Turn this rough sheet into a photorealistic texture sheet. Keep EXACTLY the same 4 x 2 grid with the same 8 equal square cells and no gaps, borders or labels. Each cell is a flat straight-on photo of a shop back wall in old Saddar, Karachi. Top row left to right: grocery packets and tins, folded cloth bolts, pharmacy boxes, old books. Bottom row: televisions and electronics, hardware and paint tins, green and white tiled chai kitchen with aluminium pots and menu boards, shoes and watches. Orthographic, no perspective, soft even light, dusty, muted natural colours. No people, no brands, no readable text. Wide 2:1 image, highest resolution.

---

## B. Wall textures (most important for realism)

**Paste this first, once:**

> Make photorealistic seamless tileable PBR wall textures for a game, 1:1, highest resolution. Each shows about 4 x 4 metres of flat outdoor wall in old Saddar, Karachi. Perfectly straight-on, flat overcast light with no shadows and no bright side, even brightness across the whole image, sharp fine detail, pattern continues across all four edges. Only the wall surface: no windows, doors, pipes, wires, text, posters or people.

| File | Prompt |
|---|---|
| `wall_pink.png` | Faded dusty rose-pink painted cement plaster, 40 years old, sun-bleached, thin paint peeling in small irregular flakes that show grey cement, hairline cracks, faint vertical rain streaks. About 10 percent peeled. |
| `wall_teal.png` | Faded teal green-blue painted plaster, chalky, patchy repainting in slightly different teal, small flakes missing, fine cracks, dark soot streaks running down. About 10 percent peeled. |
| `wall_ochre.png` | Warm ochre yellow painted plaster, dusty, uneven roller marks, old patches, peeling spots showing cream older paint underneath, brown rain stains. |
| `wall_cream.png` | Off-white cream lime-washed plaster, yellowed, damp tide marks, blistered areas, small holes, greyish dirt. |
| `wall_concrete.png` | Raw grey 1960s cement render, never painted, trowel marks, water stains, black mould streaks, patched repairs in lighter cement. |
| `wall_gizri.png` | Yellow-brown Gizri sandstone blocks (old Karachi colonial building), coursed ashlar blocks about 60 x 30 cm, thin eroded mortar joints, pitted weathered stone, soot darkening, each block a slightly different tone. |
| `wall_base.png` | Dirty lower part of a shop wall: cement plaster with mud splash, paan-red stains near the bottom, scuffs, black grime, scraped layers of old paint. |

---

## C. Shutters, doors, wood, cloth

Same opening sentence as B, but replace "flat outdoor wall" with the object named.

| File | Prompt |
|---|---|
| `shutter_grey.png` | Closed corrugated steel rolling shop shutter filling the whole frame, horizontal slats about 8 cm, faded grey paint, rust on slat edges, dents, scratches, dust. |
| `shutter_blue.png` | Same shutter in faded blue paint with scraped patches of older green paint and light rust. |
| `shutter_painted.png` | Same shutter in dirty cream with faded hand-painted abstract colour bands and ghost traces of lettering, unreadable. |
| `wood_shutter.png` | Old wooden louvred window shutter leaf, horizontal slats, flaking green-grey paint, dry cracked teak underneath. |
| `bamboo.png` | Woven bamboo chick blind, thin vertical split bamboo strips, dusty golden brown, dark string lines, a few broken strips. |
| `awning.png` | Dirty striped cotton shop awning cloth, faded maroon and cream stripes, dust, stains, stitched patches, slight sag folds. |

---

## D. Ground

> Make photorealistic seamless tileable PBR ground textures, 1:1, highest resolution, seen from directly above, flat overcast light, no shadows, even brightness, pattern continues across all four edges. No people, vehicles, text.

| File | Prompt |
|---|---|
| `ground_slabs.png` | Karachi footpath, 3 x 3 metres: old square grey cement slabs about 60 cm, some cracked or missing with packed dirt showing, uneven joints filled with dust, paan stains, cigarette ends, bits of paper. |
| `ground_road.png` | Old Karachi city road, 8 x 8 metres: worn grey asphalt, fine cracks, darker rectangular patch repairs, oil drips, sandy dust near one side, small potholes filled with gravel. |
| `ground_dust.png` | Sandy grey-brown street dust and gravel with small litter and dry leaves, 3 x 3 metres. |
| `ground_roof.png` | Flat concrete rooftop, 5 x 5 metres: light grey cement screed, water stains, tar-patched cracks, dust. |

---

## E. Cut-outs (transparent background PNG)

| File | Prompt |
|---|---|
| `leaves_neem.png` | A dense flat spray of neem tree leaves and thin twigs, photographed straight-on, dusty dark green, natural gaps between leaves, evenly lit, no shadow, transparent background, 1:1, highest resolution. |
| `decals_grime.png` | Sheet of 12 separate wall dirt decals on transparent background, well spaced 4 x 3 grid: long black rain streaks, rust drips, damp patch, peeling paint patch, torn blank posters, layers of torn paper, cement repair patch, soot smudge. No text. |
| `posters.png` | Sheet of 12 separate old torn street posters and handbills on transparent background, 4 x 3 grid, faded invented designs with Urdu-style unreadable lettering, no real people, parties or brands. |

## Order that helps most

1. B walls (7)  2. A shops (8)  3. C shutters (3)  4. D slabs and road  5. E leaves
