# Small props for Clifton / DHA (ChatGPT image -> local TRELLIS -> game)

Make each image in ChatGPT, save it as PNG with the file name shown into `assets/ref/props/`, then tell me. I cut out the
background and run them through TRELLIS on the Mac one at a time (about 15-20 minutes each):
`nohup tools/props/queue_clifton.sh > data/trellis-clifton.log 2>&1 &`.
Nothing goes into the game before you have seen the preview.

**Paste this first, once:**
> I need product photos for 3D scanning. For each message make ONE photorealistic square image (1:1) of the single object
> I describe, as found in Karachi, Pakistan. One object only, centred, whole object in frame with a small margin, plain
> light-grey studio background, soft even light, 3/4 view from slightly above (front and one side visible), sharp detail,
> real materials with light everyday wear. No people, no text, no logos, no brand names, no watermark.

| File | Prompt |
|---|---|
| `cl-generator.png` | A portable diesel generator about 1.5 m long in a grey powder-coated steel soundproof box with louvre vents, a small control panel door and a black exhaust pipe, standing on two wooden blocks. |
| `cl-gas-riser.png` | A yellow painted steel gas pipe coming out of the ground, bending into a small grey metal gas meter box with a glass window, as fixed to the outside of a house wall (show only the pipe and box). |
| `cl-planter.png` | A large square grey cement planter about 70 cm high with a small areca palm growing in it, a little dirt on the sides. |
| `cl-dustbin.png` | A green plastic municipal wheelie bin with a closed lid, slightly faded and scuffed. |
| `cl-barrier.png` | A movable steel road barrier about 2.5 m long on two small feet, painted in red and white stripes, slightly rusty. |
| `cl-water-cooler.png` | A stainless-steel public drinking water cooler on a small steel stand, two push taps and a steel cup on a chain. |
| `cl-street-sign.png` | A blue metal street-name sign with a blank white border (no letters) on a grey steel pole, about 2.5 m tall. |
| `cl-bench.png` | A grey precast concrete park bench with a slatted wooden seat, slightly weathered. |
| `cl-ac-split.png` | A modern white split air-conditioner outdoor unit with a round fan grille, on two steel wall brackets, copper pipes coming out of the side. |
| `cl-kiosk.png` | A small square roadside snack kiosk (about 1.5 x 1.5 m) made of painted green steel sheet with a hinged front counter flap open, empty shelves inside. |
| `cl-water-tank.png` | A typical Karachi rooftop plastic water tank (about 1000 litres): black or blue ribbed plastic with horizontal ridges, a round screw lid on top, an inlet pipe and a small overflow pipe, slightly dusty and sun-faded, standing on a low brick-and-cement stand. |
