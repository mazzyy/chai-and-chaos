// Mini Pakistan plan data. World metres: east (x), south (y) — same as world.json / the game. North = smaller y.
// Edit this file to move regions; the page recomputes every area. Karachi itself comes from build/mapplan/karachi.json.
window.PLAN = {
  limitKm2: 100,
  regions: [
    { id: "balochistan", phase: 2, name: "Balochistan coast", color: "#c08a4a", rect: [-6900, 1800, -3880, 4500],
      biome: "Desert cliffs on the sea: Makran coast, Hingol rock formations",
      places: [
        { n: "Makran Coastal Highway", at: [-5200, 3900], a: "Two-lane road cut along sandstone cliffs, bridges over dry river beds. Drive west from Karachi.", src: 3 },
        { n: "Princess of Hope rock", at: [-6100, 2600], a: "Wind-carved sandstone pillar shaped like a woman looking out; the most famous Hingol formation.", src: 3 },
        { n: "Kund Malir beach", at: [-6300, 4200], a: "Empty curved beach between cliffs, inside Hingol National Park.", src: 3 },
        { n: "Fishing / mud-brick village", at: [-4600, 2400], a: "Low flat-roofed mud-plaster houses, boats on the sand, palm-frond shades.", own: true }
      ],
      roads: ["Cliff road with stone retaining walls", "Concrete bridge over the Hingol river bed"],
      reuse: "Landscape + rock models (owner's ChatGPT images → TRELLIS), Burns Road decal sheet for weathering", days: 0.5 },
    { id: "delta", phase: 2, name: "Indus delta", color: "#5f9e7a", rect: [8420, 0, 9120, 5000],
      biome: "River mouth: mangroves, mud flats, fishing boats",
      places: [
        { n: "Indus mouth & mangroves", at: [8870, 3800], a: "The Indus splits into channels lined with mangroves before the Arabian Sea.", own: true },
        { n: "Fishing jetty", at: [8700, 4400], a: "Wooden jetty with painted fishing boats.", own: true }
      ],
      roads: ["Long low causeway across the channels"], reuse: "Water material, palms/shrubs, boat props (TRELLIS)", days: 0.25 },
    { id: "punjab", phase: 1, name: "Indus corridor & motorway", color: "#9db86a", rect: [8420, -7900, 9120, 0],
      biome: "Plains, canals, fields; the Indus and the motorway run north side by side",
      places: [
        { n: "Indus road bridge", at: [8770, -3200], a: "Long multi-span concrete bridge where the motorway crosses the Indus.", own: true },
        { n: "Motorway interchange & toll plaza", at: [8770, -1400], a: "Trumpet interchange where the Lahore branch leaves; green signs, toll booths.", own: true },
        { n: "Canal with tube-well hut", at: [8600, -5600], a: "Brick-lined canal, mud-plaster farm houses, wheat and sugarcane fields.", own: true }
      ],
      roads: ["Motorway on embankment", "Multi-span river bridge", "Trumpet interchange"], reuse: "Road kit, traffic signals, billboards (owner's posters)", days: 0.5 },
    { id: "lahore", phase: 1, name: "Lahore (mini)", color: "#b5533c", rect: [9320, -2200, 11520, 0],
      biome: "Mughal old city + modern family neighbourhood",
      places: [
        { n: "Badshahi Mosque", at: [9800, -1950], a: "Mughal mosque (1673–74, Aurangzeb): red sandstone with white marble inlay, three marble domes, four tall minarets, huge courtyard. Respected site.", src: 0 },
        { n: "Lahore Fort & Hazuri Bagh", at: [10300, -2000], a: "Akbar's fort (1566), enlarged by Shah Jahan and Aurangzeb; Sheesh Mahal of mirror mosaic; Hazuri Bagh garden between fort and mosque.", src: 0 },
        { n: "Minar-e-Pakistan", at: [9650, -1400], a: "National monument (1968) in Greater Iqbal Park: tapering tower on a flower-shaped base.", src: 0 },
        { n: "Wazir Khan Mosque & Walled City", at: [10750, -1450], a: "1634–41, famous kashi-kari tile work; narrow bazaars, havelis, wooden balconies, Delhi Gate.", src: 0 },
        { n: "Family neighbourhood (Gulberg / Model Town style)", at: [11000, -550], a: "Two-storey brick-faced and plaster bungalows behind boundary walls, wide tree-lined roads.", own: true },
        { n: "Kalma Chowk flyover + underpass", at: [10300, -350], a: "Flyover on Ferozepur Road (2011) over a five-lane underpass (2013): our showcase junction.", src: 5 }
      ],
      roads: ["Kalma Chowk: flyover + underpass", "Orange Line-style elevated metro viaduct", "Bridge over the Ravi"],
      reuse: "Burns Road kit (old bazaars), villa kit (family houses), landmark pipeline for mosque / fort / minar", days: 1 },
    { id: "islamabad", phase: 1, name: "Islamabad (mini)", color: "#3c7f6a", rect: [6420, -7900, 8420, -6030],
      biome: "Planned green capital at the foot of the Margalla Hills",
      places: [
        { n: "Faisal Mosque", at: [6800, -7650], a: "Vedat Dalokay's tent-like concrete prayer hall with four pencil minarets, at the foot of the Margallas. Respected site.", src: 1 },
        { n: "Daman-e-Koh viewpoint", at: [7450, -7780], a: "Lookout on the Margalla Hills with a view over the city and the mosque.", src: 1 },
        { n: "Pakistan Monument", at: [8150, -6350], a: "Petal-shaped monument on the Shakarparian hills with murals inside.", src: 1 },
        { n: "F-6 / F-7 sector houses", at: [7000, -6800], a: "Grid sectors with markaz (market) in the middle; white and brick family houses with green belts between sectors.", own: true },
        { n: "Zero Point interchange", at: [7750, -6750], a: "Cloverleaf (opened 2011) where Islamabad Highway meets Srinagar Highway: our showcase loops.", src: 6 }
      ],
      roads: ["Zero Point cloverleaf", "Srinagar Highway (wide dual carriageway)", "Margalla hill road with hairpins"],
      reuse: "Villa kit (houses), landmark pipeline (mosque, monument), road kit", days: 0.75 },
    { id: "kashmir", phase: 2, name: "Kashmir valley", color: "#2f8f5b", rect: [9320, -8800, 11600, -6030],
      biome: "Green river gorge, pine forest, wooden villages (geography only)",
      places: [
        { n: "Neelum river gorge", at: [10400, -7400], a: "Fast blue-white river in a deep green valley between high peaks.", src: 2 },
        { n: "Arang Kel hill village", at: [11100, -8300], a: "Hilltop village of traditional wooden houses above the valley.", src: 2 },
        { n: "Keran riverside", at: [9900, -7000], a: "Riverside village with stone-and-timber houses and tin roofs.", own: true },
        { n: "Suspension footbridge", at: [10600, -7600], a: "Steel-cable footbridge with wooden planks across the Neelum.", own: true }
      ],
      roads: ["Valley road along the river", "Cable suspension footbridges"], reuse: "Unreal conifer + shrub samples (already exported), river water", days: 0.75 },
    { id: "hunza", phase: 2, name: "Hunza & Karakoram Highway", color: "#6d7fa6", rect: [7400, -11500, 10400, -8800],
      biome: "High mountains, turquoise lake, the KKH; snow peaks as backdrop",
      places: [
        { n: "Attabad Lake", at: [9200, -10300], a: "Turquoise lake formed by the January 2010 landslide that blocked the Hunza river.", src: 2 },
        { n: "Pak-China Friendship Tunnels", at: [8600, -10000], a: "KKH bypass round the lake: ~5 km of tunnels and two large bridges (opened 2015).", src: 4 },
        { n: "Hussaini suspension bridge", at: [9900, -11100], a: "Pedestrian hanging bridge over the Hunza river, wooden deck about 194 m long.", src: 4 },
        { n: "Baltit Fort", at: [8100, -9500], a: "Old stone-and-timber fort on a rock spur above Karimabad.", own: true },
        { n: "Passu Cones skyline", at: [9900, -11450], a: "Jagged cathedral-like peaks; Rakaposhi and Nanga Parbat on the far backdrop.", own: true }
      ],
      roads: ["KKH tunnels", "Large KKH bridges", "Hanging footbridge"], reuse: "Landscape from real elevation data, river water, rock + snow material", days: 1 }
  ],
  rivers: [
    { n: "Indus", w: 160, phase: 1, pts: [[9600, -11500], [9100, -10300], [8770, -9200], [8770, -6000], [8800, -3200], [8760, 0], [8750, 3000], [8650, 5000]] },
    { n: "Indus (delta channel)", phase: 2, w: 60, pts: [[8820, 2600], [9150, 3800], [9250, 5000]] },
    { n: "Hunza river", phase: 2, w: 70, pts: [[10400, -11200], [9900, -11000], [9200, -10300]] },
    { n: "Neelum / Jhelum", phase: 2, w: 70, pts: [[11600, -8600], [10800, -7800], [10000, -7000], [9320, -6500], [8790, -6300]] },
    { n: "Ravi", w: 60, phase: 1, pts: [[11520, -2000], [10800, -2150], [10000, -2150], [9320, -1600], [8790, -1100]] },
    { n: "Hingol river (dry bed)", phase: 2, w: 40, pts: [[-6500, 1800], [-6000, 3000], [-5900, 4500]] }
  ],
  roads: [
    { n: "Motorway (M-9 / M-2 style)", kind: "motorway", phase: 1, pts: [[5400, -3500], [8420, -3300], [8870, -2600], [8870, -6100], [7750, -6750]] },
    { n: "Lahore branch", kind: "motorway", phase: 1, pts: [[8870, -1400], [10300, -700], [11520, -700]] },
    { n: "Karakoram Highway", kind: "highway", phase: 2, pts: [[7750, -6750], [7600, -7900], [7600, -8800], [8300, -9500], [8600, -10000], [9300, -10700], [10400, -11300]] },
    { n: "Neelum valley road", kind: "highway", phase: 2, pts: [[8870, -6100], [9600, -6700], [10500, -7300], [11600, -8100]] },
    { n: "Makran Coastal Highway", kind: "highway", phase: 2, pts: [[-3880, 2900], [-4600, 3600], [-5600, 3900], [-6900, 3700]] },
    { n: "Delta causeway", kind: "highway", phase: 2, pts: [[8420, 1800], [9320, 2200]] }
  ],
  // sources referenced by places (src: index)
  sources: [
    { t: "Walled City of Lahore (Wikipedia); Badshahi Masjid (Lahore district govt)", u: "https://en.wikipedia.org/wiki/Walled_City_of_Lahore" },
    { t: "List of tourist attractions in Islamabad (Wikiwand)", u: "https://wikiwand.com/en/articles/List_of_tourist_attractions_in_Islamabad" },
    { t: "Northern Pakistan natural wonders (National Geographic)", u: "https://www.nationalgeographic.com/travel/article/beautiful-natural-wonders" },
    { t: "Tourism in Balochistan (Wikipedia)", u: "https://wikipedia.com/wiki/Tourism_in_Balochistan,_Pakistan" },
    { t: "Hussaini Suspension Bridge; Reconstruction of the Karakoram Highway (Wikipedia)", u: "https://en.wikipedia.org/wiki/Hussaini_Suspension_Bridge" },
    { t: "Kalma Underpass, Lahore (Wikipedia); Kalma Chowk flyover opens (Dawn)", u: "https://dawn.com/news/651862/kalma-chowk-flyover-opens" },
    { t: "Zero Point Interchange (Wikipedia)", u: "https://en.wikipedia.org/wiki/Zero_Point_Interchange" },
    { t: "Orange Line, Lahore Metro (Wikipedia)", u: "https://EN.wikipedia.com/wiki/Orange_Line_(Lahore_Metro)" },
    { t: "Flyovers and Underpasses in Karachi (Urban Resource Centre)", u: "https://urckarachi.org/flyovers-and-underpasses-in-karachi/" },
    { t: "GTA maps ranked by size (Sportskeeda)", u: "https://sportskeeda.com/esports/gta-ranking-maps-order-size" }
  ],
  gta: [["GTA III", 8.1], ["Vice City", 9.1], ["GTA IV", 16.1], ["San Andreas", 38.2], ["GTA V", 75.8], ["GTA VI (fan est.)", 125]]
};
