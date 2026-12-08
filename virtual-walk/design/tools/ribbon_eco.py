"""Economy plan: the front ribbon (red sloped slab along the front walkway, 0.4 m thick solid in the design) becomes the
cheapest build-up (Surf, 5 Dec 2026): painted gypsum bulkhead on a light steel frame (see apply).
  * closed bulkhead, the design outline (0.6 m deep band): 12 mm gypsum underside + both sides, painted red;
    top board only on the two outdoor ends (eco12: open top inside the building, the frame shows from above)
  * the glass head meets the underside, as in the design (AC seal); light steel frame inside, not drawn
apply(mats, C) changes mats and C in place and returns a small report."""
import numpy as np
RED='interior#(0.25, 0.025, 0.025)|0.75|0|0|0'
GYP='interior#(0.25, 0.025, 0.025)|0.9|0|0|0'
RIB=(-5.1,0.0,66.0,119.5,2.35,4.3)          # ribbon box
SPI=(-1.86,0.01,74.1,76.85,2.35,4.15)        # old climbing-zone spiral: keep untouched
def _in(P,b): return ((P[...,0]>=b[0])&(P[...,0]<=b[1])&(P[...,1]>=b[2])&(P[...,1]<=b[3])&(P[...,2]>=b[4])&(P[...,2]<=b[5])).all(-1)
def _clipx(T,x0,keep_lt):
    """clip triangles (n,3,3) by the plane x=x0; keep the part with x<x0 (keep_lt) or x>=x0"""
    out=[]
    for t in T:
        d=(t[:,0]-x0)*(1 if not keep_lt else -1)        # >=0: keep
        P=[]
        for i in range(3):
            a,b=t[i],t[(i+1)%3]; da,db=d[i],d[(i+1)%3]
            if da>=0: P.append(a)
            if da*db<0: P.append(a+da/(da-db)*(b-a))
        for k in range(1,len(P)-1): out.append([P[0],P[k],P[k+1]])
    return np.array(out).reshape(-1,3,3)
YB=(67.6,117.6)                             # inside the gable walls (the two outdoor ends keep their top board)
def _below(T,p):
    """another face of T lies 0.1-0.8 m straight below point p"""
    A,B,Cc=T[:,0],T[:,1],T[:,2]; v0=B[:,:2]-A[:,:2]; v1=Cc[:,:2]-A[:,:2]; v2=p[:2]-A[:,:2]
    d=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0]; ok=np.abs(d)>1e-12; dd=np.where(ok,d,1)
    u=(v2[:,0]*v1[:,1]-v2[:,1]*v1[:,0])/dd; w=(v0[:,0]*v2[:,1]-v0[:,1]*v2[:,0])/dd
    m=ok&(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)
    if not m.any(): return False
    z=A[m,2]+u[m]*(B[m,2]-A[m,2])+w[m]*(Cc[m,2]-A[m,2]); dz=p[2]-z
    return bool(((dz>0.1)&(dz<0.8)).any())
def _under(T,p):
    """lowest face of T straight above or below point p (None if none)"""
    A,B,Cc=T[:,0],T[:,1],T[:,2]; v0=B[:,:2]-A[:,:2]; v1=Cc[:,:2]-A[:,:2]; v2=p[:2]-A[:,:2]
    d=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0]; ok=np.abs(d)>1e-12; dd=np.where(ok,d,1)
    u=(v2[:,0]*v1[:,1]-v2[:,1]*v1[:,0])/dd; w=(v0[:,0]*v2[:,1]-v0[:,1]*v2[:,0])/dd
    m=ok&(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)
    if not m.any(): return None
    return float((A[m,2]+u[m]*(B[m,2]-A[m,2])+w[m]*(Cc[m,2]-A[m,2])).min())
