import glb,geo,numpy as np,json,struct,os,sys,collections
from scipy.spatial import cKDTree
WALK='/home/claude/cgp/virtual-walk/geo.glb'
def to_model(tmp):
    j,wm,W=glb.load(WALK); mm,M=geo.load('orig')
    # model triangle centroids per stripped key
    idx=collections.defaultdict(lambda:[[],[]]); instmap={}
    for ch in M:
        L,k=ch['k'].split('#',1)
        if ch['inst'] is not None: instmap[(k,len(ch['inst']),round(float(ch['inst'][:,1].min()),1))]=L; continue
        c=ch['v'][ch['f']].mean(1); idx[k][0].append(c); idx[k][1]+= [L]*len(c)
    trees={k:(cKDTree(np.concatenate(a)),np.array(b)) for k,(a,b) in idx.items()}
    out=[]; miss=0; tot=0
    for ch in W:
        k=ch['k']
        if ch['inst'] is not None:
            L=instmap.get((k,len(ch['inst']),round(float(ch['inst'][:,1].min()),1)),'interior')
            out.append(dict(k=L+'#'+k,v=ch['v'],f=ch['f'],inst=ch['inst'])); continue
        c=ch['v'][ch['f']].mean(1)
        if k in trees:
            d,i=trees[k][0].query(c); lab=trees[k][1][i]; lab=np.where(d<0.05,lab,'interior')
        else: lab=np.array(['interior']*len(c))
        miss+=(lab=='interior').sum(); tot+=len(c)
        for L in np.unique(lab):
            out.append(dict(k=L+'#'+k,v=ch['v'],f=ch['f'][lab==L],inst=None))
    mats={}
    for c in out:
        L,k=c['k'].split('#',1); mats[c['k']]=wm[k]
    for k,v in mm.items():
        if k not in mats: mats[k]=v
    os.makedirs(tmp,exist_ok=True); geo.save(tmp,mats,out)
    print('walk->model chunks',len(out),'interior-default tris',miss,'of',tot)
    return j,wm
def to_glb(j,wm,src,dst):
    mm,C=geo.load(src)
    # strip layer prefixes; write GLB
    buf=bytearray(); js=[]; mats=dict(wm)
    def pad():
        while len(buf)%4: buf.append(0)
    for c in C:
        k=c['k'].split('#',1)[1]
        if k not in mats: mats[k]=mm[c['k']]
        v,f=c['v'],c['f']
        if len(f)==0: continue
        used=np.unique(f); r=-np.ones(len(v),np.int64); r[used]=np.arange(len(used)); v=v[used]; f=r[f]
        mn=v.min(0); ex=np.maximum(v.max(0)-mn,1e-5); q=np.round((v-mn)/ex*65535).astype(np.uint16)
        e=dict(k=k,p=len(buf),n=len(v)); buf+=q.tobytes(); pad()
        b=len(v)>65535; e['i']=len(buf); e['c']=int(f.size); e['b']=1 if b else 0
        buf+=f.astype(np.uint32 if b else np.uint16).tobytes(); pad()
        e['mn']=[round(float(x),5) for x in mn]; e['ex']=[float(x) for x in ex]
        if c['inst'] is not None: e['t']=len(buf); e['tn']=len(c['inst']); buf+=c['inst'].astype(np.float32).tobytes(); pad()
        js.append(e)
    j=dict(j); j['extras']={'hdyPack':{'mats':mats,'chunks':js}}; j['buffers']=[{'byteLength':len(buf)}]
    J=json.dumps(j,separators=(',',':')).encode()
    while len(J)%4: J+=b' '
    total=12+8+len(J)+8+len(buf)
    with open(dst,'wb') as fh:
        fh.write(struct.pack('<4sII',b'glTF',2,total)); fh.write(struct.pack('<I4s',len(J),b'JSON')); fh.write(J)
        fh.write(struct.pack('<I4s',len(buf),b'BIN\x00')); fh.write(bytes(buf))
if __name__=='__main__':
    j,wm=to_model('/home/claude/work/wtmp')
    os.system("cd /home/claude/work && SRC=/home/claude/work/wtmp OUT=/home/claude/work/wout APP=0 python3 build.py")
    to_glb(j,wm,'/home/claude/work/wout','/home/claude/work/walk_geo.glb')
    print(os.path.getsize('/home/claude/work/walk_geo.glb'))
