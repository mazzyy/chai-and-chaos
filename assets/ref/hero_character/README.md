# Hero character references

Prompts 56–66 in `docs/ai-prompts.md`. `views/` has every sheet split into single views
(`front`, `side`, `back`, `three-quarter`; faces: `front`, `profile`) for Blender reference planes.

**Chosen face: C** (moustache, wavy black hair). All turnarounds use him. The **turnaround version of
the hair** (shorter, curlier) is the one we use, not the longer hair in `hero-face-C.png`.

| File | Status |
|---|---|
| hero-face-A / B / C.png | done (C chosen) |
| hero-turnaround-base-body.png | done: vest and boxers, **the body reference for MetaHuman** |
| hero-turnaround-kameez.png | done: default outfit |
| hero-turnaround-street.png | done: T-shirt and jeans |
| hero-turnaround-waistcoat.png | done |
| hero-turnaround-winter.png | done: shawl |
| hero-turnaround-shirt-chinos.png | done (extra) |
| hero-turnaround-jacket.png | done (extra) |
| hero-turnaround-sindhi.png | done (extra): navy kameez, ajrak and Sindhi topi |
| hero-details.png (Prompt 63) | done: collar, sleeve, slit, cuff, chappal top and side (tiles in `views/hero-detail-*`) |
| hero-kameez-fabric.png (Prompt 64) | needed: cloth texture |
| hero-ajrak-texture.png (Prompt 67) | needed for the Sindhi outfit |
| hero-sindhi-topi.png (Prompt 68) | needed for the Sindhi outfit |
| hero-rotation.gif (Prompt 65) | optional |
| hero-mood-burns-road.png (Prompt 66) | optional |

Notes from review (3 Dec 2026):
- The face and build match across all 8 sheets. The body is lean with narrow shoulders and is about 175 cm. That is right.
- **Chappal:** use `views/hero-detail-chappal-top.png` / `-side.png` as the model reference: wide crossed straps, buckled heel strap, thick stitched sole. The sandals in the turnaround sheets are thinner and less accurate.
- **Sindhi outfit:** a real Sindhi topi has an **arch cut out at the front** over the forehead. The cap in the sheet is a plain round one, so Prompt 68 gets the real shape. The ajrak shawl needs a flat print texture (Prompt 67).
- The "three-quarter" views are closer to 30° than 45°. That is fine for reference.
- The sheets are 1536×1024, so each figure is about 1000 px tall. That is enough to judge the body and clothes. Face detail comes from `hero-face-C.png`.
