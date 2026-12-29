"""Usage: python make_tree.py <variant> [--preview-only]
Builds LOD0-2 meshes + baked billboard LOD3, exports one FBX per variant, renders a preview."""
import bpy, sys, numpy as np, os, math
from PIL import Image
from scipy.spatial import cKDTree
from common import *

# ---- Tuning knobs. Heights/lengths in metres. crown = [(height fraction, limb length)] ----
V={
 'Full':  dict(seed=7, H=7.0, r0=.17,lean=.0,wob=.018,limbs=100,h0=.015,crown=[(0,2.35),(.10,2.55),(.3,2.2),(.55,1.6),(.78,.95),(.92,.5),(1,.25)],
               rise=(-10,62),upsweep=1.0,lowsweep=.38,inner=.14,leaders=.16,leadmul=1.28,dead=3,flute=.10,flare=.45,card=.60,dens=.80,stems=2,fork=(.22,.35),spread=.35,stemlen=.86),
 'Mature':dict(seed=21,H=9.6, r0=.34,lean=.05,wob=.035,limbs=62,h0=.15,crown=[(0,2.3),(.18,3.05),(.42,2.95),(.65,2.2),(.85,1.4),(1,.55)],
               rise=(6,54),upsweep=.95,leaders=.22,leadmul=1.28,dead=10,flute=.22,flare=.6,card=.62,dens=1.0,stems=2,fork=(.3,.45),spread=.7,stemlen=.85),
 'Old':   dict(seed=33,H=6.0, r0=.40,lean=.10,wob=.055,limbs=46,h0=.40,crown=[(0,2.1),(.3,2.65),(.6,2.4),(.85,1.7),(1,.9)],
               rise=(4,30),upsweep=.60,leaders=.14,leadmul=1.2,dead=18,flute=.34,flare=.6,card=.58,dens=1.05,stems=4,fork=(.24,.42),spread=.95,stemlen=.70),
}
name=sys.argv[1];P=V[name];rng=np.random.default_rng(P['seed']);U=rng.uniform
A=np.asarray(Image.open(f'{TEX}/WJ_Foliage_Albedo.png'))[...,3]
TILE=[(0,.5),(.5,.5),(0,0),(.5,0)]                       # uv origin of each atlas tile
def bounds(i):
    r,c=divmod(i,2);a=A[r*1024:r*1024+1024,c*1024:c*1024+1024].copy()
    if i==3: a[:,800:]=0
    xs=np.where((a>90).any(0))[0];ys=np.where((a>90).any(1))[0]
    return xs[0]/1024,(xs[-1]+1)/1024,1-(ys[-1]+1)/1024,1-ys[0]/1024
B=[bounds(i) for i in range(4)]
UP=np.array([0,0,1.])
BILL_GAIN=1.85       # billboard brightness, calibrated so LOD3 matches LOD2 in sun

def path(p,d,L,n,up,wob,droop=0):
    """Limb centreline: starts along d, sags slightly, then sweeps to vertical."""
    pts=[p]
    for i in range(n-1):
        t=i/(n-1);d=norm(d+UP*(up*(t**1.3)*1.6-droop*(1-t))/(n-1)*2.2+rng.normal(size=3)*wob);pts.append(pts[-1]+d*L/(n-1))
    return np.array(pts)
def at(pts,t):
    x=t*(len(pts)-1);i=min(int(x),len(pts)-2);return pts[i]+(pts[i+1]-pts[i])*(x-i),norm(pts[i+1]-pts[i])

# ---------------- skeleton ----------------
H=P['H'];wood=[];tufts=[]            # wood: dict(p,r,kind,phase); tufts: pos,dir,size,phase
trunk=path(np.zeros(3),norm(np.array([U(-1,1)*P['lean'],U(-1,1)*P['lean'],1])),H*.97,26,.0,P['wob'])
trunk[:,2]*=H*.97/trunk[-1,2]
tt=np.linspace(0,1,26);tr=P['r0']*((1-tt)**.85*.93+.035)
wood.append(dict(p=trunk,r=tr,kind='trunk',ph=0,lv=0))
stems=[(trunk,tr,0.)]
for k in range(P['stems']-1):          # secondary leaders forking off the trunk
    f=U(*P['fork']);q,_=at(trunk,f);az=k*2.4+U(0,1);r=np.interp(f,tt,tr)
    s=path(q,norm(np.array([np.cos(az)*P['spread'],np.sin(az)*P['spread'],1.])),H*(1-f)*U(.88,1.04)*P['stemlen'],16,.9,P['wob']);rr=r*.62*((1-np.linspace(0,1,16))**.85*.93+.05)
    wood.append(dict(p=s,r=rr,kind='limb',ph=U(0,1),lv=0));stems.append((s,rr,f))
