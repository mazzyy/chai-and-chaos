# City houses: analysis, designs, placement (3 Dec 2026)

Goal: the ordinary city shows almost only apartment boxes. Real DHA and PECHS are streets of walled family houses.
Replace the map buildings on house land with our own house models (owner's 9 reference photos + Clifton villa kit),
each a whole plot: compound wall, gates, forecourt, garden, house, roof clutter, pipes, grime.

## 1. Where houses belong (tools/city/house_survey.py -> build/city/houses/survey.json, survey_*.png)
| Area (district in our map) | Buildings | House land | Why |
|---|---|---|---|
| DHA Phase 5 / 6 / 7 (Sea View district) | 6,024 | 5,260 | OSM tags them `building=house`, 2 storeys (5,165) |
| PECHS Block 2 (Mazar district) | 1,794 | 849 | 1950s-80s houses, 160-340 m2, off the main roads (OSM `addr:place`) |
| Saddar, Airport | 5,713 | 9 | bazaars, flats, offices: stay as they are |
Not houses: places of worship, schools, hospitals, shops on main roads, towers, anything over 3 storeys or 1,100 m2.
Plot sizes (covered area / 0.6): 120 yd 25, 240 yd 404, 500 yd 4,037, 1000 yd 1,492, 2000 yd 160.

## 2. House types (tools/city/house_kit.py), one per reference
| Type | After | Plots | Key parts |
|---|---|---|---|
| luxe | ref 1 (celebrity house) | 1000-2000 yd | cantilever slabs, wood soffits, LED downlights, glass walls + rails, stone column, tall vertical-slat gate |
| medit | ref 2 (Spanish villa) | 500-1000 yd | clay-tile hip roofs (new `htile`), tower room, arched loggia, balusters, ledgestone piers with lamps, railing wall |
| cubist | ref 3 (white boxes) | 500-1000 yd | white + travertine + grey panel boxes, ribbon glass, board fence on the wall, pool + frame |
| dha80 | ref 4 (1980s DHA) | 300-500 yd | rough stucco, triangle motifs, small windows, grey panel gate under a tile canopy, brick drive (new `hbrick`) |
| warm | ref 5 (beige modern) | 300-500 yd | double-height portico, ledgestone strip (new `hstack`), tall door, roof pergola |
| bahria | ref 6 (small box) | 120-240 yd | ledgestone panel, deep window frame, corner balcony, low wall + wood gate |
| row | ref 7 (Bahria terrace) | 120-240 yd | carport under the first floor, deep eave bands, brick drive, no side walls |
| seventies | ref 8 (1970s house) | 300-500 yd | round tower bay, tile window canopies, brick piers, white steel gates or the owner's gate model, carport, planters |
| newbuild | ref 9 (new small house) | 120-240 yd | dark border frame, wood strip, glass rail, LEDs, open stair, orange steel gates, patterned tiles (new `hfloor`) |
| pechs50 | PECHS 1950s-60s | 300-500 yd | villa_kit V3 body, jaali panels in the wall, the owner's ornate gate, teal side gate, neem tree |
| V1, V2 | Clifton villa kit | 500-1000 yd | existing modern / stone villas with the owner's gate designs and bougainvillea |
Owner assets used: gate images (villa_kit gates), SM_Gate / SM_DoorCarved / SM_DoorWood models, cl-planter, palms, neem.
Library: 102 meshes (12 types x sizes x 3 variants), 774-8,896 triangles each (`house_place.py --lib`).

## 3. Placement (tools/city/house_place.py -> build/city/houses/place.json)
Each block between the roads is split between its buildings (Voronoi); the plot = footprint + Karachi setbacks
(front up to 7.5 m, sides up to 2 m, back up to 3 m), never into the neighbour's share; the house faces the nearest street.
A type is chosen by area (DHA / PECHS) and plot size, stretched at most 20 %; neighbours never repeat a type.
Result: 4,194 houses (69 % of house land): dha80 1,298, warm 815, medit 586, cubist 553, seventies 411, V1/V2 229,
pechs50 99, newbuild 81, bahria 63, luxe 58. 1,646 plots found no type that fits (very wide / deep / odd): they keep the
old building for now. Props: 2,528 palms, 99 neem, 815 planters, 474 owner doors, 221 owner gate models, 1,645 cars / bikes.

## 4. Checks so far (renders in build/city/houses/)
- show/r1_front.jpg, r1_quarter.jpg: every type on its own plot. show/r2_compare.jpg: medit and row after fixes.
- area/aerial_r1.jpg, area/street_r1.jpg: DHA and PECHS before / after (old buildings and their 3D facades removed).

## 5. Open points before Unreal
1. Owner approval of the designs (product rule: preview first). Cars in driveways also need the vehicle approval.
2. Fit the remaining 1,646 plots: more plot sizes per type (wide 1000 yd, corner plots, deep 120 yd).
3. Better palm (nature NT_Palm instead of the old map palm); rooms behind the house windows (kit.room, as on Burns Road).
4. My street-dressing plots (tools/city/dress_plots.py) must skip house plots, or walls double up.
5. Unreal: import 90 meshes + props as instances (CityHouses_<cx>_<cz>, 800 m cells), remove the replaced map buildings
   (chunk copies cut by footprint, like the facade shop cuts) and their facade units / balconies / doors; backup first.
