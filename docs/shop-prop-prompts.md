# Shop interior props: image prompts (ChatGPT) -> TRELLIS 3D

Save every image as a **separate PNG** in `~/Downloads/assets3/` with the file name given. One object per image.

**Add this to the end of every prompt** (TRELLIS needs it):

> Single object, isolated on a plain pure-white background, three-quarter front view from slightly above eye level, the whole object fully visible with empty margin around it (nothing cut off at the edges), soft even studio lighting, no shadow on the background, photorealistic, worn and used look of a small shop in Karachi, Pakistan. Labels and packaging are made-up generic designs with no real brand names or logos. Square image, 1024 x 1024.

| # | File name | Prompt (then add the line above) |
|---|---|---|
| 1 | `sp-grocery-shelf.png` | A tall old wooden shelf unit from a Karachi kiryana (grocery) store, 5 shelves packed with spice boxes, tea packets, biscuit packs, tins, cooking-oil bottles and big glass jars of lentils. |
| 2 | `sp-grocery-counter.png` | A shop counter: a wooden base with a glass display case on top, showing biscuits and sweets, with three round plastic-lid sweet jars and a small weighing scale on the counter. |
| 3 | `sp-sacks.png` | A group of four open jute sacks of rice, red lentils, chickpeas and sugar, tops rolled down, a steel scoop in one. |
| 4 | `sp-snack-strips.png` | A tall stand of hanging snack-sachet strips and chips packets clipped on a metal rod, bright colourful made-up packaging. |
| 5 | `sp-cloth-shelf.png` | A wooden wall shelf from a Karachi cloth shop, stacked with folded unstitched suit fabric in many colours and prints, rolled fabric bolts on the top shelf. |
| 6 | `sp-cloth-bolts.png` | An upright rack holding about twelve rolled fabric bolts (lawn, cotton, printed), standing on end. |
| 7 | `sp-pharmacy-shelf.png` | A white metal shelving unit from a Karachi medical store, neat rows of medicine boxes, syrup bottles and plastic pill jars. |
| 8 | `sp-pharmacy-counter.png` | A pharmacy counter with a glass top and glass front, medicine boxes inside, a small calculator and a receipt book on top. |
| 9 | `sp-mobile-cabinet.png` | A glass display cabinet from a Karachi mobile phone shop, lit inside, rows of phones on stands and phone-box packaging on glass shelves. |
| 10 | `sp-accessory-wall.png` | A pegboard wall panel covered with hanging phone covers, chargers, cables and earphones in blister packs. |
| 11 | `sp-mithai-counter.png` | A sweet shop (mithai) glass display counter with steel trays of colourful Pakistani sweets: gulab jamun, barfi, jalebi, laddu. |
| 12 | `sp-shoe-shelf.png` | A shoe shop wall shelf with rows of sandals, chappals, school shoes and sports shoes. |
| 13 | `sp-drinks-fridge.png` | An upright glass-door drinks fridge full of soft-drink bottles and cans with made-up labels, a plain red top panel with no logo. |
| 14 | `sp-tea-stall.png` | A dhaba tea stall setup: a small gas stove with a big aluminium tea pot, steel milk pan, glass tea cups on a tray, all on a small wooden table. |
| 15 | `sp-plastic-stools.png` | A stack of three cheap plastic stools in red, blue and green next to one stool standing on its own. |
| 16 | `sp-cash-counter.png` | A small wooden cash counter with a steel cash box, an old calculator, a ledger book and a plastic tray of loose change. |

## What happens next
1. `tools/props/queue_clifton.sh`-style queue: Apple Vision cut-out -> TRELLIS -> GLB (runs when Unreal is closed).
2. Blender clean-up (decompress, scale to real size, base on the floor).
3. Placed inside open shops of the hero buildings (Burns Road, flyover-side shop houses): shelves on the back and side walls,
   counter at the front, sacks / stools on the pavement. The flat photo back walls stay only where a shop is shuttered.