cx,cy=zip(*P['crown'])
def tuft(p,d,s,ph):
    if p[2]<.30: d=norm(d)*[1,1,.3]+UP*.55;p=np.array([p[0],p[1],max(p[2],.12)])   # keep skirts above grade
    tufts.append((p,norm(d),s,ph))
def limb(p,d,L,r,ph,h,cf):
    n=9;ls=P.get('lowsweep',.8);us=P['upsweep']*(ls+(1-ls)*min(1,cf*2.2));cs=P['card']*(1-.30*max(0,cf-.6)/.4)
    m=path(p,d,L,n,us,.07,.22);t=np.linspace(0,1,n);wood.append(dict(p=m,r=r*(1-t)**.8*.9+.007,kind='limb',ph=ph,lv=1))
    az0=U(0,6.28);k=max(3,int(L/.24*P['dens']))
    for j in range(k):                                    # sub-limbs, each its own plume
        f0=P.get('inner',.28);f=f0+(.98-f0)*(j+U(0,.9))/k;q,ax=at(m,f);x=perp(ax);x=rot(x,ax,az0+j*2.4)
        dd=norm(ax*.75+x*.85+UP*.28);l=L*(.40-.20*f)*U(.7,1.35)+.14
        c=path(q,dd,l,5,us*.9,.09);wood.append(dict(p=c,r=np.linspace(max(.007,r*.34*(1-f*.6)),.004,5),kind='twig',ph=ph,lv=2))
        for g in np.arange(.35,1.01,.22/max(l,.23)): qq,a2=at(c,min(g,.999));tuft(qq,a2+UP*.25,cs*U(.75,1.1),ph)
    for g in np.linspace(.72,1,3): qq,a2=at(m,min(g,.999));tuft(qq,a2+UP*.45,cs*U(.85,1.15),ph)
for i in range(P['limbs']):
    f=(i+U(.0,1))/P['limbs'];st,sr,f0=stems[0] if i%P['stems']==0 or f<.25 else stems[rng.integers(len(stems))]
    hh=P['h0']+(1-P['h0'])*f**.92*.985
    zs=st[:,2]/H;hh=max(hh,zs[0]+.02)
    if hh>zs[-1]: hh=U(.5,.98)*zs[-1]
    q=np.array([np.interp(hh,zs,st[:,a]) for a in range(3)]);r=np.interp(hh,zs,sr)
    cf=(hh-P['h0'])/(1-P['h0']);L=np.interp(cf,cx,cy)*U(.68,1.10)
    if st is not trunk: L*=.72
    if rng.random()<P['leaders']: L*=P['leadmul']
    az=i*2.39996+U(-.45,.45);el=np.radians(np.interp(cf,[0,1],P['rise'])+U(-9,9))
    out=np.array([np.cos(az),np.sin(az),0])
    if st is not trunk: o2=q-np.array([trunk[0,0],trunk[0,1],q[2]]);out=norm(out+norm(o2)*.8)
    limb(q,out*np.cos(el)+UP*np.sin(el),L,min(r*.55,.012+.026*L),U(0,1),hh,cf)
for st,_,_ in stems:                                      # pointed (or blunt) tops
    for g in np.linspace(.70,1,10):
        q,a=at(st,min(g,.999));tuft(q,a+rng.normal(size=3)*.35*(1.15-g),P['card']*U(.8,1.05)*(1.75-g),U(0,1))
deadtw=[]
for i in range(P['dead']):
    lo=.06 if name!='Full' else .05;hh=U(lo,P['h0']+(.10 if name!='Old' else .16));q=np.array([np.interp(hh,trunk[:,2]/H,trunk[:,a]) for a in range(3)])
    az=i*2.4+U(-.5,.5);el=U(-.15,.45);L=U(.5,1.0)*dict(Full=1.1,Mature=1.5,Old=2.5)[name]
    m=path(q,np.array([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)]),L,9,.25,.16);m[:,2]=np.maximum(m[:,2],.10)
    r=.014+.019*L;wood.append(dict(p=m,r=r*(1-np.linspace(0,1,9))**.7+.004,kind='dead',ph=U(0,1),lv=1))
    for j in range(int(3+L*3)):
        qq,ax=at(m,U(.3,.98));deadtw.append((qq,norm(ax+rng.normal(size=3)*.6),U(.35,.75),0))
