# usage: python3 fix30_blend.py <in.blend> <out.blend>   (same fixes as fix30_glb.py, for the 360 render scene)
import bpy,bmesh,sys,numpy as np
sys.path.insert(0,'/home/claude/work'); from fix30 import *
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); sc=bpy.context.scene; rem=0
for ob in sc.objects:
    if ob.type!='MESH' or ob.name.startswith('FX'): continue
    me=ob.data; n=len(me.vertices)
    if n==0: continue
    co=np.zeros(n*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); M=np.array(ob.matrix_world); co=co@M[:3,:3].T+M[:3,3]
    if not any(((co[:,0]>B[0])&(co[:,0]<B[1])&(co[:,1]>B[2])&(co[:,1]<B[3])&(co[:,2]>B[4])&(co[:,2]<B[5])).any() for B in REMOVE): continue
    bm=bmesh.new(); bm.from_mesh(me); kill=[]
    for f in bm.faces:
        P=np.array([co[v.index] for v in f.verts]); lo=P.min(0); hi=P.max(0)
        if any(lo[0]>B[0]-.02 and hi[0]<B[1]+.02 and lo[1]>B[2]-.02 and hi[1]<B[3]+.02 and lo[2]>B[4]-.02 and hi[2]<B[5]+.02 and lo[2]<0.99 for B in REMOVE): kill.append(f)
    if kill: bmesh.ops.delete(bm,geom=kill,context='FACES'); bm.to_mesh(me); rem+=len(kill)
    bm.free()
m=bpy.data.materials.new('FXred'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(0.25,0.025,0.025,1); b.inputs['Roughness'].default_value=.75
for i,(x0,x1,y0,y1,z0,z1) in enumerate(RISERS):
    V=[(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]; F=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    me=bpy.data.meshes.new('FXriser%d'%i); me.from_pydata(V,[],F); me.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('FXriser%d'%i,me))
print('BLENDFIX removed faces',rem,'risers',len(RISERS)); bpy.ops.wm.save_as_mainfile(filepath=sys.argv[2])
