import bpy, sys, mathutils, glob, os
d=sys.argv[sys.argv.index("--")+1:]; indir,outdir=d[0],d[1]
for glb in sorted(glob.glob(indir+"/*.glb")):
    if glb.endswith(".bak"): continue
    oid=os.path.splitext(os.path.basename(glb))[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try: bpy.ops.import_scene.gltf(filepath=glb)
    except Exception as e: print("ERR",oid,e); continue
    ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
    if not ms: continue
    mn=mathutils.Vector((1e9,)*3); mx=-mn
    for o in ms:
        for c in o.bound_box:
            w=o.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
    ctr=(mn+mx)/2; R=max(mx-mn)
    sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'
    sc.render.resolution_x=360; sc.render.resolution_y=360; sc.render.film_transparent=True
    w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[1].default_value=1.3
    bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3.5
    cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=R*1.2
    cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
    dv=mathutils.Vector((0.75,0.75,0.35)).normalized(); cam.location=ctr+dv*R*2.2
    cam.rotation_euler=(ctr-cam.location).normalized().to_track_quat('-Z','Z').to_euler()
    sc.render.filepath=f"{outdir}/{oid}.png"; bpy.ops.render.render(write_still=True)
    print("REND",oid)
print("GALLERY DONE")
