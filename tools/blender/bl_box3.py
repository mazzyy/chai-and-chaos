import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,lobby,out=a[0],a[1],a[2]
W,D,H=float(a[3]),float(a[4]),float(a[5]); floors=float(a[6]); glass=a[7]=="glass"
fh=H/floors; gh=fh*1.6
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1); ob=bpy.context.active_object
ob.scale=(W/2,D/2,H/2); ob.location=(0,0,H/2); bpy.ops.object.transform_apply(scale=True,location=True)
def img_mat(n,p,r,m):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; nt=mat.node_tree; b=nt.nodes.get("Principled BSDF")
    ti=nt.nodes.new("ShaderNodeTexImage"); ti.image=bpy.data.images.load(p); ti.extension='REPEAT'
    nt.links.new(ti.outputs["Color"],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
def col_mat(n,c,r,m=0.0):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; b=mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
ob.data.materials.append(img_mat("facade",tex,0.1 if glass else 0.8,0.2 if glass else 0.0))  #0
ob.data.materials.append(col_mat("lobby",(0.46,0.45,0.43),0.9,0.0))  #1 solid concrete plinth
ob.data.materials.append(col_mat("roof",(0.22,0.22,0.23),0.95))  #2
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.bisect(plane_co=(0,0,gh), plane_no=(0,0,1))
bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=fh)
me=ob.data; bm=bmesh.from_edit_mesh(me)
for f in bm.faces:
    c=f.calc_center_median()
    f.material_index = 2 if abs(f.normal.z)>0.7 else (1 if c.z<gh else 0)
bmesh.update_edit_mesh(me); bpy.ops.object.mode_set(mode='OBJECT')
# lobby band tiles finer: scale its UVs - handled by cube_project fh already (fine enough)
bpy.ops.file.pack_all(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=360; sc.render.resolution_y=640
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=0.5
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3; bpy.context.object.rotation_euler=(0.95,0.1,0.7)
ctr=mathutils.Vector((0,0,H/2)); R=max(W,D,H)
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=45
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=mathutils.Vector((W*1.2,-D*2.6,gh*1.3))
cam.rotation_euler=(mathutils.Vector((0,0,gh*0.7))-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True); print("BOX3 OK")
