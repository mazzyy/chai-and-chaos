# Characters, vehicles and NPCs: study and plan

Written 3 Dec 2026 for Jinnistan (UE 5.8.4, M4 MacBook Air). It covers the player character, Pakistani vehicles (cars, rickshaws, buses, trucks, planes, helicopters), realistic movement, and GTA-style street life. Everything listed is free unless marked.

---

## 0. What the game has today

| Thing | Now | Problem |
|---|---|---|
| Player | Template **Manny** mannequin (`Content/Characters/Mannequins`), basic template locomotion | A grey robot doesn't belong in Karachi. Movement is stiff (no starts, stops or pivots) |
| Car | Template **sports car** (`BP_VehicleAdvSportsCar`, Chaos Vehicles) | Wrong car for Pakistan. Not approved yet |
| Bike | `AJinnistanBike`: an arcade 70cc bike that follows the ground and leans into turns | Good start. Has no rider animation |
| Helicopter | `AJinnistanHeli`: arcade, no physics | Floaty. Static rotor mesh |
| NPCs / traffic | none | The streets are empty |

Plugins already enabled: ChaosVehiclesPlugin, GameplayStateTree. The C++ module is ~1.9k lines, with get in/out on **E** in `JinnistanPlayerController`.

---

## 1. Ground rules (read first)

1. **Lookalikes, never copies.** Make vehicles that *read* as a Mehran, a Corolla, a Hiace or a W-11 bus through their proportions, era and wear. Use **no real badges, brand names or logos** (Suzuki, Toyota, PIA, Daewoo, Edhi, Sindh Police). GTA works the same way: every car is a fictional brand. Give everything our own names and liveries (for example **"Jinnistan Airways"** with a green tail of our own design). This also keeps the game legally safe.
2. **Realism comes from movement and wear, not polygon count.** Dust, sun-faded paint, dented bumpers, truck art, overloaded roofs and the right engine sound sell "Karachi" more than a perfect mesh does.
3. **Frame budget on the M4 Air.** Hero streets run at 52–60 fps today. Every system below has a budget (§6). Nothing ships if it costs more than its share.
4. **Same way of working as the buildings.** The user makes references (ChatGPT stills and 360° GIFs) and image→3D bases. I build, rig, tune and place them in Blender and Unreal. Every model gets a preview render and the user's OK before it goes into the game.
5. **One finished thing at a time.** Make one drivable car feel right from start to finish, then make the next one. Don't build twenty half-working cars.

---

## 2. The player character

### 2.1 How he should look

The default protagonist is a **Karachi local in his mid-20s**: lean, sun-darkened skin, short dark hair, trimmed beard or stubble. He should look like someone you would see on Burns Road, not a movie action hero.

Wardrobe (each outfit is a swappable set):

| Outfit | Pieces | Where it fits |
|---|---|---|
| Everyday (default) | Shalwar kameez in an off-white or dusty colour, sleeves rolled, **Peshawari chappal** | Saddar, old city, everywhere |
| Street | Faded jeans, plain T-shirt or polo, sneakers or chappal | Clifton, Sea View |
| Waistcoat | Kameez with a dark **waistcoat** (sadri) on top | Weddings, "boss" missions |
| Winter / night | Kameez with a shawl or a zip hoodie | Night missions |
| Work | Mechanic's coveralls, or a rickshaw driver's look with a cap | Story jobs |

Small details that make him read as Pakistani: a cheap digital or steel wristwatch, a phone sticking out of the kameez side pocket, a moustache option, and kameez creases and sweat patches on hot days.

**Reference step (user):** ChatGPT character turnaround stills for front, side, back and ¾ (prompt in §8). Do this before building anything, and approve the look first.

### 2.2 How we build him: MetaHuman (free)

- **MetaHuman Creator now runs inside the editor on macOS** (since 5.7). The 5.8 notes claim the editor, Creator and Animator work the same on macOS. Use it for face, skin, body proportions and hair. MetaHumans are free to use in Unreal projects.
- **Caveat on Mac:** MetaHuman Animator *body* solving is Windows-only. Facial solving works on Mac. Making a MetaHuman Identity from a photo or scan was limited on Mac in 5.7. We don't need either: we sculpt the face in Creator directly.
- **Body:** Creator's parametric body lets us make him lean, not gym-built.
- **Hair:** use **hair cards** (LOD 1+), not strand grooms, for gameplay. Strands are for cutscenes only, because they are too expensive for the Air.
- **Face animation:** on Mac, record with an iPhone and Live Link Face, then MetaHuman Animator facial solving. This is for cutscene lines later.

