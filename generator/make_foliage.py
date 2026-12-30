"""2x2 atlas (2048): 3 live sprays + dead twigs/silver wood strip. Real geometry baked to cards."""
import bpy, numpy as np, os, tempfile
from PIL import Image
from common import *
T=tempfile.mkdtemp()
lin=lambda *c:np.array(c)/255.
def spray(seed,berries,dead=False,width=.30,dens=1.,fan=1.):
    rng=np.random.default_rng(seed);b=Buf();U=rng.uniform
    green=[lin(142,135,96),lin(158,149,109),lin(168,160,120),lin(146,146,115)];tipc=lin(192,186,152);wood=lin(118,82,60)
    def shoot(p,d,L,r,order,up=.25):
        n=max(4,int(L/.012)+2) if order<2 else 4
        pts=[p];
        for i in range(n-1):
            d=norm(d+rng.normal(size=3)*[.10,.10,.05]*(1.4 if dead else .8)+np.array([0,up*.10,0]));pts.append(pts[-1]+d*L/(n-1))
        pts=np.array(pts);t=np.linspace(0,1,n)
        if dead: g=U(.8,1.15);c=np.tile(lin(150,138,124)*g,(n,1))
        elif order==0: c=wood*(1-t[:,None])+green[1]*t[:,None]
        else:
            g=green[rng.integers(4)]*U(.86,1.14);tt=(t[:,None]**2)*(.35 if order<3 else .8)*U(.4,1)
            c=g*(1-tt)+tipc*tt
            if rng.random()<.018: c=np.tile(lin(168,128,72),(n,1))      # the odd bronzed tip
        rad=r*(1-.45*t);rad[-1]*=.5
        tube(b,pts,rad,5,np.c_[c,np.ones(n)]);return pts
    def grow(p,d,L,r,order,mx):
        pts=shoot(p,d,L,r,order)
        if order>=mx: return
        step=[.026,.017,.0125][order]/dens;m=int(L/step)
        side=1
        for i in range(m):
            t=(i+U(.2,.8))/m
            if t<[.10,.08,.05][order]: continue
            q=pts[min(int(t*(len(pts)-1)),len(pts)-2)];q=q+(pts[min(int(t*(len(pts)-1))+1,len(pts)-1)]-q)*((t*(len(pts)-1))%1)
            ax=norm(pts[min(int(t*(len(pts)-1))+1,len(pts)-1)]-pts[min(int(t*(len(pts)-1)),len(pts)-2)])
            side=-side;az=U(-1.1,1.1)
            s=norm(np.cross(ax,[0,0,1.]))*side*np.cos(az)+np.array([0,0,1.])*np.sin(az)*.7
            ang=np.radians(U(28,52));dd=norm(ax*np.cos(ang)+s*np.sin(ang))
            if order==0:
                env=np.sin(np.pi*min(1,(t+.16))**.80)**.75 if t<.84 else .45*(1-t)/.16+.16
                l=width*env*U(.65,1.2)
            elif order==1: l=min(.105,L*.55)*(1-.55*t)*U(.6,1.25)
            else: l=U(.014,.032)
            if dead and rng.random()<.45: continue
            grow(q,dd,l,[0,.0040,.0034,.0031][order+1]*((1.7 if order==0 else .9) if dead else 1),order+1,mx)
            if berries and order==1 and rng.random()<berries:       # glaucous blue berries, in small clusters
                for _ in range(rng.integers(1,3)):
                    rb=U(.0062,.0088);o=q+dd*l*U(.25,.95)+np.array([U(-.010,.010),U(-.010,.010),U(.010,.022)]);th=np.linspace(0,np.pi,6)
                    tube(b,o+np.c_[np.zeros(6),-np.cos(th)*rb,np.zeros(6)],np.sin(th)*rb+1e-5,8,np.r_[lin(160,180,200)*U(.80,1.10),1])
    mx=2 if dead else 3
    grow(np.array([0,0,0.]),np.array([U(-.05,.05),1,0]),.93,.019 if dead else .0085,0,mx)   # stout dead stems, so they survive mipmapping
    if not dead:      # a loose bunch of slender plumes with gaps between them, not one solid leaf-shaped fan
        for x,l in [(-.24,.80),(.27,.84),(-.52,.70),(.55,.66),(-.88,.50),(.92,.47),(-.10,.62),(.12,.56),(-.38,.45),(.40,.48)]:
            grow(np.array([0,.03+U(0,.10),U(-.03,.03)]),norm(np.array([x*fan+U(-.06,.06),1,U(-.2,.2)])),l*U(.90,1.08),.006,0,mx)
    return b
