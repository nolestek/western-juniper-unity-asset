"""Usage: python make_tree.py <variant> [--preview-only]
Builds LOD0-2 meshes + baked billboard LOD3, exports one FBX per variant, renders a preview."""
import bpy, sys, numpy as np, os, math
from PIL import Image
from scipy.spatial import cKDTree
from common import *
from loose import groups

# ---- Tuning knobs (metres). Crowns are built from separate rounded foliage masses ("lobes"), not limbs on a pole.
# trunk: (height, x, y) control points | c, rad: crown envelope centre and radii | n, lobe: mass count and radius range
# gap: spacing between masses (higher = more sky) | clear: lowest bough | extra: hand-placed masses (x, y, z, r)
# vase: >0 narrows the crown towards its base | dead: bare lower limbs | snag: bare dead top, metres above the live crown
V={
 'Round':    dict(berry=0.28,seed=3, H=9.0,r0=.33,trunk=[(0,0,0),(2.5,.15,.1),(5,-.2,.25),(8,.25,.1)],c=(.1,.1,5.3),rad=(3.3,2.9,3.3),n=30,lobe=(.75,1.25),gap=.92,
                  clear=1.3,stems=2,vase=.0,dead=6,flute=.2,flare=.6,twist=.3,extra=[(-2.9,.3,2.3,.95),(2.2,-1.4,2.0,.8)]),
 'Umbrella': dict(berry=0.06,seed=12,H=7.6,r0=.37,trunk=[(0,0,0),(1.4,.25,0),(2.8,-.05,.2),(5.6,.6,.2)],c=(.5,.2,5.4),rad=(4.0,3.5,1.7),n=30,lobe=(.7,1.15),gap=.88,
                  clear=2.5,stems=4,vase=.35,dead=6,flute=.34,flare=.55,twist=1.3,extra=[]),
 'Open':     dict(berry=0.16,seed=26,H=7.0,r0=.38,trunk=[(0,0,0),(1.8,-.1,.1),(3.6,.2,-.1),(5.8,.1,.2)],c=(.2,0,5.0),rad=(3.7,3.4,1.5),n=20,lobe=(.65,1.1),gap=1.0,
                  clear=1.7,stems=3,vase=.2,dead=22,flute=.32,flare=.6,twist=.8,extra=[(-3.5,.3,2.9,.85),(-2.9,-.6,2.4,.6),(3.2,.8,3.3,.7)]),
 'Mound':    dict(berry=0.45,seed=41,H=5.8,r0=.27,trunk=[(0,0,0),(1.5,.2,0),(3,.1,.3),(5,-.3,.2)],c=(.2,0,2.2),rad=(3.3,2.8,2.9),n=48,lobe=(.65,1.3),gap=.80,
                  clear=.25,dens=.62,stems=4,vase=.0,dead=3,flute=.15,flare=.4,twist=.2,extra=[(3.0,-.5,.6,.8),(-3.0,.6,.7,.9),(.6,-2.3,.6,.85),(-1.2,-2.0,.65,.75),(1.0,2.3,.6,.8),(-1.3,2.2,.7,.8)]),
 'Windswept':dict(seed=52,H=5.2,r0=.29,trunk=[(0,0,0),(.8,.35,.05),(1.8,1.0,0),(4,2.1,.1)],c=(1.7,0,3.3),rad=(4.1,2.9,1.5),n=26,lobe=(.55,1.0),gap=.95,
                  clear=.7,stems=5,vase=.75,dead=12,flute=.28,flare=.5,twist=.9,extra=[(-2.3,.4,2.6,.6)]),
 'Snag':     dict(berry=0.05,seed=63,H=10.2,r0=.38,trunk=[(0,0,0),(3,-.25,.1),(6,.2,-.15),(8.6,-.05,.05),(9.5,.18,.12),(10.2,.12,.35)],c=(.1,0,5.4),rad=(2.7,2.5,3.6),n=19,lobe=(.65,1.15),gap=1.22,
                  clear=1.6,stems=2,vase=.0,dead=14,flute=.26,flare=.6,twist=.6,snag=1.3,extra=[(2.9,.5,3.2,.9),(-1.6,1.2,8.0,.75)]),
 # Dense forms: prof = [(height fraction, crown radius)] outlines the crown, sq > 1 turns masses into upright plumes.
 'Broad':    dict(seg=1,ts=.88,core=3,berry=0.62,seed=74,H=8.4,r0=.30,trunk=[(0,0,0),(2,.1,.1),(5,-.15,.1),(8,.3,0)],c=(.1,0,3.3),rad=(4.0,3.7,4.4),n=84,lobe=(.52,.98),gap=.78,sq=1.25,spk=.36,dens=1.08,
                  skirt=13,leaders=[(-1.7,-.4,6.6,.75),(1.5,-.5,7.0,.75),(-.2,-1.7,5.9,.75),(.3,1.8,6.2,.8)],prof=[(0,3.5),(.12,3.75),(.28,3.5),(.48,2.85),(.68,2.0),(.85,1.15),(1,.3)],clear=.2,stems=4,vase=.0,dead=3,flute=.15,flare=.4,twist=.2,
                  extra=[(.3,0,8.0,.42),(.15,.2,7.35,.62),(-.45,-.3,6.7,.62),(.75,-.25,6.5,.62),(2.8,.2,3.4,.65),(2.3,-.7,5.0,.75),(2.2,-.5,5.8,.5),(-2.4,-.3,4.9,.8),(-1.3,.4,6.2,.7),(-3.0,-.5,3.1,.7),(1.0,-3.3,1.6,.8),(.9,-3.1,2.6,.55)]),
 'Dome':     dict(seg=1,ts=.88,core=3,berry=0.10,seed=85,H=8.8,r0=.36,trunk=[(0,0,0),(2,-.1,.1),(5,.2,.2),(8,0,.1)],c=(0,0,4.3),rad=(3.5,3.2,4.5),n=76,lobe=(.65,1.10),gap=.78,sq=1.1,spk=.28,dens=1.12,
                  skirt=9,prof=[(0,2.9),(.12,3.1),(.40,3.1),(.62,2.7),(.80,1.95),(.92,1.1),(1,.4)],clear=.5,stems=3,vase=.0,dead=5,flute=.2,flare=.5,twist=.3,
                  extra=[(-.2,0,8.1,.8),(-.9,-.4,7.3,.85),(.8,.3,7.2,.85),(3.5,-.5,1.2,.8),(4.0,-.5,2.4,.72),(4.15,-.45,3.6,.62),(4.15,-.4,4.7,.50),(4.1,-.4,5.6,.38),(4.1,-.35,6.3,.28)]),
 'Spire':    dict(seg=1,ts=.88,core=3,berry=0.34,seed=96,H=11.4,r0=.36,trunk=[(0,0,0),(3,.15,-.1),(7,-.15,.1),(11,.1,0)],c=(0,0,5.6),rad=(2.6,2.4,5.6),n=68,lobe=(.55,1.0),gap=.80,sq=1.3,spk=.34,dens=1.15,
                  prof=[(0,1.5),(.14,2.4),(.32,2.6),(.55,2.15),(.75,1.45),(.90,.8),(1,.3)],leaders=[(-1.1,.2,8.6,.7),(.9,-.7,9.2,.7)],clear=.55,stems=3,vase=.0,dead=8,flute=.22,flare=.55,twist=.4,
                  extra=[(.1,0,10.8,.45),(.05,.1,9.9,.7),(2.0,-.5,5.6,.8),(2.05,-.5,6.7,.65),(2.0,-.45,7.6,.45),(-2.3,.5,3.3,.8)]),
 # leaders = [(x, y, top height, base radius)]: extra pointed tops, each a stack of masses shrinking upwards.
 'Column':   dict(seg=1,ts=.88,core=3,berry=.12,seed=107,H=10.2,r0=.30,trunk=[(0,0,0),(3,.1,.1),(7,-.1,.1),(10,.1,0)],c=(0,0,4.9),rad=(2.4,2.2,5.1),n=68,lobe=(.50,.90),gap=.76,sq=1.35,spk=.38,dens=1.2,
                  skirt=8,prof=[(0,1.9),(.10,2.25),(.35,2.05),(.60,1.55),(.80,.95),(1,.25)],clear=.3,stems=3,vase=.0,dead=3,flute=.18,flare=.45,twist=.3,
                  leaders=[(.1,0,10.3,.85),(1.15,-.4,7.7,.7),(-1.2,-.3,6.5,.7),(.2,1.3,7.0,.7)],extra=[]),
 'Twin':     dict(seg=1,ts=.88,core=3,berry=.22,seed=118,H=9.6,r0=.36,trunk=[(0,0,0),(1.5,-.2,0),(5,-.9,.1),(9.4,-1.1,0)],c=(0,0,4.0),rad=(3.4,3.0,4.6),n=80,lobe=(.52,.95),gap=.76,sq=1.3,spk=.36,dens=1.15,
                  skirt=11,prof=[(0,2.9),(.10,3.25),(.30,3.0),(.50,2.3),(.66,1.4),(.8,.6),(1,.2)],clear=.35,stems=4,vase=.0,dead=4,flute=.2,flare=.45,twist=.3,
                  leaders=[(-1.1,0,9.7,.95),(1.35,-.2,8.2,.9),(.3,-1.6,6.4,.75),(2.5,.3,5.2,.7),(-2.5,-.3,5.6,.7),(0,1.7,7.0,.8)],extra=[]),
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
TONE=((.80,.86,.92),(1.18,1.13,1.02))   # cool dark mass -> warm light mass
FILL,LONE=1.75,3       # see 'sprays that look adrift' below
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
H=P['H'];wood=[];tufts=[]            # wood: dict(p,r,kind,phase); tufts: pos,dir,size,phase,centre of its mass
def smooth(cp,n):                      # Catmull-Rom through control points
    cp=np.array(cp,float);q=np.vstack([2*cp[0]-cp[1],cp,2*cp[-1]-cp[-2]]);o=[]
    for t in np.linspace(0,len(cp)-1-1e-6,n):
        i=int(t);f=t-i;a,b,c,d=q[i:i+4];o.append(.5*((2*b)+(c-a)*f+(2*a-5*b+4*c-d)*f*f+(3*b-a-3*c+d)*f**3))
    return np.array(o)
def bez(a,b,c,n,wob):
    t=np.linspace(0,1,n)[:,None];p=(1-t)**2*a+2*t*(1-t)*b+t*t*c
    w=np.cumsum(rng.normal(size=(n,3)),0)*wob;w-=w[0]+(w[-1]-w[0])*t;return p+w
trunk=smooth([(x,y,z) for z,x,y in P['trunk']],26);TZ=trunk[:,2]
tt=np.linspace(0,1,26);snag=P.get('snag',0)
tr=P['r0']*((1-tt)**.75*.94+(.03 if snag else .06));wood.append(dict(p=trunk,r=tr,kind='trunk',ph=.5,lv=0))
# ---- place the foliage masses ----
C=np.array(P['c'],float);RAD=np.array(P['rad'],float);lobes=[np.array(l,float) for l in P['extra']];tries=0;SQ=np.array([1,1,P.get('sq',.76)])
top_live=H-snag
for x,y,zt,r in P.get('leaders',[]):
    z=zt-.45;k=.25
    while z>.30*zt: lobes.append(np.array([x*(.75+.25*z/zt)+U(-.12,.12),y*(.75+.25*z/zt)+U(-.12,.12),z,k]));k=min(r,k*1.36);z-=k*SQ[2]*U(.85,1.05)
for k in range(P.get('skirt',0)):                      # low masses resting on the ground
    az=(k+U(0,.6))*6.283/P['skirt'];pr=P['prof'][1][1]*U(.60,.80);lobes.append(np.array([np.cos(az)*pr,np.sin(az)*pr*RAD[1]/RAD[0],U(.55,.95),U(.68,.92)]))
while len(lobes)<P['n']+len(P['extra']) and tries<20000:
    tries+=1;d=norm(rng.normal(size=3));f=U(.25,1)**.5;r=U(*P['lobe'])*(1.05-.25*max(0,d[2]))
    q=C+d*RAD*f;h=(q[2]-(C[2]-RAD[2]))/(2*RAD[2])
    if 'prof' in P:                                         # sample the outline, mostly near its surface
        h=U(.03,.97);pr=np.interp(h,*zip(*P['prof']));r=U(*P['lobe'])*(.62+.38*min(1,pr/2.4))
        if rng.random()>pr/max(p[1] for p in P['prof']): continue
        az=U(0,6.283);pr=(pr-.45*r)*(1+.12*np.sin(2*az+P['seed'])+.10*np.sin(3*az+2*P['seed']+h*4))*U(.12,1)**.33
        q=np.array([np.cos(az)*pr+np.interp(h*H,TZ,trunk[:,0]),np.sin(az)*pr*RAD[1]/RAD[0]+np.interp(h*H,TZ,trunk[:,1]),h*H])
    if P['vase']: q[:2]=C[:2]*h+(q[:2]-C[:2])*(1-P['vase']*(1-h)**1.2)+C[:2]*(1-h)*.3
    q[:2]*=1+.10*np.sin(2*np.arctan2(q[1],q[0])+P['seed'])           # lopsided footprint
    if q[2]+.6*r>top_live or q[2]-.55*r<(.05 if P['clear']<.5 else P['clear']): continue
    if any(np.linalg.norm((q-l[:3])*[1,1,.95/SQ[2]])<P['gap']*.62*(r+l[3]) for l in lobes): continue
    lobes.append(np.r_[q,r])
# ---- secondary leaders lean towards the heavier masses ----
stems=[(trunk,tr)];heavy=sorted(lobes,key=lambda l:-l[3]*(1+np.hypot(l[0],l[1])*.2)*(l[2]>C[2]-.4*RAD[2]));used=[]
for l in heavy:
    if len(stems)>=P['stems']: break
    az=np.arctan2(l[1]-C[1]*.5,l[0]-C[0]*.5)
    if any(abs((az-u+np.pi)%(2*np.pi)-np.pi)<1.1 for u in used): continue
    used.append(az);z0=np.clip(P['clear']*U(.75,1.15),.25,l[2]*.6);i=int(np.argmin(abs(TZ-z0)));a=trunk[i];b=a+(l[:3]-a)*[.55,.55,.35]+UP*.15
    st=bez(a,b,l[:3]+UP*l[3]*.2,14,.035);rr=tr[i]*U(.52,.68)*((1-np.linspace(0,1,14))**.7*.88+.12);wood.append(dict(p=st,r=rr,kind='limb',ph=U(0,1),lv=0));stems.append((st,rr))
def fib(n):
    k=np.arange(n)+.5;z=1-2*k/n;a=k*2.39996+U(0,6.28);s=np.sqrt(1-z*z);return np.c_[s*np.cos(a),s*np.sin(a),z]
def tuft(p,d,s,ph,c):
    if p[2]<.30: d=norm(d)*[1,1,.3]+UP*.55;p=np.array([p[0],p[1],max(p[2],.12)])   # keep skirts above grade
    tufts.append((p,norm(d),s,ph,c))
for l in lobes:
    c,r=l[:3],l[3];ph=U(0,1);best=None
    for st,sr in stems:                                    # bough leaves the nearest leader from below the mass
        hd=np.hypot(st[:,0]-c[0],st[:,1]-c[1]);want=c[2]-.42*hd;cost=abs(st[:,2]-want)*1.4+hd+3*np.maximum(0,P['clear']*.8-st[:,2])
        i=int(np.argmin(cost[1:-1]))+1
        if best is None or cost[i]<best[0]: best=(cost[i],st[i],sr[i])
    _,a,ra=best;L=np.linalg.norm(c-a);m=bez(a,a+(c-a)*[.62,.62,.22]+UP*U(-.05,.15)*L,c+UP*r*.15,8,.05*min(1,L/2))
    wood.append(dict(p=m,r=min(ra*.62,.018+.024*L)*((1-np.linspace(0,1,8))**.7*.8+.2),kind='limb',ph=ph,lv=1))
    n=int(60*r*r*P.get('dens',1))+12;dirs=norm(fib(n)+rng.normal(size=(n,3))*.22);lump=rng.normal(size=(3,3));lp=rng.uniform(0,6.28,3)
    first=len(tufts)
    for j,d in enumerate(dirs):
        if d[2]<-.42 and rng.random()<.90: continue         # undersides are bare
        rr=r*(1+.13*np.sin(d@lump.T*2.2+lp).sum())*U(.80,1.04);q=c+d*SQ*rr*.74
        if any(np.linalg.norm((q-o[:3])/SQ)<.62*o[3] for o in lobes if o is not l): continue
        spike=rng.random()<P.get('spk',.20);up=1.15 if spike else .50
        tuft(q+d*(.10*r if spike else 0),d*[1,1,.8]+UP*up+rng.normal(size=3)*.18,(U(.58,.78) if spike else U(.38,.58))*P.get('ts',1),ph,c-UP*r*.12)
    shell=list(range(first,len(tufts)))
    for j in range(int(P.get('core',9)*r*r)+(4 if 'prof' not in P else 1)):                           # fill the core so masses aren't hollow
        d=norm(rng.normal(size=3));tuft(c+d*SQ*r*U(.05,.42)-UP*.08*r,d*.6+UP*.7,U(.45,.65),ph,c-UP*r*.3)
    for f in np.arange(max(.45,1-1.5/L),.9,.16/max(L,.5)):   # foliage running back along the bough
        q,ax=at(m,f);tuft(q+rng.normal(size=3)*.07,ax*.35+UP*.7+rng.normal(size=3)*.45,U(.34,.52),ph,q-UP*.35)
    for d in fib(max(5,int(7*r))):                          # twigs carrying the mass
        if d[2]<-.55: continue
        q,_=at(m,U(.6,.95));e=c+d*SQ*r*.74
        if shell: k=min(shell,key=lambda k:np.linalg.norm(tufts[k][0]-e));shell.remove(k);e=tufts[k][0]+0
        else: k=None
        wood.append(dict(tgt=k,p=bez(q,(q+e)/2+UP*.08*r,e,4,.02),r=np.linspace(.018,.005,4),kind='twig',ph=ph,lv=2))
for x,y,zt,r in P.get('leaders',[]):                    # each top ends in a few thin upright sprays
    for j in range(7): tuft(np.array([x+U(-.09,.09),y+U(-.09,.09),zt-.50+j*.07]),UP*1.6+rng.normal(size=3)*.30,U(.42,.62),.5,np.array([x,y,zt-1.]))
# ---- sprays that look adrift even when a twig holds them: fill thin exposed masses, drop lone stragglers ----
g2=np.random.default_rng(P['seed']+1000);bare=0
if 'prof' in P:
    LB=np.array(lobes)
    for l in LB:
        c,r=l[:3],l[3];backing=((np.linalg.norm(LB[:,:3]-c,axis=1)<1.55)*LB[:,3]**2).sum()      # foliage backing this mass up
        if backing>FILL or c[2]<.9: continue
        bare+=1;q=np.array([t[0] for t in tufts]);ph=tufts[int(np.argmin(np.linalg.norm(q-c,axis=1)))][3]
        for d in fib(int(16+34*r*r)):
            d=norm(d+g2.normal(size=3)*.2)
            if d[2]<-.5: continue
            tuft(c+d*SQ*r*g2.uniform(.25,.62),d*[1,1,.7]+UP*.8+g2.normal(size=3)*.18,g2.uniform(.46,.66),ph,c-UP*r*.2)
Q=np.array([t[0] for t in tufts]);live=np.ones(len(Q),bool)
for _ in range(4):
    ii=np.where(live)[0];cnt=np.array([len(x)-1 for x in cKDTree(Q[ii]).query_ball_point(Q[ii],.42)]);low=cnt<LONE
    if not low.any(): break
    live[ii[low]]=False
tufts[:]=[t for t,k in zip(tufts,live) if k];wood[:]=[w for w in wood if w.get('tgt') is None or live[w['tgt']]]
print(name,'filled',bare,'thin masses, dropped',int((~live).sum()),'lone sprays')
deadtw=[]
def deadlimb(q,d,L):
    m=path(q,d,L,9,U(-.1,.45),.20);m[:,2]=np.maximum(m[:,2],.10);r=.016+.022*L
    wood.append(dict(p=m,r=r*(1-np.linspace(0,1,9))**.7+.004,kind='dead',ph=U(0,1),lv=1))
    for j in range(int(3+L*3)):
        qq,ax=at(m,U(.3,.98));deadtw.append((qq,norm(ax+rng.normal(size=3)*.6),U(.35,.75),0))
lo,hi=(.35,max(1.0,C[2]-.72*RAD[2]))
for i in range(P['dead']):
    z=lo+(hi-lo)*U(.15,1)**.8;q=np.array([np.interp(z,TZ,trunk[:,a]) for a in range(3)]);az=i*2.4+U(-.6,.6);el=U(-.15,.5)
    deadlimb(q,np.array([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)]),U(.5,1)*min(3.0,.78*RAD[0]))
