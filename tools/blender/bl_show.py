import bpy, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; glb,out=a[0],a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
mn=mathutils.Vector((1e9,)*3); mx=-mn
for o in ms:
    for c in o.bound_box:
        w=o.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
ctr=(mn+mx)/2; dim=mx-mn; R=max(dim)
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'
sc.render.resolution_x=420; sc.render.resolution_y=420; sc.render.film_transparent=True
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[1].default_value=1.2
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=R*1.15
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
for nm,d in {"front":(0,1,0.15),"34":(0.8,0.8,0.3)}.items():
    dv=mathutils.Vector(d).normalized(); cam.location=ctr+dv*R*2.2
    cam.rotation_euler=(ctr-cam.location).normalized().to_track_quat('-Z','Z').to_euler()
    sc.render.filepath=out.replace(".png","_%s.png"%nm); bpy.ops.render.render(write_still=True)
print("SHOWN")
