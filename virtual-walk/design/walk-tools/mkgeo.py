# mz19 architecture + real steel (structure/out) -> mz19s/ (model format) and walk_geo.glb (hdyPack, keys without layer)
import sys,os,json,struct,types,collections,numpy as np
R='/home/claude/climbing-gym-projection/virtual-walk'; sys.path.insert(0,'/home/claude/work')
import geo,glb
for n in ('collada','collada.source','collada.geometry','collada.material','collada.scene','collada.asset'): sys.modules[n]=types.ModuleType(n)
for a in ('source','geometry','material','scene','asset'): setattr(sys.modules['collada'],a,sys.modules['collada.'+a])
_src=open(R+'/structure/tools/export_dae.py').read().split('def build(')[0].replace("os.path.dirname(__file__)","R+'/structure/tools'")
X=types.SimpleNamespace(); _ns={'R':R}; exec(_src,_ns); X.__dict__.update(_ns)
mats,C=geo.load(R+'/model')
STL='structure#(0.1, 0.025, 0.025)|0.75|0|0|0'; PUR='roof#(0.8, 0.8, 0.775)|0.5|0|0|0'; GALV='structure#(0.8, 0.8, 0.775)|0.5|0|0|0'
mats[GALV]=dict(mats[PUR])
USE={'MAIN':STL,'BRACE':STL,'ROOF':GALV,'WALL':GALV,'FL2':STL,'BD':STL,'CM':STL,'BR':STL}       # STAIR + MISC (rails, glass frames) + fascia stay architectural
real=collections.defaultdict(lambda:[[],[],0]); segs=[]
def push(key,M):
    v=np.array(M.V,float); f=np.array(M.T,np.int64)
    if len(f)==0: return
    r=real[key]; r[0].append(v); r[1].append(f+r[2]); r[2]+=len(v)
nm=0
for m in X.L['members']:
    if m['sys'] not in USE or m['pre']=='FP': continue
    push(USE[m['sys']],X.member_mesh(m)); segs.append((np.array(m['p0'],float),np.array(m['p1'],float))); nm+=1
npl=0
for pp in X.CN['parts']: push(STL,X.plate_mesh(pp)); npl+=1
P0=np.array([s[0] for s in segs]); P1=np.array([s[1] for s in segs]); D=P1-P0; LL=np.linalg.norm(D,axis=1); U=D/LL[:,None]
def near(c,ax):
    t=np.clip(((c-P0)*U).sum(1),0,LL); d=np.linalg.norm(c-(P0+U*t[:,None]),axis=1); cs=np.abs(U[:,ax])
    return bool(((d<0.6)&(cs>0.9)).any())
# connected components of the placeholder steel
def comps(v,f):
    key=np.round(v/0.002).astype(np.int64); _,inv=np.unique(key,axis=0,return_inverse=True); fi=inv[f]
    par=np.arange(inv.max()+1)
    def find(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for a,b,c in fi:
        ra,rb,rc=find(a),find(b),find(c); par[rb]=ra; par[find(rc)]=ra
    root=np.array([find(x) for x in fi[:,0]]); return root
rem=kept=0; out=[]
for ch in C:
    if ch['k']==PUR and ch['inst'] is None: rem+=len(ch['f']); continue                          # placeholder purlins -> real purlins
    if ch['k']!=STL or ch['inst'] is None and len(ch['f'])==0 or ch['inst'] is not None: out.append(ch); continue
    v,f=ch['v'],ch['f']; root=comps(v,f); keep=np.ones(len(f),bool)
    for r in np.unique(root):
        m=root==r; pts=v[f[m]].reshape(-1,3); mn,mx=pts.min(0),pts.max(0); s=mx-mn; o=np.argsort(s)[::-1]
        if s[o[0]]>=1.0 and s[o[0]]>=3*s[o[1]] and s[o[1]]>=0.07 and near((mn+mx)/2,o[0]): keep[m]=False
    rem+=int((~keep).sum()); kept+=int(keep.sum()); out.append(dict(k=ch['k'],v=v,f=f[keep],inst=None))
for key,(vs,fs,_) in real.items(): out.append(dict(k=key,v=np.concatenate(vs),f=np.concatenate(fs),inst=None))
print('real members',nm,'plates',npl,'real tris',sum(len(np.concatenate(r[1])) for r in real.values()),'| placeholder tris removed',rem,'STL tris kept',kept)
os.makedirs('mz19s',exist_ok=True); geo.save('mz19s',mats,out)
# ---- hdyPack glb
j,wm,_=glb.load(R+'/geo.glb'); mm,C2=geo.load('mz19s'); buf=bytearray(); js=[]; M2={}
def pad():
    while len(buf)%4: buf.append(0)
for c in C2:
    k=c['k'].split('#',1)[1]; M2.setdefault(k,mm.get(c['k']) or wm.get(k) or {'color':[.6,.6,.6],'rough':.8,'metal':0,'glass':0,'emit':0,'names':[]}); v,f=c['v'],c['f']
    if len(f)==0: continue
    used=np.unique(f); r=-np.ones(len(v),np.int64); r[used]=np.arange(len(used)); v=v[used]; f=r[f]
    mn=v.min(0); ex=np.maximum(v.max(0)-mn,1e-5); q=np.round((v-mn)/ex*65535).astype(np.uint16)
    e=dict(k=k,p=len(buf),n=len(v)); buf+=q.tobytes(); pad(); b=len(v)>65535; e['i']=len(buf); e['c']=int(f.size); e['b']=1 if b else 0
    buf+=f.astype(np.uint32 if b else np.uint16).tobytes(); pad(); e['mn']=[round(float(x),5) for x in mn]; e['ex']=[float(x) for x in ex]
    if c['inst'] is not None: e['t']=len(buf); e['tn']=len(c['inst']); buf+=c['inst'].astype(np.float32).tobytes(); pad()
    js.append(e)
j=dict(j); j['extras']={'hdyPack':{'mats':M2,'chunks':js}}; j['buffers']=[{'byteLength':len(buf)}]
J=json.dumps(j,separators=(',',':')).encode()
while len(J)%4: J+=b' '
open('walk_geo.glb','wb').write(struct.pack('<4sII',b'glTF',2,12+8+len(J)+8+len(buf))+struct.pack('<I4s',len(J),b'JSON')+J+struct.pack('<I4s',len(buf),b'BIN\x00')+bytes(buf))
print('glb',os.path.getsize('walk_geo.glb'),'chunks',len(js),'mats',len(M2),'new mat keys vs old walk',len(set(M2)-set(wm)))
