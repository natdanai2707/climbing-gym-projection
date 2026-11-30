# usage: python3 fix30_walk.py <in walk.json> <out walk.json>
import json,sys
from fix30 import *
w=json.load(open(sys.argv[1])); col=w['col']; n0=len(col)
dx0,dx1,dy0,dy1,za,zb=DOOR_L2; out=[]
for r in col:
    x0,x1,z0,z1,a,b=r; y0,y1=-z1,-z0
    if x0<dx1 and x1>dx0 and y0<dy1 and y1>dy0 and a<zb and b>za:
        for c0,c1,e0,e1 in ((x0,dx0,y0,y1),(dx1,x1,y0,y1),(max(x0,dx0),min(x1,dx1),y0,dy0),(max(x0,dx0),min(x1,dx1),dy1,y1)):
            if c1-c0>1e-3 and e1-e0>1e-3: out.append([round(c0,3),round(c1,3),round(-e1,3),round(-e0,3),a,b])
        if a<za-0.05: out.append([max(x0,dx0),min(x1,dx1),z0,z1,a,za])       # keep what is below the door (floor structure)
        if b>zb+0.05: out.append([max(x0,dx0),min(x1,dx1),z0,z1,zb,b])       # and above it
    else: out.append(r)
out+=COL_ADD; w['col']=out; json.dump(w,open(sys.argv[2],'w'),separators=(',',':')); print('col',n0,'->',len(out))
