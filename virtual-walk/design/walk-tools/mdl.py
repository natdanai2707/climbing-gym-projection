# shared loader: mz19s model (architecture + real steel) with per-triangle chunk info and a BVH
import geo,numpy as np,bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
mats,C=geo.load('mz19s'); VV=[];FF=[];TC=[];o=0
for ci,c in enumerate(C):
    for t in (c['inst'] if c['inst'] is not None else [np.zeros(3)]):
        VV.append(c['v']+t); FF.append(c['f']+o); TC.append(np.full(len(c['f']),ci)); o+=len(c['v'])
V=np.concatenate(VV); F=np.concatenate(FF); TC=np.concatenate(TC); bvh=BVHTree.FromPolygons(V.tolist(),F.tolist())
def name(ci): return ((mats.get(C[ci]['k']) or {}).get('names') or ['?'])[0]+'|'+C[ci]['k'].split('#')[0]
def ray(p,d,m=30):
    h=bvh.ray_cast(Vector(p),Vector(d),m); return (None,None) if h[0] is None else (h[3],int(TC[h[2]]))
def floor(x,y,z): 
    d,ci=ray((x,y,z),(0,0,-1)); return (None,None) if d is None else (z-d,ci)
