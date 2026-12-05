"""Economy plan: the front ribbon (red sloped slab along the front walkway, 0.4 m thick solid in the design) becomes the
cheapest build-up (Surf, 5 Dec 2026): light steel frame + painted gypsum board on top.
  * top: 12 mm gypsum board, painted (same red), underside shown too
  * frame: perimeter edge member 150 mm deep (old side faces cut down to 150 mm) + cross joists 50x100 @ 1.2 m
  * no bottom skin: the frame is exposed from below; posts and items that met the old underside are raised to the frame
apply(mats, C) changes mats and C in place and returns a small report."""
import numpy as np
RED='interior#(0.25, 0.025, 0.025)|0.75|0|0|0'
STL='structure#(0.1, 0.025, 0.025)|0.75|0|0|0'
GYP='interior#(0.25, 0.025, 0.025)|0.9|0|0|0'
RIB=(-5.1,0.0,66.0,119.5,2.35,4.3)          # ribbon box
SPI=(-1.86,0.01,74.1,76.85,2.35,4.15)        # old climbing-zone spiral: keep untouched
DEPTH=0.15; BOARD=0.012; PITCH=1.2; JW=0.05; JD=0.10
def _in(P,b): return ((P[...,0]>=b[0])&(P[...,0]<=b[1])&(P[...,1]>=b[2])&(P[...,1]<=b[3])&(P[...,2]>=b[4])&(P[...,2]<=b[5])).all(-1)
def _box(p0,p1,w,d,up):
    """beam from p0 to p1 (top-centre line), width w, depth d below the line"""
    ax=p1-p0; L=np.linalg.norm(ax); ax/=L; s=np.cross(ax,up); s/=np.linalg.norm(s); u=np.cross(s,ax)
    c=[p0+s*w/2,p0-s*w/2,p0-s*w/2-u*d,p0+s*w/2-u*d]; c=c+[q+ax*L for q in c]
    f=[[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]]
    return np.array(c),np.array(f)
def apply(mats,C):
    assert RED in mats and STL in mats
    if GYP not in mats:
        m=dict(mats[RED]); m['rough']=0.9; m['names']=['GYP_board_painted_red']; mats[GYP]=m
    top=[];side=[];nbot=0
    for ch in C:
        if ch['k']!=RED or ch['inst'] is not None or len(ch['f'])==0: continue
        P=ch['v'][ch['f']]
        rib=_in(P,RIB)&~_in(P,SPI)
        if not rib.any(): continue
        Q=P[rib]; n=np.cross(Q[:,1]-Q[:,0],Q[:,2]-Q[:,0]); n/=np.maximum(np.linalg.norm(n,axis=1),1e-12)[:,None]
        top.append(Q[n[:,2]>0.5]); side.append(Q[np.abs(n[:,2])<=0.5]); nbot+=int((n[:,2]<-0.5).sum())
        ch['f']=ch['f'][~rib]
    top=np.concatenate(top); side=np.concatenate(side)
    # 1. gypsum board: the old top faces + an underside copy 12 mm lower (reversed)
    under=top[:,::-1].copy(); under[...,2]-=BOARD
    G=np.concatenate([top,under]); C.append(dict(k=GYP,v=G.reshape(-1,3),f=np.arange(len(G)*3).reshape(-1,3),inst=None))
    # top surface height lookup (vertical ray onto the top faces)
    A=top[:,0];B=top[:,1];Cc=top[:,2]
    def ztop(x,y):
        p=np.array([x,y]); v0=B[:,:2]-A[:,:2]; v1=Cc[:,:2]-A[:,:2]; v2=p-A[:,:2]
        d=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0]; ok=np.abs(d)>1e-12
        u=np.where(ok,(v2[:,0]*v1[:,1]-v2[:,1]*v1[:,0])/np.where(ok,d,1),-1); w=np.where(ok,(v0[:,0]*v2[:,1]-v0[:,1]*v2[:,0])/np.where(ok,d,1),-1)
        m=ok&(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)
        if not m.any(): return None
        z=A[m,2]+u[m]*(B[m,2]-A[m,2])+w[m]*(Cc[m,2]-A[m,2]); return float(z.max())
    # 2. perimeter edge member: old side faces cut to DEPTH below the top edge
    V=side.reshape(-1,3).copy(); key=np.round(V[:,:2],3)
    _,inv=np.unique(key,axis=0,return_inverse=True); inv=inv.ravel()
    zmax=np.full(inv.max()+1,-1e9); np.maximum.at(zmax,inv,V[:,2]); V[:,2]=np.maximum(V[:,2],zmax[inv]-DEPTH-BOARD)
    S=V.reshape(-1,3,3); a=np.linalg.norm(np.cross(S[:,1]-S[:,0],S[:,2]-S[:,0]),axis=1); S=S[a>1e-6]
    C.append(dict(k=STL,v=S.reshape(-1,3),f=np.arange(len(S)*3).reshape(-1,3),inst=None))
    # 3. cross joists every PITCH along y, spanning the ribbon depth (x) under the board
    ys=np.arange(np.ceil(top[...,1].min()/PITCH)*PITCH,top[...,1].max(),PITCH); jv=[];jf=[];o=0;nj=0
    xs=np.arange(top[...,0].min()+0.03,top[...,0].max(),0.05)
    for y in ys:
        zs=[ztop(x,y) for x in xs]; run=[]
        for x,z in zip(list(xs)+[None],zs+[None]):
            if z is not None: run.append((x,z)); continue
            if len(run)>=4:
                (x0,z0),(x1,z1)=run[0],run[-1]
                if x1-x0>0.4:
                    p0=np.array([x0+0.06,y,z0-BOARD]); p1=np.array([x1-0.06,y,z1-BOARD])
                    v,f=_box(p0,p1,JW,JD,np.array([0,0,1.0])); jv.append(v); jf.append(f+o); o+=len(v); nj+=1
            run=[]
    C.append(dict(k=STL,v=np.concatenate(jv),f=np.concatenate(jf),inst=None))
    # 4. posts / items that met the old underside (0.4 m below the top) go up to the frame underside
    moved=0
    for ch in C:
        if ch['inst'] is not None or ch['k'] in (GYP,) or len(ch['v'])==0: continue
        V=ch['v']; inb=(V[:,0]>=RIB[0])&(V[:,0]<=RIB[1])&(V[:,1]>=RIB[2])&(V[:,1]<=RIB[3])&(V[:,2]>2.0)&(V[:,2]<4.0)
        for i in np.where(inb)[0]:
            if SPI[0]<=V[i,0]<=SPI[1] and SPI[2]<=V[i,1]<=SPI[3]: continue
            zt=ztop(V[i,0],V[i,1])
            if zt is None: continue
            if abs(V[i,2]-(zt-0.40))<0.03: V[i,2]=zt-BOARD-DEPTH; moved+=1
    return dict(top_tris=len(top),side_tris=len(S),bottom_removed=nbot,joists=nj,raised_vertices=moved,
                board_m2=round(float(0.5*np.linalg.norm(np.cross(top[:,1]-top[:,0],top[:,2]-top[:,0]),axis=1).sum()),1))
