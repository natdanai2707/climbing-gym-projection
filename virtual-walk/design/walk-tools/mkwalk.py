import pickle,json,numpy as np,collections
from scipy import ndimage
import walkgen as W
F,V=pickle.load(open('/tmp/gen_new.pkl','rb'))
w=json.load(open('/home/claude/cgp/virtual-walk/walk.json'))
FOOT=(-5.6,17.6,67.3,118.0); SPI=(-0.2,4.2,93.4,97.8)
def inbox(x0,x1,y0,y1,B): return x0>=B[0]-1e-6 and x1<=B[1]+1e-6 and y0>=B[2]-1e-6 and y1<=B[3]+1e-6
def overlaps(x0,x1,y0,y1,B): return x0<B[1] and x1>B[0] and y0<B[3] and y1>B[2]
def cellxy(k): i,j=k//W.NY,k%W.NY; return W.X0+i*W.RES, W.Y0+j*W.RES
# mask of cells handled by new data: inside FOOT and not in SPI
I,J=np.mgrid[0:W.NX,0:W.NY]; cx=W.X0+(I+0.5)*W.RES; cy=W.Y0+(J+0.5)*W.RES
NEW=(cx>FOOT[0])&(cx<FOOT[1])&(cy>FOOT[2])&(cy<FOOT[3])&~((cx>SPI[0])&(cx<SPI[1])&(cy>SPI[2])&(cy<SPI[3]))
def rects(mask):
    out=[]; m=mask.copy()
    while True:
        idx=np.argwhere(m)
        if len(idx)==0: break
        # greedy: row runs merged downward
        for i,j in idx:
            if not m[i,j]: continue
            j2=j
            while j2+1<m.shape[1] and m[i,j2+1]: j2+=1
            i2=i
            while i2+1<m.shape[0] and m[i2+1,j:j2+1].all(): i2+=1
            m[i:i2+1,j:j2+1]=False; out.append((i,i2+1,j,j2+1))
        break
    return out
# ---- floors
byh=collections.defaultdict(list)
for k,hs in F.items():
    i,j=k//W.NY,k%W.NY
    if not NEW[i,j]: continue
    for h in hs:
        if h>8.0: continue
        byh[round(h/0.02)*0.02].append((i,j))
walk_new=[]
for h,cells in byh.items():
    if len(cells)<6: continue
    i0=min(c[0] for c in cells); j0=min(c[1] for c in cells); i1=max(c[0] for c in cells); j1=max(c[1] for c in cells)
    m=np.zeros((i1-i0+1,j1-j0+1),bool)
    for i,j in cells: m[i-i0,j-j0]=True
    lab,n=ndimage.label(m)
    sizes=ndimage.sum(m,lab,range(1,n+1)); m=np.isin(lab,np.where(sizes>=6)[0]+1)
    for a,b,c,d in rects(m):
        x0=W.X0+(i0+a)*W.RES; x1=W.X0+(i0+b)*W.RES; y0=W.Y0+(j0+c)*W.RES; y1=W.Y0+(j0+d)*W.RES
        walk_new.append([round(x0,2),round(x1,2),round(-y1,2),round(-y0,2),round(h,2)])
# ---- collisions
byiv=collections.defaultdict(list)
for k,ivs in V.items():
    i,j=k//W.NY,k%W.NY
    if not NEW[i,j]: continue
    for a,b in ivs:
        if a>8.6: continue
        byiv[(round(a/0.05)*0.05,round(b/0.05)*0.05)].append((i,j))
col_new=[]
for (a,b),cells in byiv.items():
    i0=min(c[0] for c in cells); j0=min(c[1] for c in cells); i1=max(c[0] for c in cells); j1=max(c[1] for c in cells)
    m=np.zeros((i1-i0+1,j1-j0+1),bool)
    for i,j in cells: m[i-i0,j-j0]=True
    for r in rects(m):
        x0=W.X0+(i0+r[0])*W.RES; x1=W.X0+(i0+r[1])*W.RES; y0=W.Y0+(j0+r[2])*W.RES; y1=W.Y0+(j0+r[3])*W.RES
        col_new.append([round(x0,2),round(x1,2),round(-y1,2),round(-y0,2),round(a,2),round(b,2)])
# ---- keep old entries outside NEW region (clip old rects that straddle the footprint)
def keep_old(r):
    x0,x1,z0,z1=r[:4]; y0,y1=-z1,-z0
    if not overlaps(x0,x1,y0,y1,FOOT): return [r]
    out=[]
    parts=[(x0,min(x1,FOOT[0]),y0,y1),(max(x0,FOOT[1]),x1,y0,y1),(max(x0,FOOT[0]),min(x1,FOOT[1]),y0,min(y1,FOOT[2])),(max(x0,FOOT[0]),min(x1,FOOT[1]),max(y0,FOOT[3]),y1),
           (max(x0,SPI[0]),min(x1,SPI[1]),max(y0,SPI[2]),min(y1,SPI[3]))]
    for a,b,c,d in parts:
        if b-a>1e-3 and d-c>1e-3: out.append([round(a,3),round(b,3),round(-d,3),round(-c,3)]+list(r[4:]))
    return out
walk_old=[q for r in w['walk'] for q in keep_old(r)]
col_old=[q for r in w['col'] for q in keep_old(r)]
print('walk old kept',len(walk_old),'new',len(walk_new),' col old kept',len(col_old),'new',len(col_new))
DOORS=[(-2.4,-1.5,88.62,90.08,0.5,3.0),(-2.4,-1.5,95.92,97.38,0.5,3.0)]   # the two glass entrance doors on the parking side (found by their pull handles)
for x,y in [(6.25,94.63),(8.55,88.85),(8.55,90.15),(8.55,91.15),(10.66,92.45),(10.66,96.65)]:   # WC doors, found by their lever handles
    DOORS.append((x-0.35,x+0.35,y-0.55,y+0.55,1.05,3.0))
DOORS.append((15.48-0.55,15.48+0.55,84.45-0.35,84.45+0.35,1.05,3.0))
for yl in (88.45,97.5):            # speed-gate lanes (glass flaps) on the WC corridor, into climbing (south) and Edge (north)
    for xa,xb in ((8.84,9.48),(9.74,10.38)):
        DOORS.append((xa,xb,yl-0.2,yl+0.2,-0.5,2.05))
def door_clip(r):
    x0,x1,z0,z1,a,b=r; y0,y1=-z1,-z0
    for dx0,dx1,dy0,dy1,za,zb in DOORS:
        if x0<dx1 and x1>dx0 and y0<dy1 and y1>dy0 and a<zb and b>za:
            out=[]
            for c0,c1,e0,e1 in ((x0,dx0,y0,y1),(dx1,x1,y0,y1),(max(x0,dx0),min(x1,dx1),y0,dy0),(max(x0,dx0),min(x1,dx1),dy1,y1)):
                if c1-c0>1e-3 and e1-e0>1e-3: out.append([round(c0,3),round(c1,3),round(-e1,3),round(-e0,3),a,b])
            return [q for o in out for q in door_clip(o)]
    return [r]
col_new=[q for r in col_new for q in door_clip(r)]
w['walk']=walk_old+walk_new; w['col']=col_old+col_new
json.dump(w,open('/home/claude/work/walk_new.json','w'),separators=(',',':'))
import os; print(os.path.getsize('/home/claude/work/walk_new.json'))
