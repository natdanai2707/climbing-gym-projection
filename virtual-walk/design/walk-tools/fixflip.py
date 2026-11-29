# Second orientation pass on pano/bake.blend: a face that baked black (lightmap ~0) while the space behind it is
# clearly more open than the space in front was baked from its hidden side (model faces have arbitrary winding).
# Flip those faces, then re-run runbake.sh. Example: the climbing wall under the L2 bouldering slab (cavity behind it).
import bpy,bmesh,numpy as np,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/pano/bake.blend'); sc=bpy.context.scene
LM=[np.array(Image.open(f'/home/claude/work/pano/lm{g}.jpg').convert('L'),np.float32)[::-1] for g in (0,1)]
VV=[];FF=[];o0=0
for ob in sc.objects:
    if ob.type!='MESH' or ob.hide_render: continue
    me=ob.data; me.calc_loop_triangles(); n=len(me.vertices)
    if n==0 or len(me.loop_triangles)==0: continue
    co=np.zeros(n*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)
    M=np.array(ob.matrix_world); co=co@M[:3,:3].T+M[:3,3]
    t=np.zeros(len(me.loop_triangles)*3,np.int64); me.loop_triangles.foreach_get('vertices',t)
    VV.append(co); FF.append(t.reshape(-1,3)+o0); o0+=n
V=np.concatenate(VV); F=np.concatenate(FF); print('bvh tris',len(F),flush=True)
bvh=BVHTree.FromPolygons(V.tolist(),F.tolist())
rng=np.random.default_rng(7); D=[]
for i in range(16):
    u,v=rng.random(2); r=math.sqrt(u); a=2*math.pi*v; D.append((r*math.cos(a),r*math.sin(a),math.sqrt(1-u)))
def freepath(c,n):
    n=Vector(n); t=n.orthogonal().normalized(); b=n.cross(t); s=0
    for x,y,z in D:
        d=(t*x+b*y+n*z).normalized(); h=bvh.ray_cast(c+n*0.02,d,12.0); s+=h[3] if h[0] is not None else 12.0
    return s/len(D)
tot=0
for g in (0,1):
    J=bpy.data.objects[f'LMPAGE{g}']; me=J.data; nf=len(me.polygons); H,W=LM[g].shape
    cen=np.zeros(nf*3); nor=np.zeros(nf*3); ar=np.zeros(nf)
    me.polygons.foreach_get('center',cen); me.polygons.foreach_get('normal',nor); me.polygons.foreach_get('area',ar); cen=cen.reshape(-1,3); nor=nor.reshape(-1,3)
    uv=np.zeros(len(me.loops)*2); me.uv_layers['LM'].data.foreach_get('uv',uv); uv=uv.reshape(-1,3,2)
    L=np.zeros(nf)
    for w in ((1/3,1/3,1/3),(.6,.2,.2),(.2,.6,.2),(.2,.2,.6)):
        uc=(uv*np.array(w)[None,:,None]).sum(1); L=np.maximum(L,LM[g][np.clip((uc[:,1]*H).astype(int),0,H-1),np.clip((uc[:,0]*W).astype(int),0,W-1)])
    cand=np.where((L<8)&(ar>0.02)&(np.linalg.norm(nor,axis=1)>0.5))[0]; flip=[]; A=0
    for i in cand:
        c=Vector(cen[i]); fp=freepath(c,nor[i]); fb=freepath(c,-nor[i])
        if fb>1.0 and fb>2.0*fp: flip.append(int(i)); A+=ar[i]
    bm=bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.reverse_faces(bm,faces=[bm.faces[i] for i in flip],flip_multires=False); bm.to_mesh(me); bm.free()
    ck=np.zeros(nf,np.int64); me.attributes['chunk'].data.foreach_get('value',ck)
    print('FLIP page',g,'dark cand',len(cand),'flipped',len(flip),'area',round(A,1),'chunks',sorted(set(ck[flip].tolist()))[:60],'uv ok',len(me.uv_layers['LM'].data)==nf*3,flush=True)
    tot+=len(flip)
if tot: bpy.ops.wm.save_as_mainfile(filepath='/home/claude/work/pano/bake.blend')
print('FLIPDONE',tot)
