"""Generate metric 3D meshes from OSM ways. Heights and widths without tags are estimates."""
import json, math, pathlib, re
from collections import Counter
from shapely.geometry import Polygon, LineString, box
from shapely.ops import triangulate, polygonize, unary_union
from shapely.geometry.polygon import orient
from pyproj import Transformer
src=pathlib.Path("data/kuzminki.osm.json")
elements=json.loads(src.read_text())["elements"]
profiles=json.loads(pathlib.Path("data/architecture-profiles.json").read_text())["buildings"]
project=Transformer.from_crs(4326,32637,always_xy=True)
origin=project.transform(37.76,55.70)
def xy(g):
    x,y=project.transform(g["lon"],g["lat"])
    return x-origin[0],y-origin[1]
def num(v,default):
    try: return float(str(v).replace(" m","").replace(",","."))
    except (ValueError,TypeError): return default
out=pathlib.Path("generated");out.mkdir(exist_ok=True)
f=(out/"district.obj").open("w");f.write("mtllib district.mtl\n")
import numpy as np

terrain=np.load(out/"terrain.npz")
xs,ys,height_grid=terrain["x"],terrain["y"],terrain["z"]
def sample_height(x,y):
    i=int(np.clip(np.searchsorted(xs,x)-1,0,len(xs)-2))
    j=int(np.clip(np.searchsorted(ys,y)-1,0,len(ys)-2))
    a=(x-xs[i])/(xs[i+1]-xs[i]); b=(y-ys[j])/(ys[j+1]-ys[j])
    return height_grid[j,i]*(1-a)*(1-b)+height_grid[j,i+1]*a*(1-b)+height_grid[j+1,i]*(1-a)*b+height_grid[j+1,i+1]*a*b
idx=0; stats=Counter(); current="wall"
address_views=[]
from functools import lru_cache
sample_height=lru_cache(maxsize=200000)(sample_height)
import random
rng=random.Random(42)
vertex_ids={}
def face(coords):
    global idx
    ids=[]
    for x,y,z in coords:
        key=(round(x,3),round(z+sample_height(x,y),3),round(-y,3))
        if key not in vertex_ids:
            vertex_ids[key]=len(vertex_ids)+1
            f.write("v %.3f %.3f %.3f\n"%key)
        ids.append(vertex_ids[key])
    x0,y0,z0=coords[0]
    dx,dy=coords[1][0]-x0,coords[1][1]-y0
    length=max(math.hypot(dx,dy),1e-6)
    for x,y,z in coords:
        u,v=(((x-x0)*dx+(y-y0)*dy)/length,z) if current.startswith("wall") else (x,y)
        f.write(f"vt {u/4:.6f} {v/4:.6f}\n")
    f.write("f "+" ".join(f"{v}/{i}" for v,i in zip(ids,range(idx+1,idx+len(coords)+1)))+"\n");idx+=len(coords)
def surface(p,z):
    for t in triangulate(p):
        if p.covers(t): face([(x,y,z) for x,y in list(t.exterior.coords)[:-1]])
def road_surface(p,z):
    minx,miny,maxx,maxy=p.bounds
    for i in range(math.floor(minx/10),math.ceil(maxx/10)):
        for j in range(math.floor(miny/10),math.ceil(maxy/10)):
            for q in polygons(p.intersection(box(i*10,j*10,(i+1)*10,(j+1)*10))):
                surface(q,z)
def polygons(p):
    if p.geom_type=="Polygon": yield p
    elif hasattr(p,"geoms"):
        for g in p.geoms: yield from polygons(g)
def mat(name):
    global current
    current=name
    f.write("usemtl "+name+"\n")
widths={"motorway":14,"trunk":12,"primary":10,"secondary":8,"tertiary":7,"residential":5.5,"service":3.5,"footway":1.8,"path":1.5,"cycleway":2}
used=set()
for e in elements:
    tags=e.get("tags",{})
    if e["type"]!="relation" or not ("building" in tags or "building:part" in tags): continue
    outer=[]; inner=[]
    for m in e.get("members",[]):
        g=m.get("geometry",[])
        if len(g)<2: continue
        (inner if m.get("role")=="inner" else outer).append(LineString([xy(v) for v in g]))
    if not outer: continue
    shape=unary_union(list(polygonize(unary_union(outer))))
    if inner: shape=shape.difference(unary_union(list(polygonize(unary_union(inner)))))
    if shape.is_empty: continue
    e["_shape"]=shape
    used.update(m["ref"] for m in e.get("members",[]) if m["type"]=="way")
