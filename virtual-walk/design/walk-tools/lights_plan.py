# Plan extra light fixtures (Surf, 29 Nov: "front must be bright to attract people, climbing walls must be bright").
# 1) wall-wash floodlights aimed at every climbing wall face  2) up/down wall lights on the columns under the front L2.
# Output lights2.json: fixtures with position, aim, cone, mount (rod up to ceiling or column bracket). Model coords (x,y,z up).
import geo,numpy as np,json,math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
mats,C=geo.load('mz19s')
VV=[];FF=[];o=0;W=[]
for c in C:
    v=c['v']; f=c['f']
    insts=c['inst'] if c['inst'] is not None else [np.zeros(3)]
    nm=((mats.get(c['k']) or {}).get('names') or ['?'])[0]; lay=c['k'].split('#')[0]
    for t in insts:
        VV.append(v+t); FF.append(f+o); o+=len(v)
    if lay=='climb' and c['inst'] is None and not nm.startswith(('hold','Wool')):
        T=v[f]; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); a=np.linalg.norm(n,axis=1)/2; ok=a>0.25
        W.append(np.concatenate([T[ok].mean(1),n[ok]/(2*a[ok,None]),a[ok,None]],1))
V=np.concatenate(VV); F=np.concatenate(FF); bvh=BVHTree.FromPolygons(V.tolist(),F.tolist()); W=np.concatenate(W)
rng=np.random.default_rng(3)
def fp(c,n,k=10):
    n=Vector(n); t=n.orthogonal().normalized(); b=n.cross(t); s=0
    for i in range(k):
        u,v=rng.random(2); r=math.sqrt(u); a=2*math.pi*v; d=(t*r*math.cos(a)+b*r*math.sin(a)+n*math.sqrt(1-u)).normalized()
        h=bvh.ray_cast(Vector(c)+n*0.03,d,10.0); s+=h[3] if h[0] is not None else 10.0
    return s/k
faces=[]
for c0,c1,c2,n0,n1,n2,a in W:
    c=(c0,c1,c2); n=np.array([n0,n1,n2]); f1=fp(c,n); f2=fp(c,-n)
    if max(f1,f2)<1.2: continue
    if f2>f1: n=-n
    if abs(n[2])>0.85 or c2<1.0: continue           # tops, roofs, floor-level bits
    faces.append((np.array(c),n,a))
print('wall faces',len(faces),'area',round(sum(f[2] for f in faces),1))
# greedy clusters: same facing, within 2.6 m
faces.sort(key=lambda f:-f[2]); used=[False]*len(faces); cl=[]
for i,(c,n,a) in enumerate(faces):
    if used[i]: continue
    idx=[j for j,(c2,n2,a2) in enumerate(faces) if not used[j] and np.dot(n[:2],n2[:2])>0.6*np.linalg.norm(n[:2])*max(np.linalg.norm(n2[:2]),1e-6) and np.linalg.norm((c2-c)[:2])<2.6 and abs(c2[2]-c[2])<3.0]
    for j in idx: used[j]=True
    A=sum(faces[j][2] for j in idx)
    if A<4.0: continue
    cc=sum(faces[j][0]*faces[j][2] for j in idx)/A; nn=sum(faces[j][1]*faces[j][2] for j in idx); nn/=np.linalg.norm(nn)
    R=max(np.linalg.norm(faces[j][0]-cc) for j in idx)
    cl.append((cc,nn,A,R))
print('clusters',len(cl))
def up_hit(p,maxd=20):
    h=bvh.ray_cast(Vector(p),Vector((0,0,1)),maxd); return (p[2]+h[3]) if h[0] is not None else None
def floor_z(p):
    h=bvh.ray_cast(Vector(p),Vector((0,0,-1)),30); return (p[2]-h[3]) if h[0] is not None else 1.0
out=[]
def los(p,cc,nn,tg):
    ok=0
    for du,dv in ((0,0),(0.7,0),(-0.7,0),(0,0.7),(0,-0.7)):
        t=cc+nn*0.5+tg*du+np.array([0,0,1.0])*dv; dvv=t-p; r=np.linalg.norm(dvv)
        if bvh.ray_cast(Vector(p),Vector(dvv/r),r)[0] is None: ok+=1
    return ok
for cc,nn,A,R in cl:
    nh=np.array([nn[0],nn[1],0.0]); l=np.linalg.norm(nh)
    if l<0.2: continue
    nh/=l; tg=np.array([-nh[1],nh[0],0.0]); best=None
    for sh in (0,1.5,-1.5):
        for d in (3.5,2.8,2.2,1.6):
            q=cc+nh*d+tg*sh; zc=up_hit((q[0],q[1],cc[2]))
            if zc is None: continue
            for z in (max(zc-3.0,min(cc[2]+2.6,zc-0.35)),max(zc-4.6,min(cc[2]+2.6,zc-0.35)),max(zc-4.6,min(cc[2]+1.4,zc-0.35))):
                p=np.array([q[0],q[1],z])
                if z-floor_z(p)<2.5 or zc-z>4.65: continue
                k=los(p,cc,nn,tg)
                if k>=3 and (best is None or k>best[0]): best=(k,p,zc)
            if best is not None and best[0]==5: break
        if best is not None and best[0]==5: break
    if best is None: print('no spot for',cc.round(1),nn.round(2),round(A,1)); continue
    k,p,zc=best; dv=cc-p; r=np.linalg.norm(dv); cos=max(0.35,float(np.dot(-dv/r,nn)))
    out.append(dict(type='flood',p=p.round(3).tolist(),aim=cc.round(3).tolist(),r=round(float(r),2),cos=round(cos,2),A=round(float(A),1),
                    cone=round(float(min(125,max(70,2*math.degrees(math.atan((R+0.8)/r))))),0),rod=round(float(zc),3),zone='climb'))
# thin out floods closer than 1.6 m with similar aim
keep=[]
for o_ in sorted(out,key=lambda o:-o['A']):
    if all(np.linalg.norm(np.array(o_['p'])-np.array(k['p']))>1.6 or np.linalg.norm(np.array(o_['aim'])-np.array(k['aim']))>2.5 for k in keep): keep.append(o_)
print('floods',len(out),'->',len(keep),'covered area',round(sum(k['A'] for k in keep),1))
# front columns: up/down wall lights
DL=[p for p in json.load(open('downlights.json')) if p[0]<-1.3 and 3.1<p[2]<4.05]
sc=[]
for y in (67.75,74.65,81.55,88.45,97.45,104.05,110.65,117.25):
    for x,dx in ((-4.99,1),(-1.96,-1)):
        px=x+dx*0.16; zf=floor_z((px+dx*0.3,y,2.2)); zc=up_hit((px+dx*0.3,y,zf+1.2))
        if zc is None or zc-zf>4.5 or zc-zf<2.0: continue
        sc.append(dict(type='updown',p=[round(px,3),y,round(zf+1.85,3)],dx=dx,soffit=round(zc,3),floor=round(zf,3),zone='front'))
print('front up/down',len(sc),[ (s['p'],s['soffit']) for s in sc][:4])
json.dump(dict(floods=keep,updown=sc),open('lights2.json','w'),indent=0)
for k in keep[:60]: print(k['p'],'->',k['aim'],'r',k['r'],'A',k['A'],'cone',k['cone'],'rod',round(k['rod']-k['p'][2],1))
