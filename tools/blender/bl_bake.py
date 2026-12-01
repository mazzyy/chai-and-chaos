import bpy, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; glb,img,out=a[0],a[1],a[2]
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
ctr=(mn+mx)/2; dim=mx-mn
iw,ih=bpy.data.images.load(img).size
# ortho camera at +Y looking toward -Y, up=+Z -> projects reference onto the front facade
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'
cd.ortho_scale=max(dim.x, dim.z*iw/ih)*1.02
cam=bpy.data.objects.new("c",cd); bpy.context.scene.collection.objects.link(cam)
cam.location=ctr+mathutils.Vector((0,dim.y+max(dim)*2,0))
cam.rotation_euler=mathutils.Vector((0,-1,0)).to_track_quat('-Z','Z').to_euler()
bpy.context.scene.camera=cam
# UV layer via camera projection
uv=ob.data.uv_layers.new(name="proj"); ob.data.uv_layers.active=uv
m=ob.modifiers.new("UVP",'UV_PROJECT'); m.uv_layer="proj"; m.projector_count=1
m.projectors[0].object=cam; m.aspect_x=iw; m.aspect_y=ih
bpy.ops.object.modifier_apply(modifier=m.name)
# material: reference image -> base color
mat=bpy.data.materials.new("baked"); mat.use_nodes=True; nt=mat.node_tree
bsdf=nt.nodes.get("Principled BSDF"); tex=nt.nodes.new("ShaderNodeTexImage")
tex.image=bpy.data.images.load(img)
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value=0.9
ob.data.materials.clear(); ob.data.materials.append(mat)
bpy.ops.file.pack_all()
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
print("BAKED", out)