for e in elements:
    t=e.get("tags",{});g=e.get("geometry",[])
    if "_shape" not in e and (e["type"]!="way" or len(g)<2 or e["id"] in used): continue
    pts=[xy(v) for v in g]
    if "_shape" in e or (("building" in t or "building:part" in t) and len(pts)>=4 and pts[0]==pts[-1]):
        profile=profiles.get(str(e["id"]),{})
        if profile:stats["address_profiles"]+=1
        h=max(2,num(t.get("height"),num(t.get("building:levels"),5)*3))
        base=max(0,num(t.get("min_height"),num(t.get("building:min_level"),0)*3))
        h=max(h,base+1)
        shape=e["_shape"] if "_shape" in e else Polygon(pts).buffer(0)
        sections=profile.get("estimated_sections")
        parts=[(p,h) for p in polygons(shape)]
        if sections:
            x0,y0,x1,y1=shape.bounds
            along_x=x1-x0>=y1-y0
            parts=[]
            for i,levels in enumerate(sections):
                a=i/len(sections);b=(i+1)/len(sections)
                clip=box(x0+(x1-x0)*a,y0-1,x0+(x1-x0)*b,y1+1) if along_x else box(x0-1,y0+(y1-y0)*a,x1+1,y0+(y1-y0)*b)
                parts.extend((p,levels*3) for p in polygons(shape.intersection(clip)) if p.area>1)
            stats["estimated_tower_sections"]+=len(parts)
        if profile:
            cx,cy=shape.centroid.coords[0]; x0,y0,x1,y1=shape.bounds
            address_views.append({"id":e["id"],"address":profile["address"],"center":[cx,cy,float(sample_height(cx,cy))],"span":max(x1-x0,y1-y0,h),"height":h})
        for p,h in parts:
            p=orient(p,sign=1)
            detail=math.dist(p.centroid.coords[0],xy({"lon":37.769496,"lat":55.710122}))<350
            mat("roof")
            if profile.get("roof")=="gabled":
                rect=p.minimum_rotated_rectangle
                corners=list(rect.exterior.coords)[:4]
                a,b=max(zip(corners,corners[1:]+corners[:1]),key=lambda ab:math.dist(*ab))
                L=math.dist(a,b);nx,ny=-(b[1]-a[1])/L,(b[0]-a[0])/L
                mid=p.centroid.x*nx+p.centroid.y*ny
                half=max(abs(x*nx+y*ny-mid) for x,y in p.exterior.coords)
                from shapely.ops import split
                cx,cy=p.centroid.coords[0];dx,dy=(b[0]-a[0])/L,(b[1]-a[1])/L
                ridge=LineString([(cx-dx*L*2,cy-dy*L*2),(cx+dx*L*2,cy+dy*L*2)])
                def roofz(x,y):return h+1.6*max(0,1-abs(x*nx+y*ny-mid)/max(half,.01))
                for section in split(p,ridge).geoms:
                    for tri in triangulate(section):
                        if section.covers(tri):face([(x,y,roofz(x,y)) for x,y in list(tri.exterior.coords)[:-1]])
                for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):face([(*a,h),(*b,h),(*b,roofz(*b)),(*a,roofz(*a))])
                stats["gabled_roofs"]+=1
            else:surface(p,h)
            if detail and profile.get("roof")!="gabled":
                for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):
                    mat("parapet");face([(*a,h),(*b,h),(*b,h+.45),(*a,h+.45)])
                    stats["parapet_edges"]+=1
            hero=e["id"]==1291240900
            series=e["id"] in (56013561,620857834,56141006)
            mat(profile.get("material","wall_reno30" if hero else "wall_panel" if series else ["wall","wall_beige","wall_gray","wall_brick"][e["id"]%4]))
            for ring in [p.exterior,*p.interiors]:
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    face([(*a,base),(*b,base),(*b,h),(*a,h)])
            mat("window_reno30" if hero else "window")
            for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):
                length=math.dist(a,b)
                if length<3:continue
                if t.get("building") in ("garages","service","shed"):continue
                dx,dy=(b[0]-a[0])/length,(b[1]-a[1])/length
                pitch=profile.get("pitch",3) if detail else 4.5
                for k in range(1,max(1,int(length/pitch))+1):
                    d=k*length/(max(1,int(length/pitch))+1)
                    x,y=a[0]+dx*d+dy*.05,a[1]+dy*d-dx*.05
                    for floor in range(int(base/3),int(h/3)):
                        z=floor*3+1
                        if (hero or profile.get("commercial")) and floor==0:continue
                        if z+1.3>=h:continue
                        mat("window_reno30" if hero else "window")
                        face([(x-dx*.65,y-dy*.65,z),(x+dx*.65,y+dy*.65,z),(x+dx*.65,y+dy*.65,z+1.3),(x-dx*.65,y-dy*.65,z+1.3)])
                        stats["windows"]+=1
                        if profile and detail:
                            mat("sill")
                            face([(x+dx*u+dy*v,y+dy*u-dx*v,z-.09) for u,v in [(-.78,0),(.78,0),(.78,.24),(-.78,.24)]])
                            stats["address_sills"]+=1
                            if hero and k%2==0:
                                mat("facade_pier")
                                face([(x+dx*u+dy*v,y+dy*u-dx*v,z+w) for u,v,w in [(1.05,.08,-.9),(1.3,.08,-.9),(1.3,.08,2.0),(1.05,.08,2.0)]])
                                face([(x+dx*u+dy*v,y+dy*u-dx*v,z+w) for u,v,w in [(1.05,0,-.9),(1.05,.08,-.9),(1.05,.08,2.0),(1.05,0,2.0)]])
                                stats["facade_piers"]+=1
                        if hero or series or math.dist(p.centroid.coords[0],xy({"lon":37.769496,"lat":55.710122}))<250:
                            mat("frame")
                            for u0,u1,v0,v1 in [(-.72,-.65,0,1.3),(.65,.72,0,1.3),(-.72,.72,-.07,0),(-.72,.72,1.3,1.37),(-.025,.025,0,1.3)]:
                                face([(x+dx*u+dy*.025,y+dy*u-dx*.025,z+v) for u,v in [(u0,v0),(u1,v0),(u1,v1),(u0,v1)]])
                            stats["window_frames"]+=1
                        if series and detail and floor>0 and k%profile.get("balcony_stride",3)==1 and length>7:
                            def balcony_pt(u,v,w):return (x+dx*u+dy*v,y+dy*u-dx*v,z+w)
                            mat("balcony_slab")
                            face([balcony_pt(u,v,-.22) for u,v in [(-.95,0),(.95,0),(.95,1.05),(-.95,1.05)]])
                            mat("balcony_rail")
                            for u,v,U,V in [(-.95,0,-.95,1.05),(-.95,1.05,.95,1.05),(.95,1.05,.95,0)]:
                                face([balcony_pt(u,v,-.22),balcony_pt(U,V,-.22),balcony_pt(U,V,.78),balcony_pt(u,v,.78)])
                            stats["estimated_balconies"]+=1
                        if hero:
                            mat("ac_cage")
                            cx,cy=x+dx*.94,y+dy*.94
                            face([(cx-dx*.32,cy-dy*.32,z-.65),(cx+dx*.32,cy+dy*.32,z-.65),(cx+dx*.32,cy+dy*.32,z-.12),(cx-dx*.32,cy-dy*.32,z-.12)])
                            stats["ac_panels"]+=1
                if profile and detail and length>5:
                    mat("plinth")
                    face([(a[0]+dx*d+dy*.12,a[1]+dy*d-dx*.12,z) for d,z in [(0,0),(length,0),(length,.65),(0,.65)]])
                    stats["address_plinths"]+=1
                if detail and not hero and length>10 and t.get("building") in ("apartments","residential","yes"):
                    mat("entry_door")
                    d=length/2
                    face([(a[0]+dx*(d+u)+dy*.07,a[1]+dy*(d+u)-dx*.07,z) for u,z in [(-.7,.1),(.7,.1),(.7,2.4),(-.7,2.4)]])
                    mat("balcony_slab")
                    face([(a[0]+dx*(d+u)+dy*v,a[1]+dy*(d+u)-dx*v,2.6) for u,v in [(-1.1,0),(1.1,0),(1.1,1.4),(-1.1,1.4)]])
                    stats["estimated_entry_canopies"]+=1
                if hero or profile.get("commercial"):
                    def panel(d0,d1,z0,z1,offset,material):
                        mat(material)
                        face([(a[0]+dx*d+dy*offset,a[1]+dy*d-dx*offset,z) for d,z in [(d0,z0),(d1,z0),(d1,z1),(d0,z1)]])
                    for k in range(int(length/3)):
                        panel(k*3+.25,min(k*3+2.75,length-.1),.3,2.7,.08,"shop_glass")
                        stats["shopfronts"]+=1
                    if profile.get("commercial") and length>4:
                        panel(.2,length-.2,2.8,3.35,.10,"sign_band")
                        stats["commercial_sign_bands"]+=1
                    if length>8:
                        panel(length/2-.65,length/2+.65,.12,2.65,.12,"entry_door")
                        stats["estimated_entries"]+=1
            if series:
                mat("panel_joint")
                for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):
                    length=math.dist(a,b)
                    if length<.1:continue
                    nx,ny=(b[1]-a[1])/length,(a[0]-b[0])/length
                    for level in range(1,int(h/3)):
                        z0=level*3
                        face([(a[0]+nx*.025,a[1]+ny*.025,z0),(b[0]+nx*.025,b[1]+ny*.025,z0),(b[0]+nx*.025,b[1]+ny*.025,z0+.035),(a[0]+nx*.025,a[1]+ny*.025,z0+.035)])
                        stats["panel_joints"]+=1
            stats["building_polygons"]+=1
    elif "highway" in t:
        kind=t["highway"]
        if kind in ("steps","construction","proposed"):continue
        line=LineString(pts);w=max(.5,num(t.get("width"),max(widths.get(kind,4),num(t.get("lanes"),0)*3.25)))
        mat("walk" if kind in ("footway","path","cycleway") else "asphalt")
        for p in polygons(line.buffer(w/2,cap_style=2,join_style=2)):road_surface(p,.12)
        stats["road_ways"]+=1
        if kind in ("primary","secondary","tertiary","residential") and t.get("oneway")!="yes" and w>=5:
            mat("marking")
            for d in range(3,int(line.length)-3,9):
                a=line.interpolate(d);b=line.interpolate(d+3)
                for q in polygons(LineString([a,b]).buffer(.065,cap_style=2)):road_surface(q,.15)
                stats["markings"]+=1
            if e["id"]==365261368 and line.length>20:
                a=line.interpolate(5);b=line.interpolate(20)
                (out/"driver.json").write_text(json.dumps({"position":[a.x,a.y,float(sample_height(a.x,a.y))+1.9],"target":[b.x,b.y,float(sample_height(b.x,b.y))+1.9],"osm_way_id":e["id"],"street":t.get("name"),"coordinates":project.transform(a.x+origin[0],a.y+origin[1],direction="INVERSE")}))
                stats["driver"]=1
        for side,sign in [("left",1),("right",-1)]:
            tagged=t.get("sidewalk") in (side,"both") or t.get("sidewalk:"+side)=="yes"
            inferred=kind in ("primary","secondary","tertiary","residential") and "sidewalk" not in t and "sidewalk:"+side not in t and t.get("sidewalk:both") not in ("no","separate")
            if tagged or inferred:
                mat("walk")
                offset=line.parallel_offset(w/2+.9,side)
                for p in polygons(offset.buffer(.9,cap_style=2,join_style=2)):road_surface(p,.24)
                stats["tagged_sidewalks" if tagged else "inferred_sidewalks"]+=1
                mat("curb")
                edge=line.parallel_offset(w/2+.08,side)
                for q in polygons(edge.buffer(.08,cap_style=2,join_style=2)):
                    road_surface(q,.28)
                    for a,b in zip(q.exterior.coords,list(q.exterior.coords)[1:]):
                        face([(*a,.12),(*b,.12),(*b,.28),(*a,.28)])
                stats["curb_segments"]+=1