if snag:
    for i in range(11): q,_=at(trunk,U(.80,.985));az=i*2.4;deadlimb(q,np.array([np.cos(az),np.sin(az),U(.5,1.4)]),U(.6,1.5))
print(name,'masses',len(lobes),'tufts',len(tufts))

# ---------------- crown occlusion + shading normals ----------------
TP=np.array([t[0] for t in tufts]);tree=cKDTree(TP)
axis=lambda z:np.array([np.interp(z,trunk[:,2],trunk[:,0]),np.interp(z,trunk[:,2],trunk[:,1]),0])
def outward(p):
    return norm((p-C)/RAD+UP*.25)
dense=np.percentile([len(x) for x in tree.query_ball_point(TP,.55)],85)
def occl(p,o): return np.clip(1-.85*len(tree.query_ball_point(p+o*.55,.55))/dense,0,1)
TI=[(outward(t[0]),) for t in tufts];AOc=np.array([occl(t[0],o[0]) for t,o in zip(tufts,TI)]);AOc*=np.array([.60+.40*np.clip((t[0][2]-t[4][2])/.9+.5,0,1) for t in tufts]);AOc=.52+.48*AOc**.8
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
    N=norm(norm(vv-ncen)*1.0+out*.35+UP*.10)
    tv=np.repeat(vs,2);c=np.stack([np.full(len(vv),wind),np.full(len(vv),ph),tv,ao*(.72+.28*tv)],1)
    b.add(vv,N,np.clip(c,0,1),F,uv[np.array(F)],1)
