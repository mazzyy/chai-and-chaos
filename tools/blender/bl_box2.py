import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,lobby,out=a[0],a[1],a[2]
W,D,H=float(a[3]),float(a[4]),float(a[5]); floors=float(a[6]); glass=a[7]=="glass"
fh=H/floors                      # one floor height; ground lobby = 1.4 floors
gh=fh*1.6
bpy.ops.wm.read_factory_settings(use_empty=True)
def box(w,d,h,z0,name):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.active_object; o.name=name
    o.scale=(w/2,d/2,h/2); o.location=(0,0,z0+h/2); bpy.ops.object.transform_apply(scale=True,location=True); return o
def cubeuv(o,cs):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.cube_project(cube_size=cs); bpy.ops.object.mode_set(mode='OBJECT')
def img_mat(name,path,rough,metal):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes.get("Principled BSDF")
    ti=nt.nodes.new("ShaderNodeTexImage"); ti.image=bpy.data.images.load(path); ti.extension='REPEAT'
    nt.links.new(ti.outputs["Color"],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal; return m
def col_mat(name,c,rough):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=rough; return m
facade=img_mat("facade",tex,0.1 if glass else 0.8,0.2 if glass else 0.0)
lob=img_mat("lobby",lobby,0.08,0.3); roof=col_mat("roof",(0.22,0.22,0.23),0.95); can=col_mat("canopy",(0.15,0.15,0.16),0.6)
# tower (upper), base lobby, canopy over front (-Y)
tower=box(W,D,H-gh,gh,"tower"); cubeuv(tower,fh)
base=box(W*1.01,D*1.01,gh,0,"base"); cubeuv(base,gh/1.6)
canopy=box(W*0.55,D*0.35,H*0.01,gh*0.78,"canopy"); canopy.location=(0,-D/2-D*0.1,gh*0.78); bpy.ops.object.transform_apply(location=True)
# assign materials per object
for o,walls,top in ((tower,facade,roof),(base,lob,lob)):
    o.data.materials.append(walls); o.data.materials.append(top)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode='EDIT'); me=o.data; bm=bmesh.from_edit_mesh(me)
    for f in bm.faces: f.material_index = 1 if abs(f.normal.z)>0.7 else 0
    bmesh.update_edit_mesh(me); bpy.ops.object.mode_set(mode='OBJECT')
canopy.data.materials.append(can)
# join
bpy.ops.object.select_all(action='DESELECT')
for o in (tower,base,canopy): o.select_set(True)
bpy.context.view_layer.objects.active=tower; bpy.ops.object.join(); ob=tower
bpy.ops.file.pack_all(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# preview
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=380; sc.render.resolution_y=580
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=0.5
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3; bpy.context.object.rotation_euler=(0.9,0.1,0.7)
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=42
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=mathutils.Vector((W*1.4,-max(W,D)*2.4,H*0.32)); cam.rotation_euler=(mathutils.Vector((0,0,H*0.45))-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True)
print("BOX2 OK")