from shapely import contains_xy
from shapely.ops import unary_union
obstacles=[]
for e in elements:
    t=e.get("tags",{}); g=e.get("geometry",[])
    if e["type"]!="way" or len(g)<2:continue
    pts=[xy(v) for v in g]
    if "highway" in t: obstacles.append(LineString(pts).buffer(widths.get(t["highway"],4)/2+3))
    elif "building" in t and len(pts)>3 and pts[0]==pts[-1]:obstacles.append(Polygon(pts).buffer(2))
blocked=unary_union(obstacles)
trees=[(xy(e),True) for e in elements if e.get("type")=="node" and e.get("tags",{}).get("natural")=="tree"]
for e in elements:
    t=e.get("tags",{});g=e.get("geometry",[])
    if len(g)<4 or not (t.get("natural")=="wood" or t.get("landuse") in ("forest","recreation_ground") or t.get("leisure")=="park"):continue
    p=Polygon([xy(v) for v in g]).buffer(0).difference(blocked)
    if p.is_empty:continue
    a,b,c,d=p.bounds
    for i in range(math.floor(a/12),math.ceil(c/12)):
        for j in range(math.floor(b/12),math.ceil(d/12)):
            x,y=i*12+rng.uniform(1,11),j*12+rng.uniform(1,11)
            if contains_xy(p,x,y):trees.append(((x,y),False))
