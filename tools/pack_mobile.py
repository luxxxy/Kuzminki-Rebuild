"""Pack build-40 OBJ geometry without embedded textures. OSM coordinates: x east, -z north."""
import array, collections, json, math, pathlib, shutil, struct, sys
from PIL import Image
src=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "generated")
dst=pathlib.Path(sys.argv[2] if len(sys.argv)>2 else "game/world")
dst.mkdir(parents=True,exist_ok=True)
for p in dst.glob("*.kchunk"): p.unlink()
SIZE=128
materials={}
name=None
for line in (src/"district.mtl").read_text().splitlines():
    tok=line.split()
    if not tok: continue
    if tok[0]=="newmtl":
        name=tok[1]; materials[name]={"color":[.6,.6,.6],"roughness":.8}
    elif name and tok[0]=="Kd": materials[name]["color"]=list(map(float,tok[1:4]))
    elif name and tok[0]=="Pr": materials[name]["roughness"]=float(tok[1])
    elif name and tok[0] in ("map_Kd","norm","map_Pr"):
        key={"map_Kd":"albedo","norm":"normal","map_Pr":"roughness_map"}[tok[0]]
        path=src/tok[1]; dest=dst/(path.stem+".png")
        if path.is_file():
            if not dest.exists():
                with Image.open(path) as im:
                    im.thumbnail((512,512)); im.save(dest)
            materials[name][key]=dest.name
materials["terrain"]={"color":[.29,.36,.23],"roughness":1}
names=list(materials)
chunks=collections.defaultdict(dict)
solid={"terrain","asphalt","walk","curb","roof","wall","wall_beige","wall_gray","wall_brick","wall_reno30","wall_panel","bark"}
def pack_obj(path, default):
    vs=[]; uv=[]; mid=names.index(default)
    with path.open() as f:
        for line in f:
            t=line.split()
            if not t: continue
            if t[0]=="v": vs.append(tuple(map(float,t[1:4])))
            elif t[0]=="vt": uv.append(tuple(map(float,t[1:3])))
            elif t[0]=="usemtl": mid=names.index(t[1])
            elif t[0]=="f":
                corners=[q.split("/") for q in t[1:]]
                for j in range(1,len(corners)-1):
                    c=[corners[i] for i in (0,j,j+1)]
                    p=[vs[int(x[0])-1] for x in c]
                    a=[p[1][i]-p[0][i] for i in range(3)]
                    b=[p[2][i]-p[0][i] for i in range(3)]
                    n=(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
                    length=math.sqrt(sum(x*x for x in n))
                    if length<1e-8: continue
                    n=tuple(x/length for x in n)
                    # Landscape triangles sometimes have inconsistent winding in source OBJ.
                    if names[mid] in ("terrain","asphalt","walk","marking") and n[1]<0:
                        n=tuple(-x for x in n)
                    x=math.floor(sum(q[0] for q in p)/3/SIZE); z=math.floor(sum(q[2] for q in p)/3/SIZE)
                    buf=chunks[x,z].setdefault(mid,array.array("f"))
                    # Godot uses clockwise front faces. Reverse OBJ winding, keep geometric normals.
                    for k in (0,2,1):
                        q,tok=p[k],c[k]
                        u,v=uv[int(tok[1])-1] if len(tok)>1 and tok[1] else (q[0]/4,q[2]/4)
                        buf.extend((q[0]-x*SIZE,q[1],q[2]-z*SIZE,*n,u,1-v))
pack_obj(src/"district.obj","wall")
pack_obj(src/"terrain.obj","terrain")
manifest=[]
for (x,z),groups in sorted(chunks.items()):
    path=dst/f"{x}_{z}.kchunk"
    triangles=0
    with path.open("wb") as f:
        f.write(struct.pack("<4sI",b"KZ01",len(groups)))
        for mid,buf in sorted(groups.items()):
            count=len(buf)//8
            assert count%3==0
            f.write(struct.pack("<II",mid,count)); buf.tofile(f); triangles+=count//3
    manifest.append({"x":x,"z":z,"file":path.name,"bytes":path.stat().st_size,"triangles":triangles})
driver=json.loads((src/"driver.json").read_text())
p=driver["position"]; t=driver["target"]
meta={"format":"KZ01","chunk_size":SIZE,"materials":[dict(name=n,solid=n in solid,**materials[n]) for n in names],"chunks":manifest,"spawn":[p[0],p[2]-.8,-p[1]],"heading":[t[0]-p[0],0,p[1]-t[1]],"source":driver,"license":"OpenStreetMap contributors, ODbL; elevation SRTM"}
(dst/"manifest.json").write_text(json.dumps(meta,separators=(",",":")))
if (src/"LICENSE-data.txt").exists(): shutil.copyfile(src/"LICENSE-data.txt",dst/"LICENSE-data.txt")
print(f"PACKED {len(manifest)} chunks, {sum(c['triangles'] for c in manifest):,} triangles, {sum(c['bytes'] for c in manifest)/1e6:.1f} MB")
assert manifest and any(c["x"]==math.floor(p[0]/SIZE) and c["z"]==math.floor(-p[1]/SIZE) for c in manifest)
