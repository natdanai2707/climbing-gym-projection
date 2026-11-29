# Custom lightmap unwrap: 26-direction box projection charts + shelf packing into N x N pages.
import numpy as np,pickle,sys,glb
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
N=int(sys.argv[1]) if len(sys.argv)>1 else 2048; PAGES=int(sys.argv[2]) if len(sys.argv)>2 else 2; PAD=1
j,wm,C=glb.load('wsite2/geo.glb')
FOOT=(-5.6,17.6,67.3,118.0)
D=[]
for x in (-1,0,1):
    for y in (-1,0,1):
        for z in (-1,0,1):
            if x or y or z: D.append(np.array([x,y,z],float)/np.linalg.norm([x,y,z]))
D=np.array(D)
def basis(d):
    a=np.array([0,0,1.]) if abs(d[2])<0.9 else np.array([1.,0,0])
    u=np.cross(a,d); u/=np.linalg.norm(u); v=np.cross(d,u); return u,v
charts=[]   # (chunk, face_idx array, loop uv meters (nf,3,2))
bakeset=[]
for idx,ch in enumerate(C):
    m=wm.get(ch['k']) or {}; names=' '.join(m.get('names') or [])
    if ch['inst'] is not None or len(ch['f'])==0: continue
    V,F=ch['v'],ch['f']; mn,mx=V.min(0),V.max(0)
    inside=mn[0]>FOOT[0]-0.5 and mx[0]<FOOT[1]+0.5 and mn[1]>FOOT[2]-0.5 and mx[1]<FOOT[3]+0.5
    if not(inside and m.get('glass',0)<=.3 and not m.get('emit',0) and 'Mirror' not in names): continue
    bakeset.append(idx)
    T=V[F]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); l=np.linalg.norm(n,axis=1); n=n/np.maximum(l,1e-12)[:,None]
    bk=np.argmax(n@D.T,axis=1)
    # adjacency through shared edges, same bucket
    _,wid=np.unique(np.round(V*1000).astype(np.int64),axis=0,return_inverse=True); W=wid.reshape(-1)[F]
    e=np.concatenate([W[:,[0,1]],W[:,[1,2]],W[:,[2,0]]]); e.sort(1); fi=np.tile(np.arange(len(F)),3)
    key=e[:,0]*(len(V)+1)+e[:,1]; o=np.argsort(key); ks=key[o]; same=np.where(ks[1:]==ks[:-1])[0]
    a=fi[o][same]; b=fi[o][same+1]; ok=bk[a]==bk[b]; a,b=a[ok],b[ok]
    G=coo_matrix((np.ones(len(a)),(a,b)),shape=(len(F),len(F)))
    nc,lab=connected_components(G,directed=False)
    order=np.argsort(lab); bounds=np.searchsorted(lab[order],np.arange(nc+1))
    for c in range(nc):
        fs=order[bounds[c]:bounds[c+1]]; d=D[bk[fs[0]]]; u,v=basis(d)
        P=T[fs]; uv=np.stack([P@u,P@v],-1)
        charts.append((idx,fs,uv))
area=sum((lambda uv:np.abs((uv[:,1,0]-uv[:,0,0])*(uv[:,2,1]-uv[:,0,1])-(uv[:,1,1]-uv[:,0,1])*(uv[:,2,0]-uv[:,0,0])).sum()/2)(c[2]) for c in charts)
print('charts',len(charts),'baked chunks',len(bakeset),'proj area m2',round(area))
def pack(s):
    rects=[]
    for i,(idx,fs,uv) in enumerate(charts):
        lo=uv.reshape(-1,2).min(0); hi=uv.reshape(-1,2).max(0)
        if max(hi-lo)*s<2: rects.append((2,2,i,lo)); continue   # tiny detail: 2x2 texels, no padding
        w,h=np.ceil((hi-lo)*s).astype(int)+1+2*PAD
        rects.append((h,w,i,lo))
    rects.sort(key=lambda r:(-r[0],-r[1]))
    place={}; page=0; x=y=sh=0
    for h,w,i,lo in rects:
        if w>N or h>N: return None
        if x+w>N: y+=sh; x=0; sh=0
        if y+h>N:
            page+=1; x=y=sh=0
            if page>=PAGES: return None
        place[i]=(page,x,y,lo); x+=w; sh=max(sh,h)
    return place
s=np.sqrt(PAGES*N*N*0.7/area)
while True:
    pl=pack(s)
    if pl: break
    s*=0.95
print('texels per m',round(s,1),'texel cm',round(100/s,1))
out={}   # chunk -> list of (face_idx, page, loop uv in 0..1)
for i,(idx,fs,uv) in enumerate(charts):
    page,x,y,lo=pl[i]; ext=uv.reshape(-1,2).max(0)-lo
    if max(ext)*s<2: U=((uv-lo)/np.maximum(ext,1e-9)*1.9+np.array([x+0.05,y+0.05]))/N
    else: U=((uv-lo)*s+np.array([x+PAD+0.5,y+PAD+0.5]))/N
    out.setdefault(idx,[]).append((fs,page,U))
pickle.dump({'N':N,'s':s,'out':out},open('pano/unwrap.pkl','wb'))
print('saved')
