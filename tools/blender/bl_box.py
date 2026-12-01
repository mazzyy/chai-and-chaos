import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,out=a[0],a[1]
W,D,H=float(a[2]),float(a[3]),float(a[4]); floors=float(a[5]); glass=a[6]=="glass"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1)
ob=bpy.context.active_object; ob.scale=(W/2,D/2,H/2); ob.location=(0,0,H/2)
bpy.ops.object.transform_apply(scale=True, location=True)
bpy.ops.mesh.primitive_cube_add(size=1); r=bpy.context.active_object
r.scale=(W/2*1.03,D/2*1.03,H*0.012); r.location=(0,0,H); bpy.ops.object.transform_apply(scale=True,location=True)
r.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active=ob; bpy.ops.object.join()
# cube-UV
cube=H/floors
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.cube_project(cube_size=cube)
# facade on walls (slot 0), concrete roof on horizontal faces (slot 1)
facade=bpy.data.materials.new("facade"); facade.use_nodes=True; nt=facade.node_tree
b=nt.nodes.get("Principled BSDF"); ti=nt.nodes.new("ShaderNodeTexImage")
ti.image=bpy.data.images.load(tex); ti.extension='REPEAT'
nt.links.new(ti.outputs["Color"], b.inputs["Base Color"])
b.inputs["Roughness"].default_value=0.1 if glass else 0.8
if glass: b.inputs["Metallic"].default_value=0.2
roof=bpy.data.materials.new("roof"); roof.use_nodes=True
rb=roof.node_tree.nodes.get("Principled BSDF"); rb.inputs["Base Color"].default_value=(0.22,0.22,0.23,1); rb.inputs["Roughness"].default_value=0.95
ob.data.materials.append(facade); ob.data.materials.append(roof)
me=ob.data; bm=bmesh.from_edit_mesh(me)
for f in bm.faces: f.material_index = 1 if abs(f.normal.z)>0.7 else 0
bmesh.update_edit_mesh(me); bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.file.pack_all(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# upright preview
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=380; sc.render.resolution_y=560
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=0.5
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3; bpy.context.object.rotation_euler=(0.9,0.1,0.7)
ctr=mathutils.Vector((0,0,H*0.5)); 
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=45
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=mathutils.Vector((W*1.7,-max(W,D)*2.2,H*0.42)); cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True)
print("BOX OK")
