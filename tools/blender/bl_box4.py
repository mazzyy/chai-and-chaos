import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,out=a[0],a[1]
W,D,H=float(a[2]),float(a[3]),float(a[4]); floors=float(a[5]); glass=a[6]=="glass"
fh=H/floors; gh=fh*1.5
bpy.ops.wm.read_factory_settings(use_empty=True)
def addbox(w,d,h,loc):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.active_object
    o.scale=(w/2,d/2,h/2); o.location=loc; bpy.ops.object.transform_apply(scale=True,location=True); return o
def img_mat(n,p,r,m):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; nt=mat.node_tree; b=nt.nodes.get("Principled BSDF")
    ti=nt.nodes.new("ShaderNodeTexImage"); ti.image=bpy.data.images.load(p); ti.extension='REPEAT'
    nt.links.new(ti.outputs["Color"],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
def col_mat(n,c,r,m=0.0):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; b=mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
ob=addbox(W,D,H,(0,0,H/2))
ob.data.materials.append(img_mat("facade",tex,0.1 if glass else 0.8,0.2 if glass else 0.0)) #0
ob.data.materials.append(col_mat("lobby",(0.03,0.05,0.08),0.05,0.4)) #1 dark glass lobby
ob.data.materials.append(col_mat("roof",(0.22,0.22,0.23),0.95)) #2
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.bisect(plane_co=(0,0,gh), plane_no=(0,0,1))
bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=fh)
me=ob.data; bm=bmesh.from_edit_mesh(me)
for f in bm.faces:
    c=f.calc_center_median(); f.material_index = 2 if abs(f.normal.z)>0.7 else (1 if c.z<gh else 0)
bmesh.update_edit_mesh(me); bpy.ops.object.mode_set(mode='OBJECT')
# canopy slab over the front (-Y) entrance + door
glassmat=col_mat("doorglass",(0.02,0.03,0.05),0.05,0.5); canmat=col_mat("canopy",(0.13,0.13,0.14),0.6)
canopy=addbox(W*0.5, D*0.18, H*0.008, (0,-D/2-D*0.08, gh*0.82)); canopy.data.materials.append(canmat)
door=addbox(W*0.34, D*0.04, gh*0.7, (0,-D/2+0.01, gh*0.35)); door.data.materials.append(glassmat)
bpy.ops.object.select_all(action='DESELECT')
for o in (ob,canopy,door): o.select_set(True)
bpy.context.view_layer.objects.active=ob; bpy.ops.object.join()
bpy.ops.file.pack_all(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# close base view to show the entrance
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=460; sc.render.resolution_y=420
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bgn=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bgn.inputs[0]); bgn.inputs[1].default_value=0.6
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3.5; bpy.context.object.rotation_euler=(0.9,0.2,0.5)
tgt=mathutils.Vector((0,-D/2,gh*0.6))
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=40
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=mathutils.Vector((W*0.9,-D*2.2,gh*1.4)); cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_base.png"); bpy.ops.render.render(write_still=True); print("BOX4 OK")
