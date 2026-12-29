"""Usage: python preview.py <variant> <out.png> <lod> [px] [cam_dist_mult] -- execs make_tree in preview mode then renders it lit."""
import sys
name,OUTPNG,LODN=sys.argv[1],sys.argv[2],int(sys.argv[3]);px=int(sys.argv[4]) if len(sys.argv)>4 else 700;near=float(sys.argv[5]) if len(sys.argv)>5 else 1
sys.argv=['make_tree.py',name,'--preview-only'];exec(open('make_tree.py').read())
from mathutils import Vector,Euler
for i,o in enumerate(obs): o.hide_render=i!=LODN
bpy.ops.mesh.primitive_plane_add(size=300);g=bpy.context.object;m=bpy.data.materials.new('g');m.node_tree.nodes['Principled BSDF'].inputs[0].default_value=(.30,.24,.14,1);m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=1;g.data.materials.append(m)
l=bpy.data.lights.new('sun','SUN');l.energy=4.2;l.angle=.01;l.color=(1,.95,.86);lo=bpy.data.objects.new('sun',l);s.collection.objects.link(lo);lo.rotation_euler=Euler((math.radians(48),0,math.radians(38)))
s.world.node_tree.nodes['Background'].inputs[0].default_value=(.36,.55,.90,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.75
c=bpy.data.cameras.new('c');c.lens=50;co_=bpy.data.objects.new('c',c);s.collection.objects.link(co_);s.camera=co_
if near==1: loc,tgt=(0,-max(top,1.9*R)*1.8,1.7),(0,0,top*.48)
else: loc,tgt=(0,-near,1.7),(0,0,1.9)
co_.location=loc;co_.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
s.render.resolution_x=px;s.render.resolution_y=px;s.render.threads_mode='FIXED';s.render.threads=2
render(s,OUTPNG,24,transparent=False)
