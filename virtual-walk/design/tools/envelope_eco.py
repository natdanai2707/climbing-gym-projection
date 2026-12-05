"""Economy plan cladding (Surf, 5 Dec 2026):
  * walls: BlueScope COLORBOND, white, 0.47 mm
  * parapets (all cladding above the roof line, both faces, incl. the gable infill above the roof): BlueScope ZINCALUME
    (bare zinc-aluminium, silver), 0.42 mm
Roof line: 5 deg gable, ridge at x 6.0. High zone (y <= 88.6, incl. the step wall on grid 4): top of roof +15.23 at the
walls, +16.18 at the ridge. Low zone: +7.03 at the walls, +7.98 at the ridge. Cladding faces are split along that line.
apply(mats, C) changes mats and C in place."""
import numpy as np
CLAD_NAME='Cladding_Metal'
T5=np.tan(np.radians(5.0)); RIDGE=6.0; HALF=10.85
def roof_z(x,y): return (15.23 if y<=88.6 else 7.03)+T5*(HALF-abs(x-RIDGE))
def _clip(poly,f,keep_pos):
    out=[]; m=len(poly)
    for i in range(m):
        A=poly[i]; B=poly[(i+1)%m]; fa=f(A); fb=f(B)
        ina=(fa>=0) if keep_pos else (fa<0); inb=(fb>=0) if keep_pos else (fb<0)
        if ina: out.append(A)
        if ina!=inb: t=fa/(fa-fb); out.append(A+t*(B-A))
    return out if len(out)>=3 else []
def apply(mats,C):
    src=[k for k,m in mats.items() if m and m.get('names') and m['names'][0]==CLAD_NAME]
    out={}; n_in=0
    for ch in C:
        if ch['inst'] is not None or ch['k'] not in src or len(ch['f'])==0: continue
        lay=ch['k'].split('#')[0]; P=ch['v'][ch['f']]; n_in+=len(P)
        for T in P:
            for side in (-1,1):                       # split at the ridge line first (roof line is linear on each side)
                half=_clip([T[0],T[1],T[2]],lambda p:side*(p[0]-RIDGE),True)
                if not half: continue
                ymid=float(np.mean([p[1] for p in half]))
                f=lambda p,ym=ymid:p[2]-roof_z(p[0],ym)
                for above in (True,False):
                    poly=_clip(half,f,above)
                    for i in range(1,len(poly)-1):
                        tri=np.array([poly[0],poly[i],poly[i+1]])
                        if np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))>1e-8:
                            out.setdefault((lay,above),[]).append(tri)
        ch['f']=ch['f'][:0]
    areas={}
    for (lay,above),tris in out.items():
        if above: key=f'{lay}#(0.55, 0.57, 0.58)|0.35|0.6|0|0'; col=(0.55,0.57,0.58); r,mt,nm=0.35,0.6,'ZINCALUME_0.42_parapet'
        else:     key=f'{lay}#(0.86, 0.86, 0.85)|0.45|0|0|0'; col=(0.86,0.86,0.85); r,mt,nm=0.45,0.0,'COLORBOND_white_0.47'
        mats.setdefault(key,dict(color=list(col),rough=r,metal=mt,glass=0.0,emit=0.0,names=[nm]))
        T=np.array(tris); C.append(dict(k=key,v=T.reshape(-1,3),f=np.arange(len(T)*3).reshape(-1,3),inst=None))
        a=0.5*np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1).sum(); areas[nm]=areas.get(nm,0)+round(float(a),1)
    return dict(cladding_tris_in=n_in,area_m2_both_faces=areas)
