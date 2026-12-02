# Tower re-texture with ChatGPT

Templates: `assets/staging/towers/templates/` (12 images: 3 towers x front / right / back / left).
They are straight-on (orthographic) pictures of your models with flat colour, so every pixel matches a spot on the
building. When you send back images in **exactly the same framing**, I project them onto the models.

Send them back as `<same name>_new.png`, for example `TW_Icon_front_new.png`, into `assets/staging/towers/user/`.

## How to ask ChatGPT (one image per message)

1. Attach one template.
2. Paste the shared prompt, then the line for that tower.

**Shared prompt (paste every time):**

> Re-render this exact image as a sharp, photorealistic architectural elevation photo. Keep the building's outline,
> size and position pixel-for-pixel identical: same edges, same floor count, same width, nothing moved, cropped,
> rotated or added outside the outline. Straight-on orthographic view, no perspective, no tilt. Keep the pure white
> background. Even soft daylight from the front, no hard shadows, no sky reflections, no lens effects. Crisp floor
> slabs, window frames and glass panels with real detail, slightly dusty, as in Karachi. Same image size.
> No people, no text, no logos, no watermark.

| Tower | Add this line |
|---|---|
| TW_Icon (4 images) | Main tower: dark blue-green reflective glass curtain wall with thin silver mullions every 1.5 m and a light grey band at every floor; shorter tower: same glass with a beige stone frame; podium: beige stone and glass. |
| TW_Emaar (4 images) | Modern white seafront apartment towers: white concrete balconies with glass railings on every floor, pale grey glass behind, white roof crowns, a podium with planters along the top. |
| TW_Parsa (4 images) | Modern residential tower: white and light-grey concrete frame, blue-tinted glass, glass balcony railings on every floor, dark grey vertical fins, a two-storey black and glass entrance podium with planters. |

## Notes

- If ChatGPT changes the shape or moves the building, ask again with "do not move or resize anything".
  If a picture does not match the outline, I cannot use it.
- Do the front and right first. I mirror to cover the back and left if you prefer to save time.
- "Bahria Hotel Tower.glb" is another version of the same Bahria Icon complex, so I used only the Icon model.
  Tell me if it was meant to be a different building and where it stands.