### 2.3 Clothes: the shalwar kameez problem

No ready-made MetaHuman outfit is a shalwar kameez, so we make it:

1. **Model it in Blender (free).** Model a loose kameez (knee length, side slits) and shalwar using Blender's **cloth simulation** to drape it over the MetaHuman body (exported as FBX). Marvelous Designer does this better but costs money; Blender is enough.
2. **Texture it.** Use a cotton or lawn fabric texture with print variations. The user can generate flat fabric swatches in ChatGPT (it already does this well for our textures).
3. **Skin it** to the MetaHuman skeleton in Blender. Weight transfer from the body gets 90% of the way.
4. **Make it move.** Only the **kameez hem and slits** get **Chaos Cloth** (painted cloth weights), so the hem flaps when he runs. The shalwar is skinned only. That keeps the cloth cheap.
5. Package it as a MetaHuman **Outfit Asset** (Chaos Cloth + MetaHuman plugins, 5.6+). Then the same kameez fits NPC bodies of other sizes too. That matters in §5.

Fallback if MetaHuman is too heavy on the Air: build our own character mesh on the UE5 Manny skeleton (MakeHuman/MPFB2 in Blender is free and its output is CC0). It is less realistic, but every animation below still works because it is the same skeleton family.

### 2.4 Moving like GTA: animation (free)

**Base: Epic's Game Animation Sample Project (GASP).** It is free on Fab and has **500+ mocap animations** with **Motion Matching**. Updated for 5.7. In 5.8 Epic is moving the sample onto the new animation framework (UAF), which is still experimental.

It gives us, already built:
- Natural starts, stops, pivots and turns in place. This is the main reason GTA walking feels "weighty".
- Walk, jog and sprint, crouch, strafing, jumps and landings.
- **Traversal:** vaulting over walls and climbing ledges, triggered by root-motion montages.
- It uses the UE5 Manny skeleton, so it retargets to MetaHuman with the IK Retargeter (standard, documented).

The GTA-specific moves we add on top:

| Feature | How |
|---|---|
| Get in / out of the car (open door, sit, close) | Montages plus **Motion Warping** to a door socket on each vehicle. Mixamo has free sit/stand anims, and we record the rest with video mocap (below). |
| Getting hit, falling off a bike, being thrown by a crash | **Physics Control plugin**, *production-ready in 5.8*. It blends animation with ragdoll, so he stumbles and catches himself like GTA's Euphoria instead of going limp. Full ragdoll only when knocked out. |
| Riding the 70cc bike / rickshaw | Simple sitting pose, plus lean and hands-on-handlebar IK (Control Rig, built in) |
| Third-person camera | Spring arm with lag, collision, camera shake on landing, FOV push when sprinting |
| Local mannerisms | Squatting at a dhaba, sitting on a charpai, waving down a rickshaw, phone call while walking. These come from video mocap. |

**Free animation sources:**
- **GASP** (Epic, free): core locomotion.
- **Mixamo** (Adobe, free, royalty-free for games): sitting, idles, gestures, fights. Retarget to Manny.
- **Video mocap:** film yourself on a phone, then turn the video into animation. **Rokoko Vision** (free tier is about 30 s/month, FBX/BVH out), **Mocai** (free plan, Manny-ready), **FreeMoCap** (open source, multi-camera, unlimited). This is how we get *Pakistani* body language that no store sells.
- **CMU mocap library** (free, huge, older quality). Use it for fillers.

---

## 3. Vehicles

### 3.1 The roster (what Karachi actually drives)

Priority is how much a vehicle defines Karachi's streets. Names are placeholders we invent; none use real brand names.

**Cars and light vehicles**

