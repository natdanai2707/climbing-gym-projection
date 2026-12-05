"""Climbing-wall finish (mz20..mz24), shared by build_model.py (full design, with front L2) and build_eco.py
(economy design, no front L2): painted panels moved to the climbing layer, open strip above the L2 bouldering deck
closed, diagonal band paint, dense holds and volumes. apply(mats, C) changes mats and C in place."""
import numpy as np
STL='structure#(0.1, 0.025, 0.025)|0.75|0|0|0'
def apply(mats,C):
    # ---------------- mz20/mz21: climbing panels painted in the design's paint colours were not in the climbing layer
    #  B07 Copper Blaze -> sat in STRUCTURE (same key as the steel)        -> CW_red
    #  B03 Apricot Glow -> sat in interior "Dark Gray" (read as plain wall) -> CW_white
    # Move them to the climbing layer and give the climbable faces holds like the other panels.
    from scipy.sparse import coo_matrix as _coo
    from scipy.sparse.csgraph import connected_components as _cc
    CWR='climb#(0.25, 0.025, 0.025)|0.5|0|0|0'; CWW='climb#(0.85, 0.825, 0.8)|0.75|0|0|0'; APR='interior#(0.275, 0.275, 0.275)|0.5|0|0|0'
    for k in (CWR,CWW,APR): assert k in mats,k
    # (source key, target key, box, holds?)
    CP=[(STL,CWR,(-1.46,0.93,68.66,69.46,1.88,4.09),1),      # corner piece west of the under-deck wall
        (STL,CWR,(0.26,9.64,69.22,71.32,0.99,5.08),1),       # under the L2 bouldering deck
        (STL,CWR,(14.66,15.39,69.29,77.31,2.55,12.18),1),    # east tall wall
        (STL,CWR,(5.71,11.05,78.60,80.10,0.84,1.16),0),      # boulder plinth
        (STL,CWR,(4.05,11.05,79.89,82.80,0.84,1.16),0),      # boulder plinth top / underside
        (APR,CWW,(-1.46,1.13,68.66,69.52,1.29,3.01),1),      # Apricot strips, corner
        (APR,CWW,(-1.46,1.60,69.32,70.49,7.55,8.29),1),
        (APR,CWW,(-1.46,9.11,68.66,71.33,0.99,4.59),1),      # under-deck wall
        (APR,CWW,(-1.46,12.27,69.38,70.49,6.47,8.29),1),     # wall above the L2 bouldering deck
        (APR,CWW,(14.74,15.46,69.29,77.31,2.22,8.42),1)]     # east tall wall
    cp_tris=[]; moved={}
    for ch in list(C):
        if ch['inst'] is not None or ch['k'] not in (STL,APR) or len(ch['f'])==0: continue
        V=ch['v']; F=ch['f']; Vr=np.round(V,3); u,inv=np.unique(Vr,axis=0,return_inverse=True); inv=inv.ravel(); Fi=inv[F]
        r=np.concatenate([Fi[:,0],Fi[:,1]]); cc=np.concatenate([Fi[:,1],Fi[:,2]]); n=len(u)
        _,lab=_cc(_coo((np.ones(len(r)),(r,cc)),shape=(n,n)),directed=False); fl=lab[Fi[:,0]]
        take={}
        for L in np.unique(fl):
            m=fl==L; Q=V[F[m]].reshape(-1,3); mn=Q.min(0); mx=Q.max(0)
            for src,dst,b,h in CP:
                if src==ch['k'] and mn[0]>=b[0] and mx[0]<=b[1] and mn[1]>=b[2] and mx[1]<=b[3] and mn[2]>=b[4] and mx[2]<=b[5]:
                    take.setdefault(dst,np.zeros(len(F),bool)); take[dst]|=m
                    if h: cp_tris.append(V[F[m]])
                    break
        allt=np.zeros(len(F),bool)
        for dst,m in take.items():
            C.append(dict(k=dst,v=V.copy(),f=F[m].copy(),inst=None)); allt|=m; moved[dst]=moved.get(dst,0)+int(m.sum())
        ch['f']=F[~allt]
    print('painted climbing panels moved to climb layer:',moved)
    HK=sorted([k for k,m in mats.items() if k.startswith('climb#') and m.get('names') and m['names'][0].startswith('hold_')])
    rng=np.random.default_rng(20)
    ALL=[]; HOLDP=[]
    for ch in C:
        if ch['inst'] is None and len(ch['f']):
            P_=ch['v'][ch['f']]; ALL.append(P_)
            if ch['k'] in HK: HOLDP.append(P_.mean(1))
    ALL=np.concatenate(ALL); AMN=ALL.min(1); AMX=ALL.max(1); HOLDP=np.concatenate(HOLDP)
    def _hit(o,d,L):
        m=np.all((AMN<=np.maximum(o,o+d*L)+1e-6)&(AMX>=np.minimum(o,o+d*L)-1e-6),1); T=ALL[m]
        if len(T)==0: return False
        e1=T[:,1]-T[:,0]; e2=T[:,2]-T[:,0]; p_=np.cross(d,e2); det=(e1*p_).sum(1); ok=np.abs(det)>1e-12
        iv=np.where(ok,1/np.where(ok,det,1),0); s_=o-T[:,0]; uu=(s_*p_).sum(1)*iv; q=np.cross(s_,e1); vv=(d*q).sum(1)*iv; t=(e2*q).sum(1)*iv
        return bool((ok&(uu>=0)&(vv>=0)&(uu+vv<=1)&(t>1e-3)&(t<L)).any())
    ROOM=np.array([7.0,76.0,3.0]); placed=[]; hold_parts={}
    def _near(pt):
        if (np.linalg.norm(HOLDP-pt,axis=1)<0.35).any(): return True
        return bool(placed) and (np.linalg.norm(np.array(placed)-pt,axis=1)<0.35).any()
    for P in cp_tris:
        nrm=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); ar=np.linalg.norm(nrm,axis=1)/2; nrm=nrm/np.maximum(2*ar,1e-12)[:,None]
        side=np.sign(((ROOM-P.mean(1))*nrm).sum(1)); nrm=nrm*side[:,None]
        ok=(ar>0.05)&(nrm[:,2]<0.7)
        for ti in np.where(ok)[0]:
            want=int(rng.poisson(2.5*ar[ti])); tries=0
            while want>0 and tries<40:
                tries+=1; a_,b_=rng.random(2)
                if a_+b_>1: a_,b_=1-a_,1-b_
                w=np.array([1-a_-b_,a_,b_])
                if w.min()<0.06: continue
                pt=w@P[ti]; nn=nrm[ti]
                if _near(pt): continue
                if _hit(pt+nn*0.01,nn,0.6): continue
                placed.append(pt); want-=1
                t1=np.cross(nn,[0,0,1.0]); t1=t1/np.linalg.norm(t1) if np.linalg.norm(t1)>1e-6 else np.array([1.0,0,0]); t2=np.cross(nn,t1)
                R=rng.uniform(0.06,0.16); H=rng.uniform(0.04,0.11); ang=rng.uniform(0,np.pi); sq=rng.uniform(0.6,1.0)
                ring=[pt+nn*0.004+R*(np.cos(ang+k*np.pi/3)*t1+sq*np.sin(ang+k*np.pi/3)*t2) for k in range(6)]
                apex=pt+nn*H+rng.uniform(-0.3,0.3)*R*t1
                hv=np.array(ring+[apex,pt+nn*0.004]); hf=[]
                for k in range(6): hf+= [[k,(k+1)%6,6],[(k+1)%6,k,7]]
                hold_parts.setdefault(HK[int(rng.integers(len(HK)))],[]).append((hv,np.array(hf)))
    for kk,parts in hold_parts.items():
        v=[];f=[];o=0
        for pv,pf in parts: v.append(pv); f.append(pf+o); o+=len(pv)
        C.append(dict(k=kk,v=np.concatenate(v),f=np.concatenate(f),inst=None))
    print('holds added on painted panels:',len(placed))
    # ---------------- mz24: the wall above the L2 bouldering deck had an open diagonal strip (missing in the source model,
    # about 13 m long, 1.3-1.9 m tall, between z 6.7 and 10.0): close it so the climbing wall is one continuous surface.
    GAP_U=[(-1.45,69.11,10.02),(1.76,70.40,9.50),(3.33,70.50,9.55),(7.08,69.75,8.83),(9.24,69.40,7.98),(11.82,70.14,7.27),(12.25,70.33,7.03)]
    GAP_L=[(-1.45,69.33,8.15),(1.59,70.48,8.28),(4.48,70.48,8.28),(7.08,70.00,7.56),(9.48,69.51,7.14),(11.96,70.21,6.79),(12.25,70.34,6.67)]
    def _snap(pts):        # use the exact vertex positions of the neighbouring panels
        allv=np.concatenate([ch['v'] for ch in C if ch['inst'] is None and ch['k'].startswith('climb#') and len(ch['v'])])
        out=[]
        for q in pts:
            d=np.linalg.norm(allv-np.array(q),axis=1); out.append(allv[d.argmin()] if d.min()<0.02 else np.array(q,float))
        return out
    U=_snap(GAP_U); Lw=_snap(GAP_L); gv=U+Lw; nU=len(U); gf=[]; i=j=0
    while i<nU-1 or j<len(Lw)-1:
        if j>=len(Lw)-1 or (i<nU-1 and U[i+1][0]<=Lw[j+1][0]): gf.append([i,i+1,nU+j]); i+=1
        else: gf.append([i,nU+j+1,nU+j]); j+=1
    C.append(dict(k=CWW,v=np.array(gv),f=np.array(gf),inst=None))
    _ga=sum(0.5*np.linalg.norm(np.cross(gv[b]-gv[a],gv[c]-gv[a])) for a,b,c in gf)
    print('wall gap above the L2 deck closed:',len(gf),'tris',round(float(_ga),1),'m2')
    # ---------------- mz23: climbing wall finish like a real gym (Surf's reference photo, 30 Nov):
    #  * paint = white base with large diagonal bands running across the panels (not one colour per facet)
    #  * holds everywhere, dense (about 7 per m2), mixed sizes, rounded shapes, a few big volumes,
    #    colour mix led by orange / purple / grey-black / blue, some green and red
    from scipy.spatial import cKDTree as _KD
    def _addmat(key,col,rough,name):
        if key not in mats: mats[key]=dict(color=list(col),rough=rough,metal=0.0,glass=0.0,emit=0.0,names=[name])
        return key
    PW =CWW                                                                         # white base
    PR =_addmat('climb#(0.6, 0.03, 0.03)|0.6|0|0|0',(0.60,0.03,0.03),0.6,'CW_band_red')
    PRL=_addmat('climb#(0.85, 0.25, 0.2)|0.6|0|0|0',(0.85,0.25,0.20),0.6,'CW_band_coral')
    PB =_addmat('climb#(0.03, 0.03, 0.035)|0.6|0|0|0',(0.03,0.03,0.035),0.6,'CW_band_black')
    HG =_addmat('climb#(0.3, 0.3, 0.32)|0.5|0|0|0',(0.30,0.30,0.32),0.55,'hold_grey')
    CWB='climb#(0.025, 0.025, 0.025)|0.5|0|0|0'; CWWD='climb#(0.275, 0.125, 0.05)|0.75|0|0|0'
    PANEL={CWR,CWW,CWB,CWWD}
    HKEYS=set(HK)|{HG}
    # A. remove every existing hold (hold keys, plus the black holds that share the CW_black key)
    nh=0
    for ch in C:
        if ch['inst'] is not None or len(ch['f'])==0: continue
        if ch['k'] in HKEYS: nh+=len(ch['f']); ch['f']=ch['f'][:0]; continue
        if ch['k']==CWB:
            V=ch['v']; F=ch['f']; Vr=np.round(V,3); u,inv=np.unique(Vr,axis=0,return_inverse=True); inv=inv.ravel(); Fi=inv[F]
            r=np.concatenate([Fi[:,0],Fi[:,1]]); cc=np.concatenate([Fi[:,1],Fi[:,2]]); n=len(u)
            _,lab=_cc(_coo((np.ones(len(r)),(r,cc)),shape=(n,n)),directed=False); fl=lab[Fi[:,0]]
            kill=np.zeros(len(F),bool)
            for L in np.unique(fl):
                m=fl==L; Q=V[F[m]].reshape(-1,3)
                if (Q.max(0)-Q.min(0)).max()<0.45: kill|=m
            nh+=int(kill.sum()); ch['f']=F[~kill]
    print('old holds removed (tris):',nh)
    # B. repaint: s = z + 0.5*u, u runs along the walls (x on the south wall, y on the east wall) -> diagonal bands
    def band_s(P): return P[...,2]+0.5*(P[...,0]+(P[...,1]-69.0))
    PER=11.0; BANDS=[(0.0,4.6,PW),(4.6,7.0,PR),(7.0,7.6,PRL),(7.6,8.0,PB),(8.0,11.0,PW)]
    def _clip(poly,lo,hi):
        out=poly
        for sgn,lim in ((1,lo),(-1,hi)):
            res=[]; m=len(out)
            for i in range(m):
                A_=out[i]; B_=out[(i+1)%m]; fa=sgn*(band_s(A_)-lim); fb=sgn*(band_s(B_)-lim)
                if fa>=0: res.append(A_)
                if (fa>=0)!=(fb>=0): t=fa/(fa-fb); res.append(A_+t*(B_-A_))
            out=res
            if len(out)<3: return []
        return out
    paint={}
    for ch in C:
        if ch['inst'] is not None or ch['k'] not in PANEL or len(ch['f'])==0: continue
        P=ch['v'][ch['f']]
        for T in P:
            sv=band_s(T); k0=int(np.floor(sv.min()/PER)); k1=int(np.floor(sv.max()/PER))
            for kp in range(k0,k1+1):
                for lo,hi,key in BANDS:
                    lo_=kp*PER+lo; hi_=kp*PER+hi
                    if sv.max()<lo_ or sv.min()>=hi_: continue
                    poly=_clip([T[0],T[1],T[2]],lo_,hi_)
                    for i in range(1,len(poly)-1):
                        tri=np.array([poly[0],poly[i],poly[i+1]])
                        if np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))>1e-7: paint.setdefault(key,[]).append(tri)
        ch['f']=ch['f'][:0]
    for key,tris in paint.items():
        T=np.array(tris); C.append(dict(k=key,v=T.reshape(-1,3),f=np.arange(len(T)*3).reshape(-1,3),inst=None))
    print('repainted climbing faces:',{mats[k]['names'][0]:len(v) for k,v in paint.items()})
    # C. holds
    CLF=np.concatenate([np.array(v) for v in paint.values()])
    ALL=[]
    for ch in C:
        if ch['inst'] is None and len(ch['f']): ALL.append(ch['v'][ch['f']])
    ALL=np.concatenate(ALL); AMN=ALL.min(1); AMX=ALL.max(1)
    HMIX=[('climb#(0.8, 0.15, 0.0)|0.5|0|0|0',22),('climb#(0.9, 0.55, 0.0)|0.5|0|0|0',6),('climb#(0.275, 0.05, 0.425)|0.5|0|0|0',20),
          (HG,12),(CWB,8),('climb#(0.025, 0.15, 0.675)|0.5|0|0|0',13),('climb#(0.0, 0.45, 0.575)|0.5|0|0|0',4),
          ('climb#(0.025, 0.4, 0.075)|0.5|0|0|0',7),('climb#(0.675, 0.025, 0.025)|0.5|0|0|0',4),('climb#(0.875, 0.15, 0.4)|0.5|0|0|0',4)]
    for k,_ in HMIX: assert k in mats,k
    HW=np.array([w for _,w in HMIX],float); HW/=HW.sum()
    VOLK=['climb#(0.025, 0.15, 0.675)|0.5|0|0|0','climb#(0.275, 0.05, 0.425)|0.5|0|0|0',HG]
    nrm=np.cross(CLF[:,1]-CLF[:,0],CLF[:,2]-CLF[:,0]); ar=np.linalg.norm(nrm,axis=1)/2; nrm=nrm/np.maximum(2*ar,1e-12)[:,None]
    # group coplanar pieces back into faces so density is per face, not per band slice
    fkey=np.round(np.c_[nrm*20,(nrm*CLF.mean(1)).sum(1,keepdims=True)*5]).astype(int)
    _,fid=np.unique(fkey,axis=0,return_inverse=True); fid=fid.ravel()
    pts=[];rads=[]; parts={}
    def _free(pt,r):
        if not pts: return True
        d,i=_KD(np.array(pts)).query(pt,k=min(6,len(pts)))
        d=np.atleast_1d(d); i=np.atleast_1d(i)
        return all(d[j]>=r+rads[i[j]]+0.04 for j in range(len(d)))
    def _hold(pt,nn,R,H,key):
        t1=np.cross(nn,[0,0,1.0]); t1=t1/np.linalg.norm(t1) if np.linalg.norm(t1)>1e-6 else np.array([1.0,0,0]); t2=np.cross(nn,t1)
        ang=rng.uniform(0,2*np.pi); sq=rng.uniform(0.45,1.0); NS=8
        ring0=[pt+nn*0.003+R*(np.cos(ang+k*2*np.pi/NS)*t1+sq*np.sin(ang+k*2*np.pi/NS)*t2)*rng.uniform(0.85,1.1) for k in range(NS)]
        off=rng.uniform(-0.25,0.25)*R*t1+rng.uniform(-0.25,0.25)*R*t2
        ring1=[pt+off*0.5+nn*H*0.65+0.7*(q-pt-nn*0.003) for q in ring0]
        top=pt+off+nn*H
        v=np.array(ring0+ring1+[top]); f=[]
        for k in range(NS):
            a0,a1,b0,b1=k,(k+1)%NS,NS+k,NS+(k+1)%NS
            f+=[[a0,a1,b1],[a0,b1,b0],[b0,b1,2*NS]]
        parts.setdefault(key,[]).append((v,np.array(f)))
    def _volume(pt,nn,R,key):
        t1=np.cross(nn,[0,0,1.0]); t1=t1/np.linalg.norm(t1) if np.linalg.norm(t1)>1e-6 else np.array([1.0,0,0]); t2=np.cross(nn,t1)
        ang=rng.uniform(0,2*np.pi); base=[pt+nn*0.003+R*(np.cos(ang+k*2*np.pi/3)*t1+np.sin(ang+k*2*np.pi/3)*t2) for k in range(3)]
        apex=pt+nn*R*rng.uniform(0.45,0.8)+rng.uniform(-0.3,0.3)*R*t1
        parts.setdefault(key,[]).append((np.array(base+[apex]),np.array([[0,1,3],[1,2,3],[2,0,3]])))
    def _dist(o,d,L=6.0):
        m=np.all((AMN<=np.maximum(o,o+d*L)+1e-6)&(AMX>=np.minimum(o,o+d*L)-1e-6),1); T=ALL[m]
        if len(T)==0: return L
        e1=T[:,1]-T[:,0]; e2=T[:,2]-T[:,0]; p_=np.cross(d,e2); det=(e1*p_).sum(1); ok=np.abs(det)>1e-12
        iv=np.where(ok,1/np.where(ok,det,1),0); s_=o-T[:,0]; uu=(s_*p_).sum(1)*iv; q=np.cross(s_,e1); vv=(d*q).sum(1)*iv; t=(e2*q).sum(1)*iv
        h=ok&(uu>=0)&(vv>=0)&(uu+vv<=1)&(t>1e-3)&(t<L)
        return float(t[h].min()) if h.any() else L
    nholds=nvol=0; HOLD_D=7.0; VOL_D=0.12
    for F_ in np.unique(fid):
        m=np.where(fid==F_)[0]; A=ar[m].sum()
        if A<0.2 or abs(nrm[m[0],2])>=0.9: continue
        nn=nrm[m[0]]; c=(CLF[m].mean(1)*ar[m,None]).sum(0)/A
        da=_dist(c+nn*0.01,nn); db=_dist(c-nn*0.01,-nn)
        if max(da,db)<1.0: continue                      # hidden face (behind another panel)
        if db>da: nn=-nn                                 # outward = the side with more free space
        cdf=np.cumsum(ar[m])/A
        def sample():
            ti=m[np.searchsorted(cdf,rng.random())]; a_,b_=rng.random(2)
            if a_+b_>1: a_,b_=1-a_,1-b_
            return np.array([1-a_-b_,a_,b_])@CLF[ti]
        for _ in range(int(rng.poisson(VOL_D*A))):
            for _t in range(15):
                pt=sample(); R=rng.uniform(0.25,0.45)
                if _free(pt,R) and not _hit(pt+nn*0.01,nn,0.9):
                    _volume(pt,nn,R,VOLK[int(rng.integers(len(VOLK)))]); pts.append(pt); rads.append(R); nvol+=1; break
        want=int(round(HOLD_D*A)); tries=0
        while want>0 and tries<8*int(round(HOLD_D*A))+20:
            tries+=1; pt=sample(); u_=rng.random()
            R=rng.uniform(0.03,0.07) if u_<0.55 else (rng.uniform(0.07,0.12) if u_<0.9 else rng.uniform(0.12,0.2))
            if not _free(pt,R) or _hit(pt+nn*0.01,nn,0.6): continue
            H=R*rng.uniform(0.5,0.9); key=HMIX[int(rng.choice(len(HMIX),p=HW))][0]
            _hold(pt,nn,R,H,key); pts.append(pt); rads.append(R); want-=1; nholds+=1
    for kk,pp in parts.items():
        v=[];f=[];o=0
        for pv,pf in pp: v.append(pv); f.append(pf+o); o+=len(pv)
        C.append(dict(k=kk,v=np.concatenate(v),f=np.concatenate(f),inst=None))
    print('holds',nholds,'volumes',nvol)
