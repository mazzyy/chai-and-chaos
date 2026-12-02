"""Re-save GLBs without EXT_meshopt_compression (Unreal's glTF importer cannot read it). Geometry and textures unchanged.
blender -b -P decompress_glb.py -- <out dir> <in.glb> [<in.glb> ...]"""
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
out = a[0]
for f in a[1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, os.path.basename(f)), export_format="GLB", export_image_format="JPEG", export_image_quality=92)
    print("DECOMP", os.path.basename(f))
