# Jinnistan — image→3D reference prompts

For generating reference images in ChatGPT/DALL·E, then turning each into a mesh with a
Hugging Face image→3D model (TRELLIS, Hunyuan3D-2, etc.).

## How to shoot every reference (do this for all of them)
A clean single-object photo gives by far the best mesh. Each prompt below already ends with the
right instruction, but the rules are:
- **One object only**, centred, whole thing in frame with a small margin.
- **Plain seamless background, light neutral grey (#d9d9d9)** — no street, no scene, no horizon.
- **Soft even studio light**, no harsh cast shadow (a faint contact shadow under it is fine).
- **3/4 view from slightly above** — front + one side visible, a hint of the roof/top.
- Photoreal, sharp, high detail, **1:1 square**, no text/watermark/people.
- For a building, make it a **complete standalone block** (all four sides plausible), not a cropped façade.

Boilerplate appended to each prompt:
> *single object, plain light-grey studio background, soft even lighting, 3/4 view from slightly above, photorealistic, high detail, centred, full object in frame, no background scene, no people, 1:1 square.*

---

## LANDMARKS

### 1. Mazar-e-Quaid (the priority — replaces the current weak one)
> A grand white marble mausoleum in modern Islamic style: a near-cubic base roughly as wide as it is
> tall, each of the four faces pierced by one tall pointed Moorish arch, crowned by a single large
> smooth white dome. It stands on a wide raised stepped marble platform reached by broad staircases,
> with low terraced walls around it. Pristine white marble, minimal ornament, clean crisp edges,
> bright clear daylight. *[+ boilerplate]*

### 2. Colonial Venetian-Gothic public hall (Frere Hall style)
> A two-storey colonial public hall in warm yellow Gandhara limestone, Venetian-Gothic: pointed
> arched arcades on both floors, a square central clock-and-bell tower rising above the roofline,
> steep gabled roof, carved stone balustrades, arched windows. Weathered historic stone, set as a
> freestanding building. *[+ boilerplate]*

### 3. Colonial clock tower (Merewether-style market tower)
> A tall freestanding Victorian-Gothic stone clock tower, square plan tapering upward, yellow
> limestone with pointed-arch openings, a clock face on each side near the top, a small spire with
> finial. Weathered colonial stonework. *[+ boilerplate]*

### 4. Seaside colonial pavilion (Jehangir Kothari Parade style)
> An open domed seaside pavilion of pale cream stone: an octagonal raised platform with a ring of
> slender columns carrying pointed arches, topped by a shallow ribbed dome, wide steps up on each
> side, ornamental stone railings. Sun-bleached coastal stone. *[+ boilerplate]*

---

## STREET LIFE (vehicles & carts)

### 5. Pakistani auto-rickshaw (truck-art)
> A three-wheeled Pakistani auto-rickshaw, black-and-yellow body, canvas canopy roof, open sides,
> single front wheel, bench seat, decorated with colourful hand-painted truck-art flourishes and
> chrome trim, small fictional number plate. Slightly dusty, well used. *[+ boilerplate]*

### 6. Truck-art minibus (Karachi W-11 style)
> A boxy Pakistani city minibus covered in exuberant hand-painted truck art — floral panels, chrome
> fittings, dangling chains along the bumper, a crown-shaped roof visor, bright multicolour, fictional
> route board reading "11". Dusty, lived-in. *[+ boilerplate]*

### 7. Qingqi / loader rickshaw
> A motorbike-fronted six-seater Pakistani Qingqi rickshaw: a 125cc motorcycle front welded to a
> covered passenger cabin on two rear wheels, metal roof, bench seats facing outward, painted blue
> and red, dusty. *[+ boilerplate]*

### 8. Fruit handcart (thela)
> A wooden four-wheeled Pakistani street fruit cart (thela) with large spoked wooden wheels, a flat
> angled top piled with neat rows of oranges, bananas and apples, a single cloth sun-canopy on poles,
> a hanging weighing scale. Weathered wood. *[+ boilerplate]*

### 9. Street food cart (bun-kebab / gol-gappa)
> A Pakistani roadside food cart: a steel-and-glass display cart on wheels with a griddle and a tray
> of fried snacks, stacked steel bowls, condiment jars, a gas cylinder underneath, a small cloth
> canopy, fictional handpainted sign. Greasy, well-used metal. *[+ boilerplate]*

### 10. Water tanker pickup (Suzuki)
> A small white Pakistani Suzuki pickup truck carrying a dented steel water tank on the flatbed, a
> delivery hose coiled on top, muddy wheels, a little hand-painted decoration on the cab, fictional
> plate. Dusty and worn. *[+ boilerplate]*

---

## STREET LIFE (fixtures)

### 11. Roadside shrine (small mazar)
> A small green-domed roadside shrine: a tiny square whitewashed chamber with a single pointed-arch
> doorway hung with green cloth, a small green onion dome and crescent finial, string of flags, a few
> marigold garlands. Modest and weathered. *[+ boilerplate]*

### 12. Flower & garland stall
> A small roadside flower stall: a wooden table and rack under a cloth awning, heaped with marigold
> garlands, rose petals in baskets and jasmine strings hanging in rows. Bright flowers, weathered wood
> frame. *[+ boilerplate]*

### 13. Decorated Clifton beach camel (replaces the weak one)
> A single standing dromedary camel decorated for beach rides: a colourful mirrored saddle blanket,
> pom-pom tassels and bells on the harness, bright woven reins, a small ornate seat on its back.
> Full body, all four legs visible, standing on flat ground. *[+ boilerplate]*

### 14. Bus-stop shelter
> A simple Pakistani roadside bus-stop shelter: a flat steel canopy on two posts over a metal bench,
> a side panel with a fictional painted advertisement, a little rust and dust. *[+ boilerplate]*

---

## KARACHI HOUSES (Pakistani residential — build a few of each, then I place them in the residential chunks)
All are **detached standalone buildings** — model the whole house incl. its boundary wall, so it drops into a plot.

### 15. Middle-class town house (120-yard, 2-storey)
> A two-storey Pakistani town house in painted cement plaster (cream/beige), a flat roof with a low
> parapet, a rooftop water tank and a satellite dish, grilled windows, a small first-floor balcony with
> an iron railing, a ground-floor car porch behind a metal sliding gate set in a low boundary wall, wall
> AC units and an electricity meter box. Lived-in, slightly weathered. *[+ boilerplate]*

### 16. Narrow row house (3-storey, single frontage)
> A tall narrow three-storey Karachi row house one window-bay wide, pastel painted plaster, projecting
> grilled balconies on each floor, a roller-shutter garage at street level, a parapet roof with a water
> tank, exposed wiring down the facade. *[+ boilerplate]*

### 17. Defence / Clifton modern bungalow
> A large modern two-storey Pakistani bungalow in clean white and grey plaster with stone-cladding
> accents, a flat roof, big tinted windows, a wide ornamental metal gate in a tall boundary wall, a
> small front lawn and a car porch, rooftop water tanks. Upscale, well kept. *[+ boilerplate]*

### 18. Old colonial-era bungalow (single-storey, veranda)
> A single-storey colonial-era Karachi bungalow in faded yellow lime plaster, a deep front veranda with
> arched openings and plastered columns, tall shuttered windows, a clay-tiled sloped roof over the
> veranda and flat roof behind, a low compound wall with a simple gate. Weathered, historic. *[+ boilerplate]*

### 19. Katchi-abadi / informal house
> A small single-storey informal Karachi house of exposed grey concrete block and red brick, an uneven
> flat roof with a corrugated-metal section weighed down by bricks, a plain metal door, one small barred
> window, tangled overhead wires and a plastic water drum. Rough and cramped. *[+ boilerplate]*

### 20. Residential flats block (5-storey)
> A five-storey Pakistani apartment block in weathered cement plaster, rows of small iron-railed
> balconies with hanging laundry, grilled windows, window AC units, a cluster of water tanks and dishes
> on the flat roof, a plain ground-floor entrance with a name plaque, bundles of exposed cable. *[+ boilerplate]*

### 21. Compound boundary wall + gate (standalone piece)
> A section of a Pakistani house boundary wall about 2 m high, painted plaster topped with decorative
> concrete balusters, a tall ornamental wrought-iron double gate with a small pedestrian gate beside it,
> a name/number plate and a bell push. Standalone wall segment. *[+ boilerplate]*

---

## ROAD CROSSINGS — "pul" (common in Karachi)

### 22. Pedestrian foot-over-bridge (paedal pul)
> A steel pedestrian foot-over-bridge spanning a road: a covered walkway on tall columns with a
> staircase down each end, a flat metal roof, mesh side railings, fictional advertisement panels on the
> flanks, some rust. Full span, standalone. *[+ boilerplate]*

### 23. Vehicle underpass mouth (underground pul)
> The entrance mouth of a Karachi road underpass: a wide concrete ramp descending below road level
> between sloped retaining walls, a concrete portal header with a fictional name board, lane markings,
> railings along the top edges, grimy weathered concrete. *[+ boilerplate]*

### 24. Flyover / overhead bridge span
> A straight section of a Pakistani urban concrete flyover: a raised roadway deck on tall round concrete
> piers, crash barriers along both edges, expansion joints, weathered stained concrete. Standalone span. *[+ boilerplate]*
