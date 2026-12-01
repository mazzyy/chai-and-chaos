import bpy, sys, mathutils, math
a=sys.argv[sys.argv.index("--")+1:]; glb,out=a[0],a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
mn=mathutils.Vector((1e9,)*3); mx=-mn
for o in ms:
    for c in o.bound_box:
        w=o.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
ctr=(mn+mx)/2; R=max((mx-mn))
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=640; sc.render.resolution_y=420
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes["Background"].inputs[1].default_value=1.2
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3.5; bpy.context.object.rotation_euler=(0.9,0.2,0.5)
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=42
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
dv=mathutils.Vector((0.8,-1.0,0.6)).normalized(); cam.location=ctr+dv*R*1.6
cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out; bpy.ops.render.render(write_still=True)
print("PREVIEW OK size=",(mx-mn))
