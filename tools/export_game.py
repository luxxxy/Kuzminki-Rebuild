import bpy, json, pathlib, math
from mathutils import Vector
from collections import defaultdict
root=pathlib.Path("generated")
out=root/"game"
out.mkdir(exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for name in ("district.obj","terrain.obj"):
    bpy.ops.wm.obj_import(filepath=str(root/name))
sources=list(bpy.context.scene.objects)
chunks=defaultdict(list)
size=128
for obj in sources:
    if obj.type!="MESH": continue
    mesh=obj.data
    mesh.calc_loop_triangles()
    for tri in mesh.loop_triangles:
        points=[obj.matrix_world @ mesh.vertices[i].co for i in tri.vertices]
        center=sum(points,Vector())/3
        key=(math.floor(center.x/size),math.floor(center.y/size))
        material=mesh.materials[tri.material_index] if tri.material_index<len(mesh.materials) else None
        uv=[tuple(mesh.uv_layers.active.data[i].uv) for i in tri.loops] if mesh.uv_layers.active else [(0,0)]*3
        chunks[key].append((points,uv,material))
for obj in sources: bpy.data.objects.remove(obj,do_unlink=True)
manifest=[]
for (x,y),faces in sorted(chunks.items()):
    verts=[]; indices=[]; uvs=[]; lookup={}; mats=[]; mids=[]
    for points,uv,mat in faces:
        ids=[]
        for p,t in zip(points,uv):
            q=(round(p.x-x*size,4),round(p.y-y*size,4),round(p.z,4))
            if q not in lookup: lookup[q]=len(verts); verts.append(q)
            ids.append(lookup[q])
        if len(set(ids))!=3: continue
        indices.append(ids); uvs.extend(uv)
        if mat not in mats: mats.append(mat)
        mids.append(mats.index(mat))
    if not indices: continue
    mesh=bpy.data.meshes.new("chunk")
    mesh.from_pydata(verts,[],indices); mesh.update()
    for mat in mats: mesh.materials.append(mat or bpy.data.materials.new("fallback"))
    layer=mesh.uv_layers.new()
    for i,uv in enumerate(uvs): layer.data[i].uv=uv
    for p,m in zip(mesh.polygons,mids): p.material_index=m
    obj=bpy.data.objects.new("chunk",mesh); bpy.context.collection.objects.link(obj)
    obj.select_set(True); bpy.context.view_layer.objects.active=obj
    name=f"{x}_{y}.glb"
    bpy.ops.export_scene.gltf(filepath=str(out/name),export_format="GLB",use_selection=True)
    assert (out/name).read_bytes()[:4]==b"glTF"
    manifest.append(dict(file=name,origin=[x*size,0,-y*size],triangles=len(indices),vertices=len(verts)))
    bpy.data.objects.remove(obj,do_unlink=True); bpy.data.meshes.remove(mesh)
assert manifest
(out/"manifest.json").write_text(json.dumps(dict(chunk_size=size,axis="glTF Y up",chunks=manifest),indent=2))
print("GAME EXPORT",len(manifest),"chunks",sum(c["triangles"] for c in manifest),"triangles")
