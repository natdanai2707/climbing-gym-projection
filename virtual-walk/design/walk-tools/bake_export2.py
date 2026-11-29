import bpy,sys,json,struct,numpy as np
sys.path.insert(0,'/home/claude/work'); import glb
from PIL import Image
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/pano/bake.blend')
sc=bpy.context.scene
# ---- lightmaps: load EXR, light blur for residual noise, sRGB encode
maps=[]
for g in (0,1):
    im=bpy.data.images.load(f'/home/claude/work/pano/LM{g}_dn.exr'); W,H=im.size
    a=np.array(im.pixels[:],np.float32).reshape(H,W,4)[:,:,:3]
    k=np.array([1,4,6,4,1],np.float32); k/=k.sum()
    b=a.copy()
    pass
    maps.append(b)
# highlight shoulder: the wall-wash floods push some texels to 3-6x the old maximum; walk mode has a fixed exposure,
# so compress everything above A toward A+B (keeps the lit walls brightest without blowing out white panels)
A_,B_=1.6,1.4
for i,b in enumerate(maps):
    m=b.max(2); mc=np.where(m>A_,A_+(m-A_)/(1+(m-A_)/B_),m); maps[i]=b*(mc/np.maximum(m,1e-6))[:,:,None]
allv=np.concatenate([m.reshape(-1,3).max(1) for m in maps]); allv=allv[allv>1e-4]
scale=1.0/np.percentile(allv,99.0)
def srgb(x): x=np.clip(x,0,1); return np.where(x<=0.0031308,12.92*x,1.055*np.power(x,1/2.4)-0.055)
for g,b in enumerate(maps):
    Image.fromarray((srgb(np.power(np.clip(b*scale,0,None),0.82))*255+0.5).astype(np.uint8)[::-1]).save(f'/home/claude/work/pano/lm{g}.jpg',quality=88)
json.dump({'scale':float(scale)},open('/home/claude/work/pano/lm.json','w'))
print('LMSCALE',scale)
# ---- geometry: replace baked chunks with UV-split versions carrying the lightmap UV
j,wm,C=glb.load('/home/claude/work/wsite2/geo.glb')
new={}
for ob in sc.objects:
    if not ob.get('bake') or not ob.name.startswith('LMPAGE'): continue
    me=ob.data; nl=len(me.loops)
    lv=np.zeros(nl,np.int64); me.loops.foreach_get('vertex_index',lv)
    uv=np.zeros(nl*2,np.float32); me.uv_layers['LM'].data.foreach_get('uv',uv); uv=uv.reshape(-1,2)
    ov=np.zeros(len(me.vertices),np.int64); me.attributes['ovid'].data.foreach_get('value',ov)
    ck=np.zeros(len(me.polygons),np.int64); me.attributes['chunk'].data.foreach_get('value',ck)
    ls=np.zeros(len(me.polygons),np.int64); me.polygons.foreach_get('loop_start',ls)
    lc=np.repeat(ck,3); lo=ov[lv]; q=np.round(np.clip(uv,0,1)*65535).astype(np.int64)
    keys=np.stack([lc,lo,q[:,0],q[:,1]],1)
    for cid in np.unique(ck):
        m=lc==cid; K=keys[m]; uk,inv=np.unique(K,axis=0,return_inverse=True)
        V=C[cid]['v'][uk[:,1]]; U=uk[:,2:].astype(np.uint16); F=inv.reshape(-1,3)
        new.setdefault(int(cid),[]).append((V,F,U,ob['grp']))
buf=bytearray(); js=[]
def pad():
    while len(buf)%4: buf.append(0)
for idx,c in enumerate(C):
    k=c['k']
    for v,f,U,g in (new[idx] if idx in new else [(c['v'],c['f'],None,None)]):
        if len(f)==0: continue
        mn=v.min(0); ex=np.maximum(v.max(0)-mn,1e-5); qq=np.round((v-mn)/ex*65535).astype(np.uint16)
        e=dict(k=k,p=len(buf),n=len(v)); buf+=qq.tobytes(); pad()
        b=len(v)>65535; e['i']=len(buf); e['c']=int(f.size); e['b']=1 if b else 0
        buf+=f.astype(np.uint32 if b else np.uint16).tobytes(); pad()
        e['mn']=[round(float(x),5) for x in mn]; e['ex']=[float(x) for x in ex]
        if U is not None: e['u']=len(buf); e['g']=int(g); buf+=U.tobytes(); pad()
        if c['inst'] is not None: e['t']=len(buf); e['tn']=len(c['inst']); buf+=c['inst'].astype(np.float32).tobytes(); pad()
        js.append(e)
j=dict(j); j['extras']={'hdyPack':{'mats':wm,'chunks':js}}; j['buffers']=[{'byteLength':len(buf)}]
J=json.dumps(j,separators=(',',':')).encode()
while len(J)%4: J+=b' '
with open('/home/claude/work/pano/geo_lm.glb','wb') as fh:
    fh.write(struct.pack('<4sII',b'glTF',2,12+8+len(J)+8+len(buf))); fh.write(struct.pack('<I4s',len(J),b'JSON')); fh.write(J)
    fh.write(struct.pack('<I4s',len(buf),b'BIN\x00')); fh.write(bytes(buf))
print('GLB',len(buf),'chunks baked',len(new))