def _area(T): return float(0.5*np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1).sum()) if len(T) else 0.0
def apply(mats,C):
    """eco5 (Surf 5 Dec 2026, model check): the ribbon is a closed gypsum bulkhead hung under the facade soffit, the same
    outline as the design (underside + both sides; top only where no soffit is above it). The glass head meets the underside
    again (sealed), and no board lies on the soffit plane (no double ceiling). Light steel frame inside, not drawn."""
    assert RED in mats
    if GYP not in mats:
        m=dict(mats[RED]); m['rough']=0.9; m['names']=['GYP_board_painted_red']; mats[GYP]=m
    # soffit faces (horizontal, not ribbon) that could sit on the ribbon top
    SOF=[]
    for ch in C:
        if ch['k']==RED or ch['inst'] is not None or len(ch['f'])==0 or not ch['k'].startswith('wall'): continue
        P=ch['v'][ch['f']]; n=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); n/=np.maximum(np.linalg.norm(n,axis=1),1e-12)[:,None]
        s=(np.abs(n[:,2])>0.9)&_in(P,(RIB[0],RIB[1],RIB[2],RIB[3],RIB[4],RIB[5]+0.1))
        if s.any(): SOF.append(P[s])
    SOF=np.concatenate(SOF) if SOF else np.zeros((0,3,3))
    def covered(p):
        """a soffit face within 3 cm of point p, straight above or below"""
        if not len(SOF): return False
        A,B,Cc=SOF[:,0],SOF[:,1],SOF[:,2]; v0=B[:,:2]-A[:,:2]; v1=Cc[:,:2]-A[:,:2]; v2=p[:2]-A[:,:2]
        d=v0[:,0]*v1[:,1]-v0[:,1]*v1[:,0]; ok=np.abs(d)>1e-12; dd=np.where(ok,d,1)
        u=(v2[:,0]*v1[:,1]-v2[:,1]*v1[:,0])/dd; w=(v0[:,0]*v2[:,1]-v0[:,1]*v2[:,0])/dd
        m=ok&(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)
        if not m.any(): return False
        z=A[m,2]+u[m]*(B[m,2]-A[m,2])+w[m]*(Cc[m,2]-A[m,2]); return bool((np.abs(z-p[2])<0.03).any())
    hor=[];ver=[]
    for ch in C:
        if ch['k']!=RED or ch['inst'] is not None or len(ch['f'])==0: continue
        P=ch['v'][ch['f']]
        rib=_in(P,RIB)&~_in(P,SPI)
        if not rib.any(): continue
        Q=P[rib]; n=np.cross(Q[:,1]-Q[:,0],Q[:,2]-Q[:,0]); n/=np.maximum(np.linalg.norm(n,axis=1),1e-12)[:,None]
        hor.append(Q[np.abs(n[:,2])>0.5]); ver.append(Q[np.abs(n[:,2])<=0.5])
        ch['f']=ch['f'][~rib]
    hor=np.concatenate(hor); ver=np.concatenate(ver)
    # split the horizontal faces at the glass / soffit edge, drop those lying on the soffit plane
    XE=-1.98
    parts=np.concatenate([_clipx(hor,XE,True),_clipx(hor,XE,False)])
    drop=np.array([covered(t.mean(0)) for t in parts],bool)
    keep=parts[~drop]
    # eco12 (Surf 8 Dec 2026): no top board inside the building, the frame stays open from above; only the underside (and the
    # 0.6 m sides) are boarded. A horizontal face with another ribbon face 0.1-0.8 m straight below it is a top face.
    zt=np.array([_below(keep,t.mean(0)) for t in keep],bool)
    c_=keep.mean(1); inside=zt&(c_[:,1]>YB[0])&(c_[:,1]<YB[1])
    top_off=_area(keep[inside]); keep=keep[~inside]
    # eco12: the Edge-side glass line (x -1.96, +1.0 to +3.6) ran up into the box where its underside drops to +3.2 / +2.8;
    # the glass head stops at the box underside (sealed), clear of the ribbon frame inside the box
    nglass=0
    for ch in C:
        nm=((mats.get(ch['k']) or {}).get('names') or [''])[0]
        if ch['inst'] is not None or 'Glass' not in nm or not len(ch['v']): continue
        V=ch["v"]; cand=np.where((np.abs(V[:,0]+1.963)<0.03)&(V[:,1]>RIB[2])&(V[:,1]<RIB[3])&(V[:,2]>2.0)&(V[:,2]<4.5))[0]
        for i in cand:
            zb=_under(parts,V[i])
            if zb is not None and V[i,2]>zb+0.005:
                if nglass==0 or ch['v'] is V: ch['v']=V=V.copy()
                V[i,2]=zb; nglass+=1
    G=np.concatenate([keep,ver]); C.append(dict(k=GYP,v=G.reshape(-1,3),f=np.arange(len(G)*3).reshape(-1,3),inst=None))
    zc=keep.mean(1)[:,2]
    return dict(glass_heads_to_underside=nglass,top_inside_removed_m2=round(top_off,1),faces_on_soffit_removed=int(drop.sum()),m2_removed=round(_area(parts[drop]),1),
                board_m2=round(_area(keep),1),side_m2=round(_area(ver),1),total_gyp_m2=round(_area(keep)+_area(ver),1))