print(name,'tufts',len(tufts))

# ---------------- crown occlusion + shading normals ----------------
TP=np.array([t[0] for t in tufts]);tree=cKDTree(TP)
axis=lambda z:np.array([np.interp(z,trunk[:,2],trunk[:,0]),np.interp(z,trunk[:,2],trunk[:,1]),0])
def outward(p):
    c=axis(p[2]);z0=H*(P['h0']*.6+.25);return norm(np.array([p[0]-c[0],p[1]-c[1],(p[2]-z0)*.55+.25]))
dense=np.percentile([len(x) for x in tree.query_ball_point(TP,.55)],85)
def occl(p,o): return np.clip(1-.85*len(tree.query_ball_point(p+o*.55,.55))/dense,0,1)
TI=[(outward(t[0]),) for t in tufts];AOc=np.array([occl(t[0],o[0]) for t,o in zip(tufts,TI)]);AOc=.52+.48*AOc**.7
sm=np.array([AOc[ix].mean() for ix in tree.query_ball_point(TP,.45)]);AOc=.5*AOc+.5*sm

# ---------------- meshing ----------------
def card(b,p,d,x,s,tile,seg,ao,ph,ncen,out,wind,curl):
    u0,u1,v0,v1=B[tile];ou,ov=TILE[tile];d=norm(d);x=norm(x-d*np.dot(x,d));nn=np.cross(x,d)
    vs=np.linspace(0,1,seg+1);W=[(u0-.5),(u1-.5)];taper=np.interp(vs,[0,.35,1],[.55,1,.9]) if seg>1 else np.ones(2)
    vv=[];uv=[]
    for t,w in zip(vs,taper):
        v=v0+(v1-v0)*t
        for e in W: vv.append(p+x*e*w*s+d*v*s+nn*curl*s*t*t);uv.append((ou+(.5+e*w)*.5,ov+v*.5))
    vv=np.array(vv);uv=np.array(uv);F=[[2*i,2*i+1,2*i+3,2*i+2] for i in range(seg)]
    N=norm(norm(vv-ncen)*.75+out*.8+UP*.12)
    tv=np.repeat(vs,2);c=np.stack([np.full(len(vv),wind),np.full(len(vv),ph),tv,ao*(.72+.28*tv)],1)
    b.add(vv,N,np.clip(c,0,1),F,uv[np.array(F)],1)