from shapely.geometry import Point
from shapely.prepared import prep
blocked_prepared=prep(blocked)
for e in elements:
    if e.get("id")!=365261368:continue
    line=LineString([xy(v) for v in e["geometry"]])
    for side in ("left","right"):
        edge=line.parallel_offset(11,side)
        for d in range(8,int(edge.length)-5,14):
            pt=edge.interpolate(d)
            if not blocked_prepared.intersects(pt) and all(math.dist((pt.x,pt.y),q)>7 for q,_ in trees):
                trees.append(((pt.x,pt.y),False));stats["estimated_street_trees"]+=1
for (x,y),mapped in trees:
    mat("bark")
    for k in range(8):
        a,b=k*math.tau/8,(k+1)*math.tau/8
        u=(x+.15*math.cos(a),y+.15*math.sin(a));v=(x+.15*math.cos(b),y+.15*math.sin(b))
        face([(*u,0),(*v,0),(*v,3),(*u,3)])
    mat("leaf")
    for cluster in range(5):
        cx=x+rng.uniform(-1.3,1.3);cy=y+rng.uniform(-1.3,1.3);cz=rng.uniform(4.0,6.0);rad=rng.uniform(1.0,1.9)
        for k in range(10):
            a,b=k*math.tau/10,(k+1)*math.tau/10
            u=(cx+rad*math.cos(a),cy+rad*math.sin(a),cz);v=(cx+rad*math.cos(b),cy+rad*math.sin(b),cz)
            face([u,v,(cx,cy,cz+rad)]);face([v,u,(cx,cy,cz-rad)])
    stats["mapped_trees" if mapped else "inferred_trees"]+=1
