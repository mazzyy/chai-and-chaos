import bpy, sys, mathutils
argv=sys.argv[sys.argv.index("--")+1:]; glb,out=argv[0],argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
mn=mathutils.Vector((1e9,)*3); mx=-mn
for o in objs:
    for c in o.bound_box:
        w=o.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
ctr=(mn+mx)/2; dim=mx-mn; R=max(dim)
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'
sc.render.resolution_x=360; sc.render.resolution_y=360; sc.render.film_transparent=True
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=R*1.1
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
for name,d in {"front+Y":(0,1,0),"back-Y":(0,-1,0)}.items():
    dv=mathutils.Vector(d); cam.location=ctr+dv*R*2
    cam.rotation_euler=(ctr-cam.location).normalized().to_track_quat('-Z','Z').to_euler()
    sc.render.filepath=out.replace(".png","_%s.png"%name); bpy.ops.render.render(write_still=True)
print("DONE")
