"""Tileable shreddy juniper bark (1024x2048): albedo, normal, mask."""
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from common import TEX
W,H=1024,2048;rng=np.random.default_rng(4)
fy=np.fft.fftfreq(H)[:,None]*H;fx=np.fft.fftfreq(W)[None]*W
def noise(cx,cy,p=1.6):           # tileable anisotropic noise, cx/cy = cycles across the tile
    k=np.sqrt((fx/cx)**2+(fy/cy)**2);a=1/(1+k**2)**p;a[0,0]=0
    n=np.fft.ifft2(np.fft.fft2(rng.normal(size=(H,W)))*a).real;return n/n.std()
def ss(x,a,b): t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
yy,xx=np.mgrid[0:H,0:W]
def strips(nx,ny,warp):           # long plates: voronoi in vertically squashed space
    sx,sy=nx/W,ny/H
    pts=(np.stack(np.meshgrid(np.arange(nx),np.arange(ny)),-1).reshape(-1,2)+rng.random((nx*ny,2)))%[nx,ny]
    q=np.stack([(xx+warp*noise(3,3))*sx%nx,(yy+90*noise(14,2))*sy%ny],-1)
    d,i=cKDTree(pts,boxsize=[nx,ny]).query(q,k=2,workers=-1);return d[...,1]-d[...,0],rng.random(len(pts))[i[...,0]]
e1,id1=strips(11,2,16);e2,id2=strips(30,5,9)
fib=noise(170,9,1.1);fib2=noise(380,26,1.0);big=noise(4,2);flake=noise(60,22,1.3)
h=.62*ss(e1,0,.42)+.26*ss(e2,0,.3)+.16*id2+.07*fib+.035*fib2+.06*np.maximum(flake,0)
h=(h-h.min())/(np.percentile(h,99.8)-h.min());h=np.clip(h,0,1)
mix=lambda a,b,t:a*(1-t[...,None])+b*t[...,None]
C=lambda *c:np.array(c)/255.
red=mix(C(118,84,66),C(142,104,82),ss(fib,-1.5,1.5));grey=mix(C(112,99,88),C(158,143,128),ss(fib,-1.5,1.5))
g=ss(.75*h+.22*id2+.09*big+.05*flake,.28,.74)
col=mix(red,grey,g);col=mix(C(56,39,31)*np.ones((H,W,3)),col,ss(h,.10,.50));col*=(1+.07*fib2)[...,None]
gx=(np.roll(h,-1,1)-np.roll(h,1,1));gy=(np.roll(h,-1,0)-np.roll(h,1,0))
n=np.stack([-gx*11,gy*8,np.ones_like(h)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
sv=lambda a,f,**k:Image.fromarray((np.clip(a,0,1)*255+.5).astype('u1')).save(f'{TEX}/{f}')
sv(col,'WJ_Bark_Albedo.png');sv(n*.5+.5,'WJ_Bark_Normal.png')
sv(np.stack([0*h,.35+.65*ss(h,0,.6),0*h,.08+.10*h],-1),'WJ_Bark_Mask.png')  # HDRP: metal, AO, detail, smoothness