def build(lod):
    b=Buf();g=np.random.default_rng(99);root=[]           # root: (point where it should join wood, tuft index) per part added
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
            lobes=.5*np.sin(3*a[None]+ph[0]+z[:,None]*(.5+P['twist']))+.32*np.sin(5*a[None]+ph[1]+z[:,None]*(P['twist']*1.6-.3))+.18*np.sin(8*a[None]+ph[2]+z[:,None]*(.4+P['twist']*2.4))
            fade=np.exp(-z/(H*.45))[:,None];base=np.exp(-np.maximum(z,0)/.20)[:,None]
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
        if k=='trunk': ao=np.interp(pts[:,2],[0,C[2]-RAD[2],C[2]-.3*RAD[2],top_live,top_live+.3],[.92,.88,.62,.6,.95])
        c=np.stack([sway,np.full(len(pts),w['ph']),0*sway,ao],1);tube(b,pts,r,K,c,m,uvf,fl);root.append((pts[0],None))
    frac=[1,.68,.42][lod];scl=[1,1.25,1.65][lod];ncards=[4,3,2][lod];seg=[P.get('seg',2),1,1][lod]
    for i,((p,d,s,ph,lc),(out,)) in enumerate(zip(tufts,TI)):
        if keep[i]>frac: continue
        x0=perp(d);a0=g.uniform(0,6.28);cen=lc
        for j in range(ncards):
            a=a0+j*np.pi*2/ncards+g.uniform(-.3,.3);x=rot(x0,d,a);side=np.cross(x,d)
            dd=norm(d+side*g.uniform(.15,.75)+UP*g.uniform(0,.25));tile=g.choice(3,p=[.60*(1-bw[i]),bw[i],.40*(1-bw[i])])
            card(b,p-dd*s*.12*scl,dd,x,s*scl*g.uniform(.85,1.12),tile,seg,AOc[i],ph,cen,out,min(1,p[2]/H)**1.5,-g.uniform(.02,.16));root.append((p-dd*s*scl*(.12-B[tile][2]),i))
    for q,d,s,ph in deadtw:
        if lod==2: break
        for j in range(2 if lod==0 else 1):
            card(b,q-norm(d)*B[3][2]*s,d,rot(perp(d),d,j*1.6+q[0]*9),s,3,1,.8,ph,q-UP,UP,min(1,q[2]/H)**1.5,0);root.append((q,None))
    attach(b,root,lod,seg);return b
