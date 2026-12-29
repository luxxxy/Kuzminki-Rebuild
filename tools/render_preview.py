"""Orthographic preview of generated district mesh using Blender."""
import bpy, math
from mathutils import Vector
from pathlib import Path
p=Path("generated").resolve()
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(p/"district.obj"))
objs=list(bpy.context.selected_objects)
for m in bpy.data.materials:
    name=m.name.split(".")[0]
    if name not in ("wall","roof","walk","asphalt"):continue
    m.use_nodes=True
    nodes=m.node_tree.nodes;links=m.node_tree.links
    bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    for suffix,socket in [("basecolor","Base Color"),("roughness","Roughness"),("normal","Normal")]:
        tex=nodes.new("ShaderNodeTexImage");tex.image=bpy.data.images.load(str(p/"textures"/f"{name}_{suffix}.png"),check_existing=True)
        if suffix!="basecolor":tex.image.colorspace_settings.name="Non-Color"
        if suffix=="normal":
            normal=nodes.new("ShaderNodeNormalMap");links.new(tex.outputs["Color"],normal.inputs["Color"]);links.new(normal.outputs["Normal"],bs.inputs[socket])
        else:links.new(tex.outputs["Color"],bs.inputs[socket])
bpy.ops.wm.obj_import(filepath=str(p/"terrain.obj"))
for o in bpy.context.selected_objects:
    m=bpy.data.materials.new("Ground");m.diffuse_color=(.22,.30,.15,1);o.data.materials.clear();o.data.materials.append(m)
points=[o.matrix_world@Vector(v) for o in objs for v in o.bound_box]
lo=Vector(tuple(min(v[i] for v in points) for i in range(3)));hi=Vector(tuple(max(v[i] for v in points) for i in range(3)))
center=(lo+hi)/2;span=max(hi.x-lo.x,hi.y-lo.y)
bpy.ops.object.camera_add(location=center+Vector((span*.7,-span*.9,span*1.1)))
cam=bpy.context.object;cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=span*1.6
scene=bpy.context.scene;scene.camera=cam
bpy.ops.object.light_add(type="SUN",location=(0,0,500));bpy.context.object.rotation_euler=(.5,-.4,-.5);bpy.context.object.data.energy=3
scene.world.color=(.35,.35,.35)
scene.render.engine="CYCLES";scene.cycles.samples=16
scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.filepath=str(p/"preview.png")
bpy.ops.render.render(write_still=True)
