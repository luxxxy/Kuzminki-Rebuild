"""Generate metric 3D meshes from OSM ways. Heights and widths without tags are estimates."""
import json, math, pathlib, re
from collections import Counter
from shapely.geometry import Polygon, LineString
from shapely.ops import triangulate
from pyproj import Transformer
src=pathlib.Path("data/kuzminki.osm.json")
elements=json.loads(src.read_text())["elements"]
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
idx=0; stats=Counter()
def face(coords):
    global idx
    for x,y,z in coords: f.write(f"v {x:.3f} {z:.3f} {-y:.3f}\n")
    f.write("f "+" ".join(str(i) for i in range(idx+1,idx+len(coords)+1))+"\n");idx+=len(coords)
def surface(p,z):
    for t in triangulate(p):
        if p.covers(t): face([(x,y,z) for x,y in list(t.exterior.coords)[:-1]])
def polygons(p):
    if p.geom_type=="Polygon": yield p
    elif hasattr(p,"geoms"):
        for g in p.geoms: yield from polygons(g)
def mat(name): f.write("usemtl "+name+"\n")
widths={"motorway":14,"trunk":12,"primary":10,"secondary":8,"tertiary":7,"residential":5.5,"service":3.5,"footway":1.8,"path":1.5,"cycleway":2}
for e in elements:
    t=e.get("tags",{});g=e.get("geometry",[])
    if e["type"]!="way" or len(g)<2: continue
    pts=[xy(v) for v in g]
    if "building" in t and len(pts)>=4 and pts[0]==pts[-1]:
        h=max(2,num(t.get("height"),num(t.get("building:levels"),5)*3))
        for p in polygons(Polygon(pts).buffer(0)):
            mat("roof");surface(p,h)
            mat("wall")
            for ring in [p.exterior,*p.interiors]:
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    face([(*a,0),(*b,0),(*b,h),(*a,h)])
            stats["building_polygons"]+=1
    elif "highway" in t:
        kind=t["highway"]
        if kind in ("steps","construction","proposed"):continue
        line=LineString(pts);w=max(.5,num(t.get("width"),widths.get(kind,4)))
        mat("walk" if kind in ("footway","path","cycleway") else "asphalt")
        for p in polygons(line.buffer(w/2,cap_style=2,join_style=2)):surface(p,.02)
        stats["road_ways"]+=1
        for side,sign in [("left",1),("right",-1)]:
            if t.get("sidewalk") in (side,"both") or t.get("sidewalk:"+side)=="yes":
                mat("walk")
                offset=line.parallel_offset(w/2+.9,side)
                for p in polygons(offset.buffer(.9,cap_style=2,join_style=2)):surface(p,.12)
                stats["tagged_sidewalks"]+=1
f.close()
(out/"district.mtl").write_text("newmtl wall\nKd 0.62 0.57 0.49\nnewmtl roof\nKd 0.27 0.28 0.29\nnewmtl asphalt\nKd 0.15 0.15 0.15\nnewmtl walk\nKd 0.52 0.52 0.50\n")
stats["vertices"]=idx
(out/"report.json").write_text(json.dumps(dict(stats),indent=2))
(out/"LICENSE-data.txt").write_text("© OpenStreetMap contributors; ODbL 1.0; https://www.openstreetmap.org/copyright\n")
print(stats)