def build(lod):
    b=Buf();g=np.random.default_rng(99)
    trunkK=[18,10,6][lod];limK=[7,5,3][lod]
    for w in wood:
        k=w['kind']
        if lod>=1 and k=='twig': continue
        if lod==2 and k=='dead' and w['r'][0]<.03: continue
        pts,r=w['p'],w['r'];step=1 if lod==0 else 2 if lod==1 else 4
        if k=='twig': step=2
        ix=np.unique(np.r_[np.arange(0,len(pts),step),len(pts)-1])
        if k=='trunk' and lod==0:                          # extra rings low down for the root flare
            tf=np.r_[np.linspace(0,.16,7)[:-1],np.linspace(.16,1,18)];pts=np.array([at(pts,min(t,.9999))[0] for t in tf]);r=np.interp(tf,tt,r);ix=np.arange(len(pts))
        pts=pts[ix];r=r[ix].copy();K=trunkK if k=='trunk' else (5 if lod==0 and w['lv']==1 else limK) if k!='twig' else 3
        fl=None
        if k=='trunk':
            z=pts[:,2];a=np.arange(K)/K*2*np.pi;ph=rng_fl
            lobes=.5*np.sin(3*a[None]+ph[0]+z[:,None]*.5)+.32*np.sin(5*a[None]+ph[1]-z[:,None]*.7)+.18*np.sin(8*a[None]+ph[2]+z[:,None]*.4)
            fade=np.exp(-z/(H*.35))[:,None];base=np.exp(-np.maximum(z,0)/.20)[:,None]
            fl=1+lobes*(P['flute']*fade+.45*P['flare']*base)+P['flare']*base*.55;pts[0,2]-=.18      # sink below grade
        L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))];circ=2*np.pi*np.maximum(r,.012)
        rep=max(1,round(circ[0]/.75)) if k=='trunk' else 1
        vv=np.r_[0,np.cumsum(np.diff(L)/(2*.5*(circ[1:]+circ[:-1])/rep))]+w['ph']*3
        if k=='dead':
            uvf=lambda i,f,L=L:np.stack([1-(224-10)/2048+f*(224-20)/2048,.01+.48*(L[i]/L[-1])],-1);m=1
        else: uvf=lambda i,f,vv=vv,rep=rep:np.stack([f*rep,vv[i]],-1);m=0
        # wind: R=sway by height, G=branch phase, B=flutter, A=AO
        sway=np.clip(pts[:,2]/H,0,1)**1.5;inner=1 if k=='trunk' else .72
        ao=np.full(len(pts),inner);
        if k=='trunk': ao=np.interp(pts[:,2]/H,[0,P['h0'],P['h0']+.2,1],[.9,.9,.55,.5])
        c=np.stack([sway,np.full(len(pts),w['ph']),0*sway,ao],1);tube(b,pts,r,K,c,m,uvf,fl)
    frac=[1,.68,.42][lod];scl=[1,1.25,1.65][lod];ncards=[4,3,2][lod];seg=[2,1,1][lod]
    for i,((p,d,s,ph),(out,)) in enumerate(zip(tufts,TI)):
        if keep[i]>frac: continue
        x0=perp(d);a0=g.uniform(0,6.28);cen=p-out*.30
        for j in range(ncards):
            a=a0+j*np.pi*2/ncards+g.uniform(-.3,.3);x=rot(x0,d,a);side=np.cross(x,d)
            dd=norm(d+side*g.uniform(.15,.75)+UP*g.uniform(0,.25));tile=g.choice(3,p=[.46,.26,.28])
            card(b,p-dd*s*.12*scl,dd,x,s*scl*g.uniform(.85,1.12),tile,seg,AOc[i],ph,cen,out,min(1,p[2]/H)**1.5,-g.uniform(.02,.16))
    for q,d,s,ph in deadtw:
        if lod==2: break
        for j in range(2 if lod==0 else 1):
            card(b,q,d,rot(perp(d),d,j*1.6+q[0]*9),s,3,1,.8,ph,q-UP,UP,min(1,q[2]/H)**1.5,0)
    return b
rng_fl=rng.uniform(0,6.28,3);keep=rng.permutation(len(tufts))/len(tufts)

s=reset()
def img(f,raw=False):
    im=bpy.data.images.load(f'{TEX}/{f}',check_existing=True)
    if raw: im.colorspace_settings.name='Non-Color'
    return im
def material(nm,alb,nrm,foliage,mode='lit'):
    m=bpy.data.materials.new(nm);nt=m.node_tree;N=nt.nodes.new;L=nt.links.new;nt.nodes.clear()
    o=N('ShaderNodeOutputMaterial');t=N('ShaderNodeTexImage');t.image=img(alb)
    vc=N('ShaderNodeVertexColor');vc.layer_name='Col'
    ml=N('ShaderNodeVectorMath');ml.operation='SCALE';L(t.outputs[0],ml.inputs[0]);L(vc.outputs['Alpha'],ml.inputs['Scale'])
    if mode=='lit':
        p=N('ShaderNodeBsdfPrincipled');p.inputs['Roughness'].default_value=.85;p.inputs['Specular IOR Level'].default_value=.25;L(ml.outputs[0],p.inputs['Base Color']);sh=p.outputs[0]
        if not foliage:
            n=N('ShaderNodeTexImage');n.image=img(nrm,True);nm_=N('ShaderNodeNormalMap');L(n.outputs[0],nm_.inputs['Color']);L(nm_.outputs[0],p.inputs['Normal'])
        else:
            tr=N('ShaderNodeBsdfTranslucent');L(ml.outputs[0],tr.inputs[0]);mx=N('ShaderNodeMixShader');mx.inputs[0].default_value=.22;L(p.outputs[0],mx.inputs[1]);L(tr.outputs[0],mx.inputs[2]);sh=mx.outputs[0]
    else:                        # 'sky': diffuse only, lit by a white dome, for the billboard bake
        p=N('ShaderNodeBsdfDiffuse');L(ml.outputs[0],p.inputs[0]);sh=p.outputs[0]
    if foliage:
        tp=N('ShaderNodeBsdfTransparent');mx=N('ShaderNodeMixShader');gt=N('ShaderNodeMath');gt.operation='GREATER_THAN';gt.inputs[1].default_value=.4
        L(t.outputs[1],gt.inputs[0]);L(gt.outputs[0],mx.inputs[0]);L(tp.outputs[0],mx.inputs[1]);L(sh,mx.inputs[2]);sh=mx.outputs[0]
    L(sh,o.inputs[0]);return m
