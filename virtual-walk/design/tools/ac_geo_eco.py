"""Envelope areas / floors per AC zone for ac_load_eco.py. Run in design/tools: PYTHONPATH=. python3 ac_geo_eco.py ../ac_geo_eco.json"""
import numpy as np,geo,json,sys
from shapely.geometry import Polygon
from shapely.ops import unary_union
mats,C=geo.load('../../model/eco')
YS=97.56; XB=(-5.2,17.2); YB=(67.4,117.8)
def side(y): return 'S' if y<YS else 'N'
acc={}
def add(key,poly):
    acc.setdefault(key,[]).append(poly)
for ch in C:
    if ch['inst'] is not None or not len(ch['f']): continue
    lay=ch['k'].split('#')[0]
    if lay not in ('roof','wall'): continue
    glass=ch['k'].split('|')[3]!='0'
    names=(mats.get(ch['k']) or {}).get('names') or ['?']
    P=ch['v'][ch['f']]; n=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); l=np.linalg.norm(n,axis=1); ok=l>1e-8
    P=P[ok]; n=n[ok]/l[ok,None]; c=P.mean(1)
    inb=(c[:,0]>XB[0])&(c[:,0]<XB[1])&(c[:,1]>YB[0])&(c[:,1]<YB[1])&(c[:,2]>0.9)
    for t,nn,cc in zip(P[inb],n[inb],c[inb]):
        sd=side(cc[1])
        if abs(nn[2])>0.3:
            if cc[2]<4.4: kind='soffit' if (lay=='wall' and cc[0]<-1.8) else None
            else: kind='sky' if glass else 'roof'
            if kind: add((sd,kind),Polygon(t[:,:2]).buffer(0))
        else:
            ax=0 if abs(nn[0])>abs(nn[1]) else 1
            # perimeter only
            if ax==0 and not (cc[0]<-1.85 or cc[0]>16.6): continue
            if ax==1 and not (cc[1]<67.9 or cc[1]>117.4 or abs(cc[1]-YS)<0.2): continue
            ori={0:('W' if cc[0]<6 else 'E'),1:('S' if cc[1]<80 else ('N' if cc[1]>110 else 'G5'))}[ax]
            o=1-ax; q=t[:,[o,2]]
            add((sd,ori,'glass' if glass else 'opaque'),Polygon(q).buffer(0))
out={}
for k,v in sorted(acc.items()):
    a=unary_union([p for p in v if p.is_valid and p.area>0]).area; out['|'.join(k)]=round(a,1)
for k,v in out.items(): print(k,v)
json.dump(out,open(sys.argv[1],'w'),indent=1)
# floors from walk.json
W=json.load(open('../../model/eco/walk.json'))
fl={}
for r in W['walk']:
    x0,x1,z0,z1,h=r; y0,y1=-z1,-z0
    if h<0.9 or x1<-2.1 or x0>16.95 or y1<67.6 or y0>117.6: continue
    x0,x1=max(x0,-5),min(x1,17); y0,y1=max(y0,67.6),min(y1,117.6)
    for sd,(a,b) in (('S',(y0,min(y1,YS))),('N',(max(y0,YS),y1))):
        if b>a: fl.setdefault((sd,round(h,1)),[]).append(Polygon([(x0,a),(x1,a),(x1,b),(x0,b)]))
for k in sorted(fl): print('floor',k,round(unary_union(fl[k]).area,1))
