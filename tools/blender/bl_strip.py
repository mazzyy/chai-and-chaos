import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,out=a[0],a[1]
W,D,H=float(a[2]),float(a[3]),float(a[4]); utiles=float(a[5]); glass=a[6]=="glass"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1); ob=bpy.context.active_object
ob.scale=(W,D,H); ob.location=(0,0,H/2); bpy.ops.object.transform_apply(scale=True,location=True)
def img_mat(n,p,r,m):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; nt=mat.node_tree; b=nt.nodes.get("Principled BSDF")
    ti=nt.nodes.new("ShaderNodeTexImage"); ti.image=bpy.data.images.load(p); ti.extension='EXTEND'
    nt.links.new(ti.outputs["Color"],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
def col_mat(n,c,r):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; b=mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=r; return mat
ob.data.materials.append(img_mat("facade",tex,0.25 if glass else 0.85,0.1 if glass else 0.0))
ob.data.materials.append(col_mat("roof",(0.22,0.22,0.23),0.95))
me=ob.data
xs=[v.co.x for v in me.vertices]; ys=[v.co.y for v in me.vertices]; zs=[v.co.z for v in me.vertices]
x0,x1,y0,y1,z0,z1=min(xs),max(xs),min(ys),max(ys),min(zs),max(zs)
bpy.ops.object.mode_set(mode='EDIT'); bm=bmesh.from_edit_mesh(me); uv=bm.loops.layers.uv.verify()
for f in bm.faces:
    n=f.normal
    if abs(n.z)>0.7:
        f.material_index=1
        for l in f.loops: l[uv].uv=(0,0)
        continue
    f.material_index=0
    useX = abs(n.y)>abs(n.x)
    for l in f.loops:
        v=l.vert.co
        u = ((v.x-x0)/(x1-x0) if useX else (v.y-y0)/(y1-y0))*utiles
        vv = (v.z-z0)/(z1-z0)
        l[uv].uv=(u, vv)
bmesh.update_edit_mesh(me); bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.file.pack_all(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# straight front render
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=300; sc.render.resolution_y=680
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes["Background"].inputs[1].default_value=1.0
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=2.5; bpy.context.object.rotation_euler=(0.9,0,0.3)
ctr=mathutils.Vector(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=(z1-z0)*1.08
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=ctr+mathutils.Vector((0,-(y1-y0)*5-H,0)); cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_front.png"); bpy.ops.render.render(write_still=True); print("STRIP OK")