| Pri | Lookalike of | Placeholder name | Why it matters |
|---|---|---|---|
| ★★★ | Suzuki Mehran (boxy 800cc hatch) | "Mehrbaan 800" | The car of Pakistan. Must be the first drivable car |
| ★★★ | Toyota Corolla (2010s sedan) | "Karvaan GLi" | Most common sedan. Taxis, families, police |
| ★★★ | Honda CD-70 type bike | "Sawari 70" | Already in game as the arcade bike. Needs a model and rider |
| ★★★ | **Qingqi** motorcycle rickshaw (6-seater) | "Chingchi" | Iconic. Overloaded, sways |
| ★★★ | CNG auto-rickshaw (blue/green) | "Rickshaw" | Iconic. Two-stroke putter sound |
| ★★ | Suzuki Alto / Cultus hatch | "Nanha" | Very common modern small car |
| ★★ | Suzuki Bolan / Carry van | "Dabba van" | School vans, ambulances, cargo |
| ★★ | Toyota Hilux / "Dala" pickup | "Dala" | Police mobiles, security, cargo |
| ★★ | Honda Civic (newer) | "Shaan" | Rich-kid car in DHA/Clifton |
| ★★ | Land Cruiser / Prado SUV | "Sardaar" | VIP convoys, feudal lords. Missions |
| ★ | Toyota Hiace | "Hi-roof" | Intercity vans |
| ★ | Shehzore light truck | "Shehzor" | Market deliveries |

**Buses and trucks**

| Pri | Lookalike of | Notes |
|---|---|---|
| ★★★ | **Karachi W-11 minibus / coaster** (Mazda/Hino base) | Covered in **truck art**, chrome, bells, passengers on the roof, conductor hanging off the door. The most "Karachi" vehicle there is. A hero asset |
| ★★ | Red city bus (Peoples Bus style, new) | Clean, modern. Contrast with the W-11 |
| ★★ | Green BRT-style articulated bus | Runs on dedicated lanes. Ambient only, on its route |
| ★★ | **Bedford-style truck** with full truck art | Wooden carved doors, painted panels, chains, "Maa ki dua" text. A hero asset |
| ★★ | Water tanker | Everywhere in Karachi. Ambient traffic |
| ★ | Intercity luxury coach | Highways, bus terminals |
| ★ | Donkey cart / camel cart | Slow-moving obstacles. Use the arcade bike-style code, no Chaos |

**Aircraft**

| Pri | Type | Use |
|---|---|---|
| ★★★ | Light utility helicopter (Bell-407-like) | **Player-flyable**. Replaces the current heli mesh. Variants: news, police, private |
| ★★ | Narrow-body airliner (A320-like) in **Jinnistan Airways** livery | Ambient: takes off and lands at Jinnah Airport on splines |
| ★★ | Wide-body (777-like) | Ambient, rare, big moment |
| ★★ | Turboprop (ATR-like) | Ambient, domestic flights |
| ★ | Light aircraft (Cessna-like) | Player-flyable plane |
| ★ | Utility helicopter (Mi-17-like) in civil/rescue colours | Rescue/flood missions. Ambient flyovers |

**Note on size:** the playable world is capped at ≈100 km² (≈10 km across). A jet at 600 km/h crosses that in a minute. So **airliners are mostly ambient** (spectacle around the airport), and the **player flies the helicopter and the small plane**. That is also how GTA treats jets in practice.

### 3.2 How we build a vehicle model

**Why AI image→3D alone won't do for drivable vehicles:** TRELLIS and Hunyuan output one fused mesh. Wheels, doors and glass are welded together, topology is messy, and lighting is baked into the texture. That is fine for **parked or wrecked props and far-LOD traffic**, but a drivable car needs separate parts.

The pipeline for each drivable vehicle:

1. **References (user, ChatGPT).** Get side, front, back and top **orthographic views** (blueprint-style, same scale), a 360° rotation GIF, and close-ups of details (dashboard, tail lamps, grille, truck-art panels). Real phone photos of real vehicles in Karachi are even better, especially for wear and dirt.
2. **Base mesh.**
   - Option A (best quality): I **poly-model in Blender** over the orthos. A Mehran-type is a simple, boxy car, which makes it a good first one.
   - Option B (faster): start from a **CC0 or CC-BY** car of similar shape (Sketchfab, BlendSwap, Poly Haven) and reshape it in Blender. Check the licence on every one. Never use **NC** (non-commercial) models. Credit CC-BY authors.
   - Option C: an image→3D base just for the body shell, rebuilt cleanly on top (retopology), then wheels and doors modelled separately.