def attach(b,root,lod,seg):
    """Join every group of foliage or wood that doesn't reach the trunk to the nearest wood that does."""
    g=np.random.default_rng(7);n0=0
    for it in range(9):
        own=np.repeat(np.arange(len(b.f)),[len(x) for x in b.f]);mt=np.concatenate(b.m)
        fl,tr,pts,pf=groups(np.concatenate(b.v),np.concatenate(b.f),np.concatenate(b.uv),mt,A/255.,(.014,.036,.072)[lod],40 if lod==0 else 26)
        bad=[l for l in np.unique(fl) if l!=tr]
        if not bad: break
        woody=np.array([root[k][1] is None for k in range(len(root))])[own]      # bark, dead limbs and connectors, not sprays
        wp=pts[(fl[pf]==tr)&woody[pf]];kd=cKDTree(wp)
        for l in bad:
            ks=np.unique(own[fl==l]);dist,ix=kd.query(np.array([root[k][0] for k in ks]));j=int(dist.argmin());e,ti=root[ks[j]];a=wp[ix[j]];L=dist[j];n0+=1
            if it>2:                                                 # root point missed the leaf itself: aim at the nearest leaf surface
                q=pts[fl[pf]==l];dq,iq=kd.query(q);j=int(dq.argmin());e=q[j];a=wp[iq[j]];L=dq[j]
            n=2 if lod==2 or L<.16 else 3;d=norm(e-a+1e-6);t=np.linspace(0,1,n)[:,None];p=a+(e+d*.03-a)*t;p[1:-1]-=UP*.07*L
            rr=np.linspace(.008+.010*min(L,1),.006,n)*[1,1.35,1.9][lod];ph=tufts[ti][3] if ti is not None else .5
            tube(b,p,rr,3,np.stack([np.clip(p[:,2]/H,0,1)**1.5,np.full(n,ph),0*p[:,2],np.full(n,.72)],1),0,lambda i,f,L=L:np.stack([f,i*L*.7],-1));root.append((a,None))
            if L>[.30,.45,.60][lod] and ti is not None and it<3:                             # clothe long bare links with small sprays
                for u in np.arange(.35,.9,.22/L*(1+lod)):
                    q=a+(e-a)*u;dd=norm(d*.6+UP*.5+g.normal(size=3)*.45);s=.36*[1,1.25,1.65][lod]
                    for x in range(2): card(b,q-dd*s*B[0][2],dd,rot(perp(dd),dd,x*1.6+u*9),s,2 if x else 0,1,AOc[ti],ph,tufts[ti][4],outward(q),min(1,q[2]/H)**1.5,-.05);root.append((q,ti))
    print(f'{name} LOD{lod} joined',n0,'groups; still loose',len(bad))
# berries: share of berried sprays, patchy from mass to mass (most trees are either laden or nearly bare)
bw=np.array([np.clip(P.get('berry',.1)*(.45+1.1*((t[3]*7.31)%1)),0,.92) for t in tufts])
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
    if foliage and 'Billboard' not in nm:
        sp=N('ShaderNodeSeparateColor');L(vc.outputs['Color'],sp.inputs[0]);cr=N('ShaderNodeGamma');cr.inputs[1].default_value=1/2.2;L(vc.outputs['Color'],cr.inputs[0]);L(cr.outputs[0],sp.inputs[0])
        tm=N('ShaderNodeMix');tm.data_type='RGBA';tm.inputs[6].default_value=(*TONE[0],1);tm.inputs[7].default_value=(*TONE[1],1);L(sp.outputs[1],tm.inputs[0])
        mm=N('ShaderNodeVectorMath');mm.operation='MULTIPLY';L(t.outputs[0],mm.inputs[0]);L(tm.outputs[2],mm.inputs[1]);L(mm.outputs[0],ml.inputs[0])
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
