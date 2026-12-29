"""Shared mesh + render helpers for the western juniper generator."""
import bpy, numpy as np, os, addon_utils
addon_utils.enable('cycles')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.path.join(ROOT,'Unity','WesternJuniper'); TEX=os.path.join(OUT,'Textures')

def norm(v): return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def perp(d):
    a=np.array([0,0,1.]) if abs(d[2])<.9 else np.array([1.,0,0])
    return norm(np.cross(d,a))
def rot(v,axis,a):
    axis=norm(axis); return v*np.cos(a)+np.cross(axis,v)*np.sin(a)+axis*np.dot(axis,v)*(1-np.cos(a))

class Buf:
    """Accumulates geometry. Faces hold per-corner UVs; verts hold normal + RGBA."""
    def __init__(s): s.v=[];s.n=[];s.c=[];s.f=[];s.uv=[];s.m=[];s.count=0
    def add(s,v,n,c,f,uv,m):
        s.v.append(v);s.n.append(n);s.c.append(np.broadcast_to(c,(len(v),4)).copy())
        s.f.append(np.asarray(f)+s.count);s.uv.append(uv);s.m.append(np.full(len(f),m));s.count+=len(v)
    def tris(s): return 2*sum(len(f) for f in s.f)
    def mesh(s,name,mats):
        v=np.concatenate(s.v);f=np.concatenate(s.f);uv=np.concatenate(s.uv)
        me=bpy.data.meshes.new(name)
        me.vertices.add(len(v));me.vertices.foreach_set('co',v.astype('f').ravel())
        me.loops.add(f.size);me.loops.foreach_set('vertex_index',f.astype('i').ravel())
        me.polygons.add(len(f));me.polygons.foreach_set('loop_start',np.arange(0,f.size,4,dtype='i'))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv',uv.astype('f').ravel())
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set('material_index',np.concatenate(s.m).astype('i'))
        me.update(calc_edges=True)
        ca=me.color_attributes.new('Col','BYTE_COLOR','CORNER')
        ca.data.foreach_set('color_srgb',np.concatenate(s.c)[f.ravel()].astype('f').ravel())
        me.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
        me.normals_split_custom_set_from_vertices(norm(np.concatenate(s.n)).tolist())
        ob=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(ob);return ob

def tube(buf,p,r,k,col,mat=0,uvf=None,flute=None):
    """Swept tube. r: (n,) radii; flute: (n,k) radius multiplier; uvf(i_ring, frac_around)->uv arrays."""
    p=np.asarray(p,float);n=len(p);t=norm(np.gradient(p,axis=0))
    x=perp(t[0]);X=[]
    for i in range(n): x=norm(x-t[i]*np.dot(x,t[i]));X.append(x)
    X=np.array(X);Y=np.cross(t,X);a=np.arange(k)/k*2*np.pi
    d=X[:,None]*np.cos(a)[None,:,None]+Y[:,None]*np.sin(a)[None,:,None]
    R=np.asarray(r)[:,None]*(1 if flute is None else flute)
    V=(p[:,None]+d*np.broadcast_to(R,(n,k))[...,None]).reshape(-1,3)
    i,j=np.meshgrid(np.arange(n-1),np.arange(k),indexing='ij');i=i.ravel();j=j.ravel();j2=(j+1)%k
    F=np.stack([i*k+j,i*k+j2,(i+1)*k+j2,(i+1)*k+j],1)
    if uvf is None: uv=np.zeros((len(F),4,2))
    else: uv=np.stack([uvf(i,j/k),uvf(i,(j+1)/k),uvf(i+1,(j+1)/k),uvf(i+1,j/k)],1)
    c=np.asarray(col,float)
    if c.ndim==2 and len(c)==n: c=np.repeat(c,k,0)
    buf.add(V,d.reshape(-1,3),c,F,uv,mat)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.device='CPU'
    w=bpy.data.worlds.new('w');s.world=w;return s

def ortho(s,loc,look,scale,rx,ry):
    from mathutils import Vector
    cd=bpy.data.cameras.new('c');cd.type='ORTHO';cd.ortho_scale=scale
    o=bpy.data.objects.new('c',cd);s.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    s.camera=o;s.render.resolution_x=rx;s.render.resolution_y=ry;return o

def render(s,path,spp,raw=False,transparent=True,bits='8'):
    s.cycles.samples=spp;s.render.film_transparent=transparent
    s.view_settings.view_transform='Raw' if raw else 'Standard'
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
    s.render.image_settings.color_depth=bits;s.render.filepath=path
    bpy.ops.render.render(write_still=True)

def dilate(rgba,thr=.5):
    """Bleed colour outwards so mip levels never pull in black halos."""
    from scipy.ndimage import distance_transform_edt as edt
    idx=edt(rgba[...,3]<thr,return_distances=False,return_indices=True)
    out=rgba.copy();out[...,:3]=rgba[idx[0],idx[1],:3];return out
