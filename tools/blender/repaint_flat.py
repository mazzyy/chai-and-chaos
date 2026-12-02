"""Replace a TRELLIS model's noisy colours with one clean material colour, keeping its large-scale shading.
blender -b -P repaint_flat.py -- <in.glb> <out.glb> <r,g,b 0..255> [blur px]"""
import bpy, sys
import numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
src, out, rgb = a[0], a[1], np.array([float(x) for x in a[2].split(",")]) / 255
blur = int(a[3]) if len(a) > 3 else 12
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
img = next(i for i in bpy.data.images if i.size[0] > 0)
w, h = img.size
p = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(p); p = p.reshape(h, w, 4)
L = p[..., :3] @ np.array([.3, .59, .11])
k = np.ones(blur) / blur                                    # separable box blur (twice) of the brightness = shading only
for _ in range(2):
    L = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, L)
    L = np.apply_along_axis(lambda c: np.convolve(c, k, "same"), 0, L)
s = np.clip(.72 + .55 * (L - L.mean()) / (L.std() + 1e-6) * .35, .45, 1.1)
srgb = rgb ** 2.2
fine = np.random.default_rng(3).normal(0, .025, (h, w))     # a little stone grain
p[..., :3] = np.clip(srgb[None, None, :] * (s + fine)[..., None], 0, 1)
img.pixels.foreach_set(p.ravel()); img.pack()
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="JPEG", export_image_quality=92)
print("REPAINT done", w, h)