3. **Separate parts:** body, 4 (or 3 or 6) wheels, doors (openable later), steering wheel, glass, lights (emissive material: headlights, brake lights, indicators), interior (simple, since it is seen through the glass), driver seat position.
4. **Rig:** a skeletal mesh with a root bone, one bone per wheel, door bones and a steering-wheel bone. Physics asset: a simple box hull. That is what Chaos Vehicles needs.
5. **Materials** (UE Substrate, free): car paint with clear coat, plus a **dirt/dust mask** (Karachi dust on lower panels), rust, faded colour and decals. LODs: 3 levels. The far LOD can be the cheap image→3D mesh.
6. **Decals and texture sets (user can generate in ChatGPT):** flat **truck-art panels**, bumper stickers and Urdu slogans, route boards for buses ("Saddar–Tower–Keamari"), and Karachi-style number plates with made-up numbers.

Free tools used: **Blender** (modelling, UV, baking), **Material Maker** (free procedural textures), our own `tools/` scripts for import and LODs, and Unreal's Modeling Tools for fix-ups.

### 3.3 Making cars drive realistically (Chaos Vehicles, already enabled)

Chaos Vehicles is the standard, stable plugin. Chaos **Modular** Vehicles is still **experimental** (it is in the engine's Experimental folder and still changing in 5.8). Stay on standard Chaos.

Each vehicle gets its own **real-world numbers**. That is what makes a Mehran feel nothing like a Prado:

| | Mehran-type | Corolla-type | Qingqi | W-11 bus | Truck |
|---|---|---|---|---|---|
| Mass | ~650 kg | ~1,300 kg | ~450 kg loaded | ~6–8 t | ~10–15 t |
| Power | ~37 hp, slow | ~130 hp | ~10 hp (bike engine) | diesel, high torque, low rpm | diesel, very slow |
| Top speed | ~120 km/h, struggles | ~180 km/h | ~45 km/h | ~90 km/h | ~70 km/h |
| Feel | light, bouncy, rolls in turns | planted | **tippy** (high centre of mass) | big body roll, slow brakes | lumbering |

What to tune: engine torque curve and gear ratios, centre of mass (rickshaws and buses high, cars low), spring and damper per wheel, anti-roll, tyre friction per **surface** (tarmac, dirt road, sand on Sea View, wet road in the monsoon), and brake force.

**GTA feel without being a sim.** GTA is "realistic-looking but forgiving". We add:
- Speed-sensitive steering (less lock at speed), a yaw-stability assist, and a handbrake that lets the rear slide.
- Light air control and auto-righting after a flip (button hold).
- **Visual body motion:** the car body leans in turns, squats under acceleration and dives when braking. This is done with a small spring on a body bone in the vehicle's anim blueprint, on top of the physics. It is cheap and is the biggest single "realism" win.
- Wheels steer and spin, suspension visibly moves, the steering wheel turns, and the driver's hands follow it (IK).
- Camera: lag, slight FOV increase with speed, shake on bumps and impacts.

**Sound (huge for realism):**
- **MetaSounds** (built in): engine loops layered and crossfaded by RPM and load.
- The best source is **real recordings** made with a phone in Karachi: a Mehran idling and revving, a rickshaw two-stroke, a W-11 pressure horn, bike horns, a bus conductor's calls. They are free and impossible to buy.
- Fill gaps from **freesound.org**, using CC0 or CC-BY only.

**Damage (later phase):** first swap or detach the bumper and lights and crack the glass with a material swap. Then add soft body deformation via vertex offsets at impact points. Chaos fracture is too expensive for traffic.

**The rickshaw and the bike:** the 70cc bike stays **arcade** (`AJinnistanBike`), because GTA bikes are arcade too and physics bikes fall over. The **Qingqi and auto-rickshaw** become 3-wheel Chaos vehicles with a high centre of mass, so they tip when you corner too hard. That is funny and true to life.

### 3.4 Helicopters and planes

Chaos Vehicles only handles wheels. Flight is our own C++ (we already have `AJinnistanHeli`).

**Helicopter (upgrade the existing pawn):**
- Move from "arcade with no physics" to **simple physics forces**:
  - The collective is lift along the heli's *up* axis.
  - The cyclic tilts the body, so lift pushes it forward or sideways. This is the key heli feel.
  - The tail rotor gives yaw.
  - Add drag, ground effect near the floor, and gentle auto-levelling as a GTA-style assist.
- Visuals: a spinning rotor with **motion-blur disc material** at speed, rotor wash dust (Niagara) near the ground, and a skid and tail model.
- Sound: blade slap that changes with collective, from a CC0/CC-BY sound or a recording.

**Player plane (small Cessna-like):**
- Lift ∝ speed² × angle of attack, plus drag, thrust and stall at low speed.
- Ailerons, elevator and rudder animate on the mesh. Takeoff only from the airport runway or a highway.

**Ambient airliners:**
- No physics. They follow **splines** (approach path, touchdown, taxi, gate, pushback, takeoff) on a schedule, every few minutes.
- They need landing gear and flap animation, landing lights at night, engine roar with distance attenuation, and tyre smoke at touchdown. This makes the airport district feel alive, which suits the plan for the Airport area.

---

## 4. NPCs that live like GTA's

Two systems: **pedestrians** and **traffic**. Both use the GTA trick of **population streaming**. Spawn people and cars in a ring just outside the camera's view, keep a target density per area and time of day, and despawn them when they are far behind the player. The world always looks full, but only around you.

### 4.1 What Karachi's people look like

The mix differs **by area** (the same idea as the per-area building looks):

| Area | Who you see |
|---|---|
| Saddar / Burns Road | Mostly men in shalwar kameez, shopkeepers, porters with carts, chai wallahs, students, rickshaw drivers, private **security guards with shotguns** outside banks |
| Clifton / DHA | Families, joggers in western clothes, maids, drivers waiting by cars, guards at gates |
| Sea View | Families on the sand, camel and horse ride men, corn and gola-ganda vendors, couples, kids |
| Airport | Travellers with luggage trolleys, porters, taxi touts, staff in uniform |
| Everywhere | Women in shalwar kameez with dupatta, abaya or burqa; school children in uniform (mornings); traffic police; beggars and flower sellers at signals (shown with dignity) |

Base NPC types: about 12–16 body/face bases (age, build, gender), multiplied by outfits and colours.

### 4.2 Making many different people cheaply

- **MetaHuman Creator** for the 12–16 bases.
- **Mutable** (built in, **production-ready in 5.8**, tuned for crowd generation) assembles each NPC from parts: body, head, kameez colour and print, dupatta or cap or topi, shoes, beard or no beard. That gives hundreds of unique-looking people from a small set of assets. The shalwar kameez Outfit Asset from §2.3 is reused here.
- **MetaHuman Crowd plugin** (new in 5.8, **experimental**) switches characters between full MetaHumans close to the camera and cheap **instanced skinned meshes** far away. It is built for Mass and scales "from tens to thousands". It is experimental, so we test it on one street before relying on it.
- Fallback if it is unstable or slow on the Air: our own LOD switching (full skeletal mesh near, a simplified mesh with baked vertex-animation textures far, via Epic's AnimToTexture plugin).

### 4.3 How pedestrians think

- **Far away (hundreds of people): Mass AI + MassCrowd.** People move along **ZoneGraph** lanes that we generate from our own OSM sidewalk and street data in `tools/map`. Mass handles avoidance and flow cheaply.
- **Close to the player (≈20–40 people): real actors with a StateTree brain** (StateTree is already enabled). Behaviours:
  - walk somewhere, stop at a shop, chat in pairs, use a phone;
  - **Smart Objects**: sit at a dhaba table, squat at a tea stall, sit on a charpai, wait at a bus stop, haggle at a cart;
  - **react**: look at the player, step aside, shout at reckless driving, flee and scatter from gunshots or crashes, crowd around an accident (very Karachi);
  - hailing and boarding rickshaws and buses (later).
- Hits and car impacts use the same **Physics Control** blended ragdoll as the player.
- Voices: short Urdu/Sindhi/Pashto barks ("Bhai dekh ke!", "Oye!"), recorded by friends. They are cheap and give enormous flavour.

### 4.4 Traffic that drives like Karachi

**Don't use Epic's City Sample MassTraffic.** It is not an official engine plugin, it is tied to the City Sample project, and users report it broken in 5.7.

**Build our own lightweight traffic instead** (we already have the road network):
1. **Lane graph** generated from our OSM roads (lanes, one-ways, junctions, flyovers from `tools/hero/flyovers.py`).
2. **Cars far from the player are kinematic.** They slide along lane splines with a standard car-following model (IDM: keep a gap, brake for the car in front) and junction rules. This costs almost nothing.
3. **Cars near the player become real Chaos vehicles**, so crashes, pushing and being shot at are physical. Swap back when they are far away (GTA does exactly this).
4. Signals at big junctions, plus priority rules elsewhere.
5. **Karachi driving personality** (both fun and authentic):
   - honking everywhere, and bikes **filtering between cars**;
   - rickshaws and W-11 buses **stopping anywhere** to pick up passengers;
   - occasional wrong-way bikes and donkey carts holding up a lane;
   - VIP convoys that force everyone aside.
6. Drivers use a sitting pose with hands on the wheel (one shared anim). Buses carry roof passengers and a conductor as attached static-pose NPCs.

**Air traffic:** the spline schedule from §3.4. **Ambient helicopters** do occasional news or police flyovers.

---

## 5. Order of work

Each phase ends with something the user can see and approve.

| # | Phase | Result | User makes |
|---|---|---|---|
| 1 | **Look approval** | Hero turnaround sheets and 3 outfits approved | ChatGPT turnaround stills (prompt §8.1) |
| 2 | **Player v1** | MetaHuman hero in kameez (cloth hem) with GASP locomotion, replacing Manny | Fabric swatches |
| 3 | **First real car end-to-end** | Mehran-type: model, rig, tuned handling, body lean, own engine sound, get in/out anim | Orthos and GIF (prompt §8.2), Mehran sound recording if possible |
| 4 | **Core Karachi fleet** | Corolla-type, Qingqi, auto-rickshaw, CD-70 model on the arcade bike, W-11 bus with truck art | References, truck-art panels |
| 5 | **Traffic v1** | Kinematic traffic on Shahrah-e-Faisal and Burns Road, swapping to physics near the player | — |
| 6 | **Pedestrians v1** | Saddar crowd: Mutable variants, Mass far, StateTree near, dhaba Smart Objects | Clothing refs for NPC types |
| 7 | **Air** | Physics-based heli and new heli model; airliner schedule at the airport; small plane | Aircraft refs, livery design |
| 8 | **Polish** | Ragdoll reactions, crash damage, voice barks, more vehicles | Recordings |

Phases 3–4 (vehicles) can run alongside phase 2 (player). Traffic and pedestrians come after the hero streets they live on are finished, which fits the area-by-area way of working.

---

## 6. Performance budget (M4 Air, target ≥ 45 fps in hero areas)

| System | Budget | How we keep it |
|---|---|---|
| Player MetaHuman | ~2 ms | LOD 1 in gameplay, hair cards, cloth only on the hem |
| Near NPC actors | 20–40 actors, ~3 ms | Mutable-merged meshes (1 draw per person), animation update rate scaled by distance |
| Far crowd | hundreds, ~1 ms | Mass + instanced skinned meshes / vertex-animation textures |
| Traffic | 40–80 cars, ≤ 8 with physics | Kinematic far, Chaos near, LOD 2 meshes far |
| Ambient aircraft | 1–2 at a time | Spline only, no physics |

We measure each phase with the existing `-JinnPerf` flag before it ships.

---

## 7. Free tool list

| Need | Tool | Cost / licence |
|---|---|---|
| Faces, bodies, hair | MetaHuman Creator (in editor, Mac since 5.7) | Free in UE |
| Clothing variants for crowds | Mutable (built in, prod-ready 5.8) | Free |
| Crowd LOD | MetaHuman Crowd plugin (5.8, experimental) / AnimToTexture | Free |
| Clothing modelling | Blender cloth sim | Free (GPL) |
| Base humans (fallback) | MakeHuman / MPFB2 | Free, CC0 output |
| Locomotion | Game Animation Sample (Motion Matching, 500+ anims) | Free on Fab |
| Extra anims | Mixamo | Free, royalty-free |
| Own mocap | Rokoko Vision (free tier), Mocai, FreeMoCap | Free tiers / open source |
| Ragdoll and hit reactions | Physics Control (prod-ready 5.8) | Built in |
| Facial animation | MetaHuman Animator (facial on Mac) + iPhone Live Link Face | Free |
| Driving | Chaos Vehicles (enabled) | Built in |
| AI | Mass, ZoneGraph, StateTree, Smart Objects | Built in |
| Vehicle modelling | Blender, Material Maker | Free |
| Base models | Sketchfab/BlendSwap/Poly Haven **CC0 or CC-BY only** | Credit CC-BY; avoid NC |
| Image→3D (props, far LODs) | TRELLIS / Hunyuan3D (already used) | Use RGBA inputs (see RMBG note) |
| Sound | MetaSounds, phone recordings, freesound.org CC0/CC-BY | Free |

---

## 8. Reference prompts for ChatGPT

### 8.1 Hero character turnaround

The full set (3 face options, 4 outfit turnarounds, details, fabric, rotation GIF, mood shot) is **Prompts 56–66 in `docs/ai-prompts.md`**. The short version is below.

> Character turnaround sheet for a realistic video game protagonist: a lean Pakistani man from Karachi, around 25, warm brown sun-tanned skin, short black hair, trimmed beard, tired but sharp eyes. He wears an off-white cotton shalwar kameez with sleeves rolled to the forearm, a slightly creased knee-length kameez with side slits, and brown Peshawari chappal. Show **front, left side, back, and three-quarter views** side by side, full body, neutral A-pose, same scale, plain light-grey (#d9d9d9) background, soft even studio light, photoreal, no text, no props.

Make variants of it with the street, waistcoat and winter outfits from §2.1.

### 8.2 Vehicle orthographic sheet (example: Mehran-type)

> Orthographic blueprint-style reference of a small boxy 1990s–2000s Pakistani 800cc hatchback in faded white paint, **no badges or brand logos**: exact **side, front, rear and top views**, aligned and to the same scale, plain light-grey (#d9d9d9) background, flat even light, photoreal, realistic Karachi wear (dust on lower panels, small dents, sun-faded paint, aftermarket chrome strip), no people, no text.

Then ask for a **full 360° rotation GIF** of the same car, and close-ups of the dashboard and tail lamps.

### 8.3 Truck-art panels (textures)

> Flat, front-on, evenly lit texture of a Pakistani truck-art painted panel: bright folk-art flowers, peacocks, chevrons and mirror-work borders on a wooden panel, high detail, no perspective, no shadows, seamless edges, 2048×1024.

---

## 9. Decisions for the user

1. **The hero's look.** Approve or adjust §2.1 (age, build, default outfit).
2. **The first car.** I suggest the Mehran-type as the first drivable car (simple to model and the most Pakistani).
3. **Names.** Fictional brand and airline names are needed. The placeholders above are fine for now.
4. **NPCs now or later.** Earlier guidance was "no people focus" while the hero streets get built. This plan keeps traffic and pedestrians *after* their streets are finished. Say if you want them sooner.

## Sources

- MetaHuman 5.7 release notes (Creator on macOS/Linux): https://dev.epicgames.com/documentation/metahuman/metahuman-5-7-release-notes
- MetaHuman 5.8 release notes (platform parity): https://dev.epicgames.com/documentation/metahuman/metahuman-5-8-release-notes-in-unreal-engine
- Unreal Engine 5.8 release notes (MetaHuman Crowd, Mutable, Physics Control, Mac notes): https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-8-release-notes
- Game Animation Sample (500+ anims): https://www.unrealengine.com/en-US/blog/game-animation-sample
- GASP 5.7 update (Mover, UAF plans): https://www.unrealengine.com/tech-blog/explore-the-updates-to-the-game-animation-sample-project-in-ue-5-7
- MetaHuman parametric / outfit asset setup: https://dev.epicgames.com/documentation/metahuman/parametric-asset-setup-for-metahuman
- City Sample (Mass crowd/traffic): https://dev.epicgames.com/documentation/en-us/unreal-engine/city-sample-project-unreal-engine-demonstration
- City Sample broken on 5.7 (forum): https://forums.unrealengine.com/t/ue-5-7-city-sample-broken/2701997
- Chaos Modular Vehicles (experimental): https://dev.epicgames.com/documentation/en-us/unreal-engine/chaos-modular-vehicles-overview
- Rokoko Vision: https://www.rokoko.com/products/video
- FreeMoCap: https://sourceforge.net/mirror/the-freemocap-project
