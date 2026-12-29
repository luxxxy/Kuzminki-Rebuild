"""Original procedural tileable PBR maps, not photographic facade scans."""
from pathlib import Path
import numpy as np
from PIL import Image
out=Path("generated/textures");out.mkdir(parents=True,exist_ok=True)
n=1024
rng=np.random.default_rng(42)
y,x=np.mgrid[:n,:n]
def noise(k):
    a=rng.random((k,k))
    u=x*k/n;v=y*k/n;i=u.astype(int);j=v.astype(int);s=u-i;t=v-j
    s=s*s*(3-2*s);t=t*t*(3-2*t)
    return a[j%k,i%k]*(1-s)*(1-t)+a[j%k,(i+1)%k]*s*(1-t)+a[(j+1)%k,i%k]*(1-s)*t+a[(j+1)%k,(i+1)%k]*s*t
def save(name,a):
    Image.fromarray(np.uint8(np.clip(a,0,1)*255)).save(out/name)
for name,color,rough in [("asphalt",[.20,.20,.19],.88),("walk",[.52,.50,.47],.79),("wall",[.65,.58,.49],.82),("roof",[.30,.31,.32],.72)]:
    broad=noise(16);fine=noise(256);grain=rng.random((n,n))
    h=.5+.18*(fine-.5)+.07*(grain-.5)+.08*(broad-.5)
    if name=="walk":
        seam=((x+((y//64)%2)*32)%64<2)|(y%64<2);h-=seam*.22
    if name=="wall":
        seam=((y%64)<3)|(((x+((y//64)%2)*64)%128)<3);h-=seam*.12
    if name=="roof":h+=.06*np.cos(x*2*np.pi/32)
    albedo=np.array(color)[None,None,:]*(.75+.35*broad+.25*fine)[:,:,None]
    if name=="asphalt":
        aggregate=np.maximum(0,grain-.72)*.32
        albedo*= (.82+.25*noise(64)+aggregate)[:,:,None]
        h+=aggregate*.12
    if name in ("walk","wall"):
        albedo[seam]*=.58
    dx=(np.roll(h,-1,1)-np.roll(h,1,1))*2
    dy=(np.roll(h,-1,0)-np.roll(h,1,0))*2
    normal=np.stack([-dx,-dy,np.ones_like(h)],axis=-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    save(name+"_basecolor.png",albedo)
    save(name+"_normal.png",normal*.5+.5)
    save(name+"_roughness.png",rough+.15*(fine-.5))
    save(name+"_height.png",h)
    save(name+"_metallic.png",np.zeros_like(h))
    save(name+"_ao.png",np.clip(.85+h*.3,0,1))