roads=[(LineString([xy(v) for v in e["geometry"]]),widths.get(e["tags"]["highway"],5)) for e in elements if e.get("type")=="way" and len(e.get("geometry",[]))>1 and e.get("tags",{}).get("highway") in ("primary","secondary","tertiary","residential")]
from shapely.geometry import Point
for e in elements:
    if e.get("type")!="node":continue
    t=e.get("tags",{});x,y=xy(e)
    if t.get("highway")=="crossing" and roads:
        point=Point(x,y);line,w=min(roads,key=lambda r:r[0].distance(point))
        if line.distance(point)>4:continue
        d=line.project(point);a=line.interpolate(max(0,d-1));b=line.interpolate(min(line.length,d+1));length=a.distance(b)
        if length<.1:continue
        dx,dy=(b.x-a.x)/length,(b.y-a.y)/length
        mat("marking")
        for k in range(-2,3):
            cx,cy=x+dx*k*.65,y+dy*k*.65
            q=LineString([(cx-dy*w*.45,cy+dx*w*.45),(cx+dy*w*.45,cy-dx*w*.45)]).buffer(.16,cap_style=2)
            road_surface(q,.17)
        stats["mapped_crossings"]+=1
    if t.get("highway")=="street_lamp":
        mat("pole")
        for k in range(6):
            a,b=k*math.tau/6,(k+1)*math.tau/6
            u=(x+.08*math.cos(a),y+.08*math.sin(a));v=(x+.08*math.cos(b),y+.08*math.sin(b))
            face([(*u,0),(*v,0),(*v,7),(*u,7)])
        mat("lamp")
        face([(x-.3,y-.15,7),(x+.3,y-.15,7),(x+.3,y+.15,7),(x-.3,y+.15,7)])
        stats["mapped_lamps"]+=1
