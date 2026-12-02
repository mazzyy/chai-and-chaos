# Texture prompts for 27th Street, DHA (ChatGPT)

Save every image as PNG with the file name shown, in `assets/staging/hero/user/clifton/`.
I crop, colour-match, remove the seams and make the depth (normal) maps, so small mistakes are fine.
One image per request. Rules for every image: **straight-on, no perspective, no people, no real brands, no readable text.**

---

## A. Wall surfaces (seamless)

**Paste this first, once:**

> Make photorealistic seamless tileable PBR wall textures for a game, 1:1, highest resolution. Each shows about 4 x 4 metres of
> flat outdoor wall of a modern villa in DHA, Karachi (hot, dusty, salty sea air). Perfectly straight-on, flat overcast light
> with no shadows and no bright side, even brightness across the whole image, sharp fine detail, pattern continues across all
> four edges. Only the wall surface: no windows, doors, pipes, wires, text, posters, plants or people.

| File | Prompt |
|---|---|
| `cl_plaster_white.png` | Clean white exterior cement plaster with fine sand-float texture, very faint grey dust in the pores and a few hairline cracks. Fresh paint, a little dulled by sea air. |
| `cl_plaster_cream_old.png` | 1980s cream painted plaster, 30 years old: chalky faded paint, black-green algae streaks running down from the top edge, patchy repairs in slightly different cream, a damp darker band along the bottom 20 cm. |
| `cl_paint_grey.png` | Modern mid-grey textured exterior paint (rough "spray" texture, like fine orange peel), even colour, faint dust, very slight weathering. |

## B. Pattern textures (exact counts matter: I cut them at the joints)

| File | Prompt |
|---|---|
| `cl_stone_slab.png` | Exactly 3 x 3 large rectangular beige limestone cladding panels ("Spanish slab"), each panel the same size, thin straight 4 mm dark joints, light natural veining, a little dust in the joints. Straight-on, flat light, the joints run exactly to the edges of the image, square 1:1. |
| `cl_wood_cladding.png` | Exactly 12 vertical wood-look composite cladding strips (WPC), warm medium brown with soft grain, each strip the same width with a 1 cm dark shadow gap between them. Straight-on, flat light, strips run top to bottom of the image, square 1:1. |
| `cl_jaali.png` | Exactly 4 x 4 cream concrete breeze blocks (decorative screen blocks with a cut-out flower or circle pattern), dark shadow behind the holes, old painted surface with slight dirt. Straight-on, flat light, blocks fill the image edge to edge, square 1:1. |

## C. Ground

| File | Prompt |
|---|---|
| `cl_verge.png` | Seamless tileable top-down photo of a sandy roadside verge in Karachi: compacted light brown sand and dust, tyre marks, small stones, a few dry leaves and a bottle cap, flat even light, no shadows, 1:1, about 3 x 3 metres. |

## D. Plants (transparent background)

| File | Prompt |
|---|---|
| `cl_bougainvillea.png` | Two separate sprays of magenta bougainvillea (papery flowers and small green leaves), each spray filling one half of the image (left half and right half), photographed flat against nothing, **transparent background**, soft even light, no shadow, 2:1 wide image. |
| `cl_conocarpus.png` | Two separate sprays of conocarpus (dense small narrow dark-green leaves on thin twigs), each spray filling one half of the image (left half and right half), **transparent background**, soft even light, no shadow, 2:1 wide image. |

## E. Gate reference (shape guide, not a texture)

| File | Prompt |
|---|---|
| `cl_gate_refs.png` | A reference sheet with two straight-on front views side by side, on a plain white background: left, a modern 5 m wide black steel sliding gate with horizontal wood-look slats and a small pedestrian door; right, an 1980s Karachi ornamental painted iron gate with vertical bars, circles and an arched top, slightly rusty. Product-catalogue style, no house behind, no text. |

---

If ChatGPT gives a 3D-looking or angled image, reply: *"Make it perfectly straight-on and flat, like a scanned texture, no
perspective."* If it adds text or logos, reply: *"Same image, but remove all text and logos."*
