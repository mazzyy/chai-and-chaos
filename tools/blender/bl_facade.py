import bpy, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; glb,tex,out,repeats,glass=a[0],a[1],a[2],float(a[3]),a[4]=="glass"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active=ms[0]
if len(ms)>1: bpy.ops.object.join()
ob=bpy.context.view_layer.objects.active
mn=mathutils.Vector((1e9,)*3); mx=-mn
for c in ob.bound_box:
    w=ob.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
dim=mx-mn; cube=max(dim)/repeats
# cube-project UVs so a tiled facade sits upright on every wall
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.cube_project(cube_size=cube)
bpy.ops.object.mode_set(mode='OBJECT')
mat=bpy.data.materials.new("facade"); mat.use_nodes=True; nt=mat.node_tree
bsdf=nt.nodes.get("Principled BSDF"); ti=nt.nodes.new("ShaderNodeTexImage")
img=bpy.data.images.load(tex); ti.image=img; ti.extension='REPEAT'
nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value=0.12 if glass else 0.85
if glass: bsdf.inputs["Metallic"].default_value=0.25
ob.data.materials.clear(); ob.data.materials.append(mat)
bpy.ops.file.pack_all()
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# preview with sky
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'
sc.render.resolution_x=460; sc.render.resolution_y=460
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=0.6
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3
ctr=(mn+mx)/2; R=max(dim)
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=R*1.15
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
dv=mathutils.Vector((0.55,0.9,0.12)).normalized(); cam.location=ctr+dv*R*2.2
cam.rotation_euler=(ctr-cam.location).normalized().to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True)
print("FACADE OK")
