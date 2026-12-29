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
    if name.startswith("window") or name=="shop_glass":
        m.use_nodes=True
        bs=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        bs.inputs["Roughness"].default_value=.22
        bs.inputs["IOR"].default_value=1.46
    if name.startswith("wall") and name!="wall":
        m.use_nodes=True
        nodes=m.node_tree.nodes;links=m.node_tree.links
        bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
        tex=nodes.new("ShaderNodeTexImage");tex.image=bpy.data.images.load(str(p/"textures"/"wall_normal.png"),check_existing=True);tex.image.colorspace_settings.name="Non-Color"
        normal=nodes.new("ShaderNodeNormalMap");normal.inputs["Strength"].default_value=.45;links.new(tex.outputs["Color"],normal.inputs["Color"]);links.new(normal.outputs["Normal"],bs.inputs["Normal"])
    if name not in ("wall","roof","walk","asphalt"):continue
    m.use_nodes=True
    nodes=m.node_tree.nodes;links=m.node_tree.links
    bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    for suffix,socket in [("basecolor","Base Color"),("roughness","Roughness"),("normal","Normal")]:
        tex=nodes.new("ShaderNodeTexImage");tex.image=bpy.data.images.load(str(p/"textures"/f"{name}_{suffix}.png"),check_existing=True)
        if suffix!="basecolor":tex.image.colorspace_settings.name="Non-Color"
        if suffix=="normal":
            normal=nodes.new("ShaderNodeNormalMap");normal.inputs["Strength"].default_value=.65;links.new(tex.outputs["Color"],normal.inputs["Color"]);links.new(normal.outputs["Normal"],bs.inputs[socket])
        else:links.new(tex.outputs["Color"],bs.inputs[socket])
bpy.ops.wm.obj_import(filepath=str(p/"terrain.obj"))
for o in bpy.context.selected_objects:
    m=bpy.data.materials.new("Ground");m.diffuse_color=(.13,.19,.075,1);m.use_nodes=True;next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED").inputs["Base Color"].default_value=(.22,.30,.15,1);o.data.materials.clear();o.data.materials.append(m)
points=[o.matrix_world@Vector(v) for o in objs for v in o.bound_box]
lo=Vector(tuple(min(v[i] for v in points) for i in range(3)));hi=Vector(tuple(max(v[i] for v in points) for i in range(3)))
center=(lo+hi)/2;span=max(hi.x-lo.x,hi.y-lo.y)
bpy.ops.object.camera_add(location=center+Vector((span*.7,-span*.9,span*1.1)))
cam=bpy.context.object;cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=span*1.6;cam.data.clip_start=0.1;cam.data.clip_end=max(10000,span*10)
assert span>0 and all(math.isfinite(v) for v in (*lo,*hi))
print("BOUNDS",tuple(lo),tuple(hi),"CAMERA",tuple(cam.location),"CLIP",cam.data.clip_end,flush=True)
scene=bpy.context.scene;scene.camera=cam
bpy.ops.object.light_add(type="SUN",location=(0,0,500));bpy.context.object.rotation_euler=(.5,-.4,-.5);bpy.context.object.data.energy=3
scene.world.use_nodes=True
bg=scene.world.node_tree.nodes.get("Background");sky=scene.world.node_tree.nodes.new("ShaderNodeTexSky")
sky.sky_type="MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in sky.bl_rna.properties["sky_type"].enum_items.keys() else "NISHITA";sky.sun_elevation=math.radians(38);sky.sun_rotation=math.radians(145);sky.sun_disc=False
scene.world.node_tree.links.new(sky.outputs["Color"],bg.inputs["Color"]);bg.inputs["Strength"].default_value=.55
scene.view_settings.view_transform="AgX"
for light in bpy.data.lights:
    if light.type=="SUN":light.energy=2.2;light.angle=math.radians(.53)
for obj in bpy.data.objects:
    if obj.type=="LIGHT" and obj.data.type=="SUN":
        az,el=math.radians(145),math.radians(38)
        direction=Vector((math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el)))
        obj.rotation_euler=(-direction).to_track_quat("-Z","Y").to_euler()
scene.cycles.use_denoising=True
scene.render.engine="CYCLES";scene.cycles.samples=32
scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.filepath=str(p/"preview.png")
bpy.ops.render.render(write_still=True)

# Reject empty or nearly uniform output.
import json, statistics
from array import array
im=bpy.data.images.load(str(p/"preview.png"),check_existing=False)
a=array("f",[0])*len(im.pixels);im.pixels.foreach_get(a)
spread=max(statistics.pstdev(a[c::64]) for c in range(3));report={"rgb_std":spread,"bounds_min":list(lo),"bounds_max":list(hi),"camera":list(cam.location),"clip_end":cam.data.clip_end,"mesh_objects":len(objs)}
(p/"preview-report.json").write_text(json.dumps(report,indent=2));print(report,flush=True)
assert spread>0.015,"Blank or nearly uniform render"

driver=p/"driver.json"
if driver.exists():
    d=json.loads(driver.read_text())
    cam.location=Vector(d["position"])
    cam.rotation_euler=(Vector(d["target"])-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="PERSP";cam.data.lens=28;cam.data.clip_start=.05;cam.data.clip_end=3000
    scene.render.resolution_x=1600;scene.render.resolution_y=900
    scene.cycles.samples=96
    scene.cycles.max_bounces=8
    scene.render.filepath=str(p/"driver-preview.png")
    bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(str(p/"driver-preview.png"),check_existing=False)
    a=array("f",[0])*len(im.pixels);im.pixels.foreach_get(a)
    spread=max(statistics.pstdev(a[c::64]) for c in range(3))
    (p/"driver-report.json").write_text(json.dumps({"rgb_std":spread,**d},indent=2))
    assert spread>.015,"Blank driver render"
else:
    raise RuntimeError("No suitable driver road")

# Individual address views, using the same real-world coordinate system as the district.
views=json.loads((p/"address-views.json").read_text())
(p/"addresses").mkdir(exist_ok=True)
results=[]
for v in views:
    x,y,z=v["center"];h=v["height"];span=v["span"]
    target=Vector((x,y,z+h*.48))
    cam.location=target+Vector((span*.85,-span*1.25,span*.38))
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=span*1.85;cam.data.clip_start=.05;cam.data.clip_end=10000
    scene.render.resolution_x=1200;scene.render.resolution_y=1000;scene.cycles.samples=32
    path=p/"addresses"/(str(v["id"])+".png");scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(str(path),check_existing=False)
    a=array("f",[0])*len(im.pixels);im.pixels.foreach_get(a)
    spread=max(statistics.pstdev(a[c::64]) for c in range(3))
    bpy.data.images.remove(im)
    results.append({**v,"file":str(path.relative_to(p)),"rgb_std":spread})
    assert spread>.015,"Blank address render"
(p/"address-render-report.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
