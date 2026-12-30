"""Finds foliage that isn't joined to the tree.
Usage: python loose.py <variant> [...]   checks the exported FBX files, every mesh LOD, two ways:
  3D   groups of visible leaf/wood surface more than EPS[lod] from anything that leads back to the trunk
  view separate islands in the silhouette, from 12 directions (LOD0 only); catches links too thin to see"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
EPS=(.025,.04,.08)             # metres per LOD; a wider gap counts as loose (LOD1/2: about 1.6 px at 1080p where that LOD appears)
_cache={}
def _texels(alpha,uvq,n):
    """Visible sample points of a card in its own (s,t) space, from the alpha channel."""
    h,w=alpha.shape;g=(np.arange(n)+.5)/n;s,t=np.meshgrid(g,g);s=s.ravel();t=t.ravel()
    W=np.stack([(1-s)*(1-t),s*(1-t),s*t,(1-s)*t],1);uv=W@uvq
    ok=alpha[np.clip(((1-uv[:,1])*h).astype(int),0,h-1),np.clip((uv[:,0]*w).astype(int),0,w-1)]>.4
    return W[ok]
def groups(v,f,uv,mat,alpha,eps,n=26):
    """v verts, f quads, uv per corner, mat 0 bark / 1 foliage. Returns (label per face, trunk label, points, face of point)."""
    pts=[];own=[]
    used,inv=np.unique(f,return_inverse=True);inv=inv.reshape(f.shape)     # faces sharing vertices are joined
    E=[np.stack([inv[:,0],inv[:,k]],1) for k in(1,2,3)];E=np.concatenate(E);nv=len(used)
    _,cv=connected_components(coo_matrix((np.ones(len(E)),(E[:,0],E[:,1])),(nv,nv)),False);part=cv[inv[:,0]]
    for i in range(len(f)):
        q=v[f[i]]
        if mat[i]==1 and np.ptp(uv[i],0).max()>.05:
            k=(n,)+tuple(uv[i].round(4).ravel())
            if k not in _cache: _cache[k]=_texels(alpha,uv[i],n)
            W=_cache[k]
        else:
            L=max(np.linalg.norm(q[3]-q[0]),np.linalg.norm(q[1]-q[0]));m=max(2,int(L/(.03 if n<40 else .015))+1);a=np.linspace(0,1,m);W=np.concatenate([np.stack([(1-a)*(1-b),(1-a)*b,a*b,a*(1-b)],1) for b in(0,.5,1)])
        pts.append(W@q);own.append(np.full(len(W),i))
    pts=np.concatenate(pts);own=np.concatenate(own);key=part[own]
    np_=int(part.max())+1;link=[];od=np.argsort(pts[:,2]);z=pts[od,2];h=z[0]
    while h<=z[-1]:                                    # thin horizontal slices, overlapping by eps, to keep memory down
        ix=od[np.searchsorted(z,h):np.searchsorted(z,h+.25+eps,'right')];h+=.25
        if len(ix)<2: continue
        pr=cKDTree(pts[ix]).query_pairs(eps,output_type='ndarray');a,b=key[ix[pr[:,0]]],key[ix[pr[:,1]]];d=a!=b
        link.append(np.unique(a[d].astype(np.int64)*np_+b[d]))
    link=np.unique(np.concatenate(link));_,lab=connected_components(coo_matrix((np.ones(len(link)),(link//np_,link%np_)),(np_,np_)),False)
    fl=lab[part];low=np.where(mat==0)[0];trunk=fl[low[np.argmin(v[f[low,0],2])]]
    return fl,trunk,pts,own
def report(v,f,uv,mat,alpha,eps,n):
    fl,tr,pts,own=groups(v,f,uv,mat,alpha,eps,n);out=[]
    for l in np.unique(fl):
        if l!=tr:
            q=pts[fl[own]==l]
            if len(q): out.append((int((fl==l).sum()),q.mean(0).round(2).tolist()))
    return sorted(out,key=lambda x:-x[0])
if __name__=='__main__':
    import sys,os,math,tempfile
    from common import *
    from PIL import Image
    from scipy.ndimage import label,binary_dilation
    alpha=np.asarray(Image.open(f'{TEX}/WJ_Foliage_Albedo.png'))[...,3]/255.;bad=0
    for name in sys.argv[1:]:
        s=reset();bpy.ops.import_scene.fbx(filepath=f'{OUT}/Models/WJ_{name}.fbx');bpy.context.view_layer.update();res=[]
        obs={o.name[-1]:o for o in s.objects if o.type=='MESH'}
        for l in '012':
            o=obs[l];me=o.data;M=np.array(o.matrix_world);nv,nf=len(me.vertices),len(me.polygons)
            v=np.empty(nv*3,'f');me.vertices.foreach_get('co',v);v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3]
            f=np.empty(len(me.loops),'i');me.loops.foreach_get('vertex_index',f);uv=np.empty(len(f)*2,'f');me.uv_layers[0].data.foreach_get('uv',uv);mt=np.empty(nf,'i');me.polygons.foreach_get('material_index',mt)
            assert len(f)==nf*4
            # joined by position: the FBX splits vertices at normal/uv seams
            _,w=np.unique(v.round(4),axis=0,return_inverse=True);w=w.ravel();vv=np.zeros((w.max()+1,3));vv[w]=v
            r=report(vv,w[f].reshape(-1,4),uv.reshape(-1,4,2),mt,alpha,EPS[int(l)],40 if l=='0' else 26);res.append(r)
        o=obs['0'];isl=[]
        for k,x in obs.items(): x.hide_render=k!='0'
        for i,cut in((0,0),(1,1)):
            m=bpy.data.materials.new('m');nt=m.node_tree;nt.nodes.clear();N=nt.nodes.new;L=nt.links.new;out=N('ShaderNodeOutputMaterial');e=N('ShaderNodeEmission');sh=e.outputs[0]
            if cut:
                t=N('ShaderNodeTexImage');t.image=bpy.data.images.load(f'{TEX}/WJ_Foliage_Albedo.png');g=N('ShaderNodeMath');g.operation='GREATER_THAN';g.inputs[1].default_value=.4;L(t.outputs[1],g.inputs[0]);tr=N('ShaderNodeBsdfTransparent');mx=N('ShaderNodeMixShader');L(g.outputs[0],mx.inputs[0]);L(tr.outputs[0],mx.inputs[1]);L(sh,mx.inputs[2]);sh=mx.outputs[0]
            L(sh,out.inputs[0]);o.data.materials[i]=m
        s.cycles.max_bounces=0;s.cycles.transparent_max_bounces=32;s.cycles.use_denoising=False;s.render.threads_mode='FIXED';s.render.threads=2
        fp=tempfile.mktemp('.png');px=1000
        for a in range(12):
            an=a*math.pi/6;ortho(s,(30*math.cos(an),30*math.sin(an),6),(0,0,6),13,px,px);render(s,fp,8)
            A=np.asarray(Image.open(fp))[...,3]>40;lb,n=label(A,np.ones((3,3)));sz=np.bincount(lb.ravel());sz[0]=0;big=sz.argmax()
            for j in range(1,n+1):
                if j!=big and sz[j]>=60: isl.append((a*30,int(sz[j])))      # >= about 10 x 10 cm of leaf
        os.path.exists(fp) and os.remove(fp)
        nn=[len([1 for c in r if c[0]>=2]) for r in res];bad+=sum(len(r) for r in res)+len(isl)
        [print('   ',name,'LOD%d'%i,'cards',c,'at',p) for i,r in enumerate(res) for c,p in r[:3] if len(r)<8]
        print(name,'| 3D loose groups LOD0/1/2:',*[len(r) for r in res],'(2+ cards:',*nn,') | silhouette islands over 12 views:',len(isl),'worst view',max([sum(1 for q in isl if q[0]==a) for a in range(0,360,30)]),flush=True)
    sys.exit(bad>0)