f.close()
(out/"district.mtl").write_text("".join(f"newmtl {m}\nKd 1 1 1\nPr 0.8\nPm 0\nmap_Kd textures/{m}_basecolor.png\nmap_Pr textures/{m}_roughness.png\nnorm textures/{m}_normal.png\n\n" for m in ("wall","roof","asphalt","walk")))
with (out/"district.mtl").open("a") as m:
    m.write("newmtl marking\nKd .85 .85 .78\nPr .8\n")
with (out/"district.mtl").open("a") as m:
    for name,color in [("window",".12 .20 .25"),("bark",".20 .12 .07"),("leaf",".12 .32 .08")]:
        m.write(f"newmtl {name}\nKd {color}\nPr .8\n")
with (out/"district.mtl").open("a") as m:
    for name,color in [("wall_beige",".72 .62 .46"),("wall_gray",".53 .55 .57"),("wall_brick",".48 .25 .18")]:
        m.write(f"newmtl {name}\nKd {color}\nPr .85\nmap_Pr textures/wall_roughness.png\nnorm textures/wall_normal.png\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl curb\nKd .45 .45 .43\nPr .9\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl pole\nKd .22 .24 .25\nPr .6\nnewmtl lamp\nKd .85 .83 .72\nPr .4\n")
stats["face_corners"]=idx
with (out/"district.mtl").open("a") as m:
    m.write("newmtl wall_reno30\nKd .76 .65 .48\nPr .88\nmap_Pr textures/wall_roughness.png\nnorm textures/wall_normal.png\nnewmtl window_reno30\nKd .14 .09 .065\nPr .45\n")
with (out/"district.mtl").open("a") as m:
    for name,color in [("ac_cage",".19 .14 .10"),("shop_glass",".10 .17 .20"),("entry_door",".16 .12 .09")]:
        m.write(f"newmtl {name}\nKd {color}\nPr .4\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl wall_panel\nKd .68 .66 .59\nPr .9\nnewmtl panel_joint\nKd .32 .32 .30\nPr .9\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl frame\nKd .22 .19 .16\nPr .65\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl parapet\nKd .45 .43 .40\nnewmtl balcony_slab\nKd .55 .53 .49\nnewmtl balcony_rail\nKd .38 .42 .43\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl sign_band\nKd .22 .24 .26\nPr .65\n")
(out/"address-views.json").write_text(json.dumps(address_views,ensure_ascii=False,indent=2))
with (out/"district.mtl").open("a") as m:
    m.write("newmtl sill\nKd .68 .66 .62\nnewmtl plinth\nKd .27 .25 .23\n")
with (out/"district.mtl").open("a") as m:
    m.write("newmtl facade_pier\nKd .46 .35 .25\n")
stats["vertices"]=len(vertex_ids)
(out/"report.json").write_text(json.dumps(dict(stats),indent=2))
(out/"LICENSE-data.txt").write_text("© OpenStreetMap contributors; ODbL 1.0; https://www.openstreetmap.org/copyright\n")
print(stats)