def mat(kind):
    m=bpy.data.materials.new(kind);m.use_nodes=True;nt=m.node_tree;nt.nodes.clear();N=nt.nodes.new;L=nt.links.new
    o=N('ShaderNodeOutputMaterial');e=N('ShaderNodeEmission');L(e.outputs[0],o.inputs[0])
    if kind=='alb':
        a=N('ShaderNodeVertexColor');a.layer_name='Col';ao=N('ShaderNodeAmbientOcclusion');ao.inputs['Distance'].default_value=.06;ao.samples=8
        r=N('ShaderNodeMapRange');r.inputs[3].default_value=.42;r.inputs[4].default_value=1.12;L(ao.outputs['AO'],r.inputs[0])
        ns=N('ShaderNodeTexNoise');ns.inputs['Scale'].default_value=260;tc=N('ShaderNodeTexCoord');L(tc.outputs['Object'],ns.inputs['Vector'])
        r2=N('ShaderNodeMapRange');r2.inputs[1].default_value=.3;r2.inputs[2].default_value=.7;r2.inputs[3].default_value=.78;r2.inputs[4].default_value=1.22;L(ns.outputs[0],r2.inputs[0])
        mu=N('ShaderNodeMath');mu.operation='MULTIPLY';L(r.outputs[0],mu.inputs[0]);L(r2.outputs[0],mu.inputs[1])
        vm=N('ShaderNodeVectorMath');vm.operation='SCALE';L(a.outputs[0],vm.inputs[0]);L(mu.outputs[0],vm.inputs['Scale']);L(vm.outputs[0],e.inputs[0])
    else:
        g=N('ShaderNodeNewGeometry');v=N('ShaderNodeVectorMath');v.operation='MULTIPLY_ADD';v.inputs[1].default_value=(.5,)*3;v.inputs[2].default_value=(.5,)*3
        L(g.outputs['Normal'],v.inputs[0]);L(v.outputs[0],e.inputs[0])
    return m
A=np.zeros((2048,2048,4));Nn=np.zeros((2048,2048,4))
tiles=[dict(seed=11,berries=.05,width=.115,dens=.95),dict(seed=23,berries=.42,width=.12,dens=.95),dict(seed=37,berries=0,width=.10,dens=1.0,fan=.55),dict(seed=5,berries=0,dead=True,width=.30)]
for i,kw in enumerate(tiles):
    s=reset();b=spray(**kw);print(i,'tris',b.tris());ob=b.mesh('s',[mat('alb'),])
    ortho(s,(0,.5,5),(0,.5,0),1.04,1024,1024)
    render(s,f'{T}/a.png',24);ob.data.materials[0]=mat('nrm');render(s,f'{T}/n.png',12,raw=True)
    r,c=divmod(i,2);sl=(slice(r*1024,(r+1)*1024),slice(c*1024,(c+1)*1024))
    A[sl]=dilate(np.asarray(Image.open(f'{T}/a.png'))/255.,.35);Nn[sl]=dilate(np.asarray(Image.open(f'{T}/n.png'))/255.,.35)
# silver dead-wood strip: right 224px of the dead tile
rng=np.random.default_rng(1);w,h=224,1024
fy=np.fft.fftfreq(h)[:,None]*h;fx=np.fft.fftfreq(w)[None]*w
def nz(cx,cy):
    a=1/(1+(fx/cx)**2+(fy/cy)**2)**1.2;a[0,0]=0;n=np.fft.ifft2(np.fft.fft2(rng.normal(size=(h,w)))*a).real;return n/n.std()
f=.6*nz(22,3)+.4*nz(60,8);crack=np.clip(nz(14,2)-1.2,0,1)
sc=np.array([158,147,134])/255*(1+.13*f)[...,None]*(1-.6*crack)[...,None];sc=sc*(1-.15*np.clip(nz(4,2),0,1)[...,None]*[0,.3,.6])
hh=f*.3-crack;nx=-(np.roll(hh,-1,1)-np.roll(hh,1,1));ns=np.stack([nx,0*nx,0*nx+1],-1);ns/=np.linalg.norm(ns,axis=-1,keepdims=True)
A[1024:,-w:,:3]=np.clip(sc,0,1);A[1024:,-w:,3]=1;Nn[1024:,-w:,:3]=ns*.5+.5
al=A[...,3].copy();al=np.clip((al-.12)/.6,0,1);A[...,3]=al
sv=lambda a,f:Image.fromarray((np.clip(a,0,1)*255+.5).astype('u1')).save(f'{TEX}/{f}')
sv(A,'WJ_Foliage_Albedo.png');sv(Nn[...,:3],'WJ_Foliage_Normal.png')
print('coverage',[al[r*1024:r*1024+1024,c*1024:c*1024+1024].mean().round(2) for r in(0,1) for c in(0,1)])
