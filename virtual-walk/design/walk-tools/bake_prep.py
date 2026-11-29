# Build a bake scene: pano scene lights/procedural items + walk geo chunks as separate objects with a lightmap UV.
import bpy,bmesh,sys,json,numpy as np
sys.path.insert(0,'/home/claude/work'); import glb
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/pano/scene.blend')
sc=bpy.context.scene
mat_by_k={}
for m in bpy.data.materials:
    if '#' in m.name: mat_by_k.setdefault(m.name.split('#',1)[1],m)
for ob in list(bpy.data.objects):
    if '#' in ob.name: bpy.data.objects.remove(ob,do_unlink=True)
j,wm,C=glb.load('/home/claude/work/wsite2/geo.glb')
import pickle
UWD=pickle.load(open('/home/claude/work/pano/unwrap.pkl','rb')); UW=UWD['out']
FOOT=(-5.6,17.6,67.3,118.0)
info=[]
for idx,ch in enumerate(C):
    k=ch['k']; m=wm.get(k) or {}; names=' '.join(m.get('names') or [])
    v=ch['v']; f=ch['f']
    inst=ch['inst'] is not None
    if inst: V=np.concatenate([v+t for t in ch['inst']]); F=np.concatenate([f+i*len(v) for i in range(len(ch['inst']))])
    else: V=v.copy(); F=f
    mn,mx=V.min(0),V.max(0)
    inside=mn[0]>FOOT[0]-0.5 and mx[0]<FOOT[1]+0.5 and mn[1]>FOOT[2]-0.5 and mx[1]<FOOT[3]+0.5
    bake=(not inst) and idx in UW and inside and m.get('glass',0)<=.3 and not m.get('emit',0) and 'Mirror' not in names and len(F)>0
    if bake:  # push verts 3 mm along vertex normal so back-to-back skins don't shadow each other
        T=V[F]; fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); vn=np.zeros_like(V)
        for c in range(3): np.add.at(vn,F[:,c],fn)
        l=np.linalg.norm(vn,axis=1,keepdims=True); V=V+np.where(l>1e-12,vn/np.maximum(l,1e-12),0)*0.003
    mat=mat_by_k.get(k) or mat_by_k.get(k[:58])
    if mat is None:
        mat=bpy.data.materials.new('auto_'+k[:40]); mat.use_nodes=True
        mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*m.get('color',[.6,.6,.6])[:3],1)
    parts=[]
    if bake and idx in UW:
        byp={}
        for fs,page,U in UW[idx]: byp.setdefault(page,[]).append((fs,U))
        for page,L in byp.items():
            fs=np.concatenate([x[0] for x in L]); U=np.concatenate([x[1] for x in L]); parts.append((fs,U,page))
    else: parts.append((np.arange(len(F)),None,None))
    for fs,U,page in parts:
        Fs=F[fs]
        if U is not None:   # unshare: every face gets its own verts pushed 3 mm along the FACE normal; keep original vertex id
            T=v[Fs]; fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); ln=np.linalg.norm(fn,axis=1,keepdims=True); fn=np.where(ln>1e-12,fn/np.maximum(ln,1e-12),0)
            Vs=(T+fn[:,None,:]*0.003).reshape(-1,3); Fl=np.arange(len(Vs)).reshape(-1,3); ovid=Fs.reshape(-1)
        else:
            used,inv=np.unique(Fs,return_inverse=True); Vs=V[used]; Fl=inv.reshape(-1,3); ovid=None
        me=bpy.data.meshes.new(f'c{idx}_{page}'); me.from_pydata(Vs.tolist(),[],Fl.tolist())
        ob=bpy.data.objects.new(f'c{idx}_{page}',me); sc.collection.objects.link(ob); me.materials.append(mat)
        ob['chunk']=idx; ob['bake']=U is not None
        if U is not None:
            ob['grp']=int(page)
            uvl=me.uv_layers.new(name='LM'); uvl.data.foreach_set('uv',U.reshape(-1).astype(np.float32))
            oa=me.attributes.new('ovid','INT','POINT'); oa.data.foreach_set('value',ovid.astype(np.int32).tolist())
# join each page into one object (one bake pass per page); keep chunk id per face
for g in (0,1):
    obs=[o for o in sc.objects if o.get('bake') and o.get('grp')==g]
    for o in obs:
        a=o.data.attributes.new('chunk','INT','FACE'); a.data.foreach_set('value',[int(o['chunk'])]*len(o.data.polygons))
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]; bpy.ops.object.join()
    J=bpy.context.view_layer.objects.active; J.name=f'LMPAGE{g}'; J['bake']=True; J['grp']=g; J['chunk']=-1
    print('joined',g,len(J.data.polygons),flush=True)

# orient every baked face toward open space: Cycles bakes only the side its normal points to
from mathutils import Vector
dg=bpy.context.evaluated_depsgraph_get()
for g in (0,1):
    J=bpy.data.objects[f'LMPAGE{g}']; me=J.data
    nf=len(me.polygons); cen=np.zeros(nf*3); nor=np.zeros(nf*3)
    me.polygons.foreach_get('center',cen); me.polygons.foreach_get('normal',nor); cen=cen.reshape(-1,3); nor=nor.reshape(-1,3)
    flip=[]
    vco=np.zeros(len(me.vertices)*3); me.vertices.foreach_get('co',vco); vco=vco.reshape(-1,3)
    lvi=np.zeros(len(me.loops),np.int64); me.loops.foreach_get('vertex_index',lvi); TT=vco[lvi].reshape(-1,3,3)
    BW=np.array([[1/3,1/3,1/3],[.6,.2,.2],[.2,.6,.2],[.2,.2,.6],[.45,.45,.1],[.1,.45,.45],[.45,.1,.45]])
    for i in range(nf):
        n=Vector(nor[i])
        if n.length<0.5: continue
        votes=0; opens=0
        for w in BW:
            c=Vector(w@TT[i])
            hp=sc.ray_cast(dg,c+n*0.004,n,distance=1.0); hn=sc.ray_cast(dg,c-n*0.004,-n,distance=1.0)
            dp=(hp[1]-c).length if hp[0] else 1.0; dn=(hn[1]-c).length if hn[0] else 1.0
            if dp<0.15 and dn>0.3: votes+=1   # normal points into a thin slab, open space behind
            if dp>=0.5: opens+=1
        if votes>=3 and opens<3: flip.append(i)
    bm=bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.reverse_faces(bm,faces=[bm.faces[i] for i in flip],flip_multires=False); bm.to_mesh(me); bm.free()
    print('flipped',g,len(flip),'of',nf,flush=True)
bpy.ops.wm.save_as_mainfile(filepath='/home/claude/work/pano/bake.blend')
print('saved')