def pair(mode='lit',sfx=''): return [material('WJ_Bark'+sfx,'WJ_Bark_Albedo.png','WJ_Bark_Normal.png',False,mode),material('WJ_Foliage'+sfx,'WJ_Foliage_Albedo.png','WJ_Foliage_Normal.png',True,mode)]
mats=pair();obs=[]
for l in range(3):
    b=build(l);obs.append(b.mesh(f'WJ_{name}_LOD{l}',mats));print(f'{name} LOD{l} tris',b.tris())
s.cycles.transparent_max_bounces=24;s.cycles.max_bounces=3;s.cycles.use_denoising=True
co=np.concatenate([v for v in [np.array([x.co for x in obs[0].data.vertices])]])
R=max(abs(co[:,:2]).max(),.1)*1.02;top=co[:,2].max()*1.01;print(name,'height %.2f width %.2f'%(top,2*R))

if '--preview-only' not in sys.argv:
    # ------------- billboard bake: 2 orthographic views side by side -------------
    from mathutils import Vector
    for o in obs[1:]: o.hide_render=True
    S=max(2*R,top);res=1024;sheet={}
    cam=None
    s.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=BILL_GAIN
    bpy.ops.mesh.primitive_plane_add(size=80);fl=bpy.context.object;fl.visible_camera=False      # blocks light from below
    fl.data.materials.append(bpy.data.materials.new('floor'));fl.data.materials[0].node_tree.nodes['Principled BSDF'].inputs[0].default_value=(.05,.05,.04,1)
    for mode in ('sky',):
        for i,mm in enumerate(pair(mode,mode)): obs[0].data.materials[i]=mm
        row=[]
        for loc in ((0,-30,top/2),(30,0,top/2)):
            ortho(s,loc,(0,0,top/2),S,res,res);f=f'/tmp/wj_{name}_{mode}.png';s.cycles.use_denoising=False
            render(s,f,32);row.append(np.asarray(Image.open(f))/255.);os.remove(f)
        a=np.concatenate(row,1);a[...,3]=np.clip((a[...,3]-.15)/.5,0,1);sheet[mode]=dilate(a,.5)
    sv=lambda a,f:Image.fromarray((np.clip(a,0,1)*255+.5).astype('u1')).save(f'{TEX}/{f}')
    bpy.data.objects.remove(fl);sv(sheet['sky'],f'WJ_{name}_Billboard_Albedo.png')
    for i,mm in enumerate(mats): obs[0].data.materials[i]=mm
    b=Buf();h=S/2
    for k,ax,fl in ((0,np.array([1.,0,0]),0),(1,np.array([0,1.,0]),0),(0,np.array([-1.,0,0]),1),(1,np.array([0,-1.,0]),1)):   # separate back faces, mirrored
        v=np.array([-ax*h+UP*(top/2-h),ax*h+UP*(top/2-h),ax*h+UP*(top/2+h),-ax*h+UP*(top/2+h)]);nn=np.cross(ax,UP);v=v+nn*.01;a,c=(k*.5,k*.5+.5) if not fl else (k*.5+.5,k*.5)
        z=np.clip(v[:,2]/top,0,1);b.add(v,np.tile(norm(nn*.45+UP*.9),(4,1)),np.stack([z**1.5,0*z,0*z,0*z+1],1),[[0,1,2,3]],np.array([[(a,0),(c,0),(c,1),(a,1)]]),0)
    bm=material(f'WJ_{name}_Billboard',f'WJ_{name}_Billboard_Albedo.png',None,True)
    obs.append(b.mesh(f'WJ_{name}_LOD3',[bm]))
    bpy.ops.object.select_all(action='DESELECT')
    root=bpy.data.objects.new(f'WJ_{name}',None);s.collection.objects.link(root)
    for o in obs: o.parent=root;o.hide_render=False
    bpy.ops.export_scene.fbx(filepath=f'{OUT}/Models/WJ_{name}.fbx',object_types={'EMPTY','MESH'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',axis_up='Y',bake_space_transform=True,mesh_smooth_type='OFF',colors_type='SRGB',use_tspace=False,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    if '--no-blend' not in sys.argv: bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/generator/WJ_{name}.blend')
