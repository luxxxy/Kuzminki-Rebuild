"""Download public SRTM elevation tile and create metric terrain grid."""
import pathlib, urllib.request, gzip, json
import numpy as np
from pyproj import Transformer
out=pathlib.Path("generated");out.mkdir(exist_ok=True)
url="https://s3.amazonaws.com/elevation-tiles-prod/skadi/N55/N55E037.hgt.gz"
raw=gzip.decompress(urllib.request.urlopen(url,timeout=120).read())
n=int((len(raw)/2)**.5)
assert n*n*2==len(raw)
grid=np.frombuffer(raw,dtype=">i2").reshape(n,n)
p=Transformer.from_crs(4326,32637,always_xy=True)
inv=Transformer.from_crs(32637,4326,always_xy=True)
ox,oy=p.transform(37.76,55.70)
els=json.loads(pathlib.Path("data/kuzminki.osm.json").read_text())["elements"]
coords=[p.transform(g["lon"],g["lat"]) for e in els for g in e.get("geometry",[]) if g]
a=np.array(coords);lo=np.floor((a.min(axis=0)-[ox,oy])/30)*30-60;hi=np.ceil((a.max(axis=0)-[ox,oy])/30)*30+60
xs=np.arange(lo[0],hi[0]+1,30);ys=np.arange(lo[1],hi[1]+1,30)
x,y=np.meshgrid(xs,ys);lon,lat=inv.transform(x+ox,y+oy)
u=(lon-37)*(n-1);v=(56-lat)*(n-1)
assert u.min()>=0 and v.min()>=0 and u.max()<n-1 and v.max()<n-1
i=u.astype(int);j=v.astype(int);s=u-i;t=v-j
corners=[grid[j,i],grid[j,i+1],grid[j+1,i],grid[j+1,i+1]]
assert all(np.all(c!=-32768) for c in corners)
z=corners[0]*(1-s)*(1-t)+corners[1]*s*(1-t)+corners[2]*(1-s)*t+corners[3]*s*t
np.savez(out/"terrain.npz",x=xs,y=ys,z=z)
with (out/"terrain.obj").open("w") as f:
    for X,Y,Z in zip(x.flat,y.flat,z.flat): f.write(f"v {X:.3f} {Z:.3f} {-Y:.3f}\n")
    for j in range(len(ys)-1):
        for i in range(len(xs)-1):
            k=j*len(xs)+i+1
            f.write(f"f {k} {k+1} {k+len(xs)+1} {k+len(xs)}\n")
(out/"terrain-report.json").write_text(json.dumps({"source":url,"min_m":float(z.min()),"max_m":float(z.max()),"grid_spacing_m":30,"note":"SRTM-derived surface elevations, not surveyed bare earth"},indent=2))
