# find unguarded drops on upper floors using the walk surfaces and colliders of walk.json (three coords: x, z=-y, h)
import json,numpy as np,sys
w=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'wsite_v3/walk.json')); Wk=np.array(w['walk']); Co=np.array(w['col'])
def ground(x,z,h):
    m=(Wk[:,0]<=x)&(Wk[:,1]>=x)&(Wk[:,2]<=z)&(Wk[:,3]>=z)&(Wk[:,4]<=h+0.5)
    return Wk[m,4].max() if m.any() else -99
def blocked(x0,z0,x1,z1,h):
    a0,a1=min(x0,x1)-0.02,max(x0,x1)+0.02; b0,b1=min(z0,z1)-0.02,max(z0,z1)+0.02
    m=(Co[:,0]<a1)&(Co[:,1]>a0)&(Co[:,2]<b1)&(Co[:,3]>b0)&(Co[:,4]<h+0.95)&(Co[:,5]>h+0.25)
    return m.any()
pts=[]
for x in np.arange(-5.0,17.0,0.1):
    for z in np.arange(-118.0,-67.0,0.1):
        for h in set(Wk[(Wk[:,0]<=x)&(Wk[:,1]>=x)&(Wk[:,2]<=z)&(Wk[:,3]>=z)&(Wk[:,4]>=3.3)&(Wk[:,4]<=6.6),4].tolist()):
            if blocked(x-0.03,z-0.03,x+0.03,z+0.03,h-0.2): continue   # inside furniture etc.
            for dx,dz in ((0.3,0),(-0.3,0),(0,0.3),(0,-0.3)):
                g=ground(x+dx,z+dz,h)
                if g<h-0.6 and not blocked(x,z,x+dx,z+dz,h): pts.append((round(x,1),round(-z,1),round(h,2),dx,-dz,round(float(g),2)))
pts=[p for p in pts if p[0]<15.3 and (min(abs(p[2]-l) for l in (3.4,3.6,3.8,4.0,4.2,6.3))<0.03)]; print(len(pts))
# cluster
pts.sort(); cl=[]
for p in pts:
    for c in cl:
        if abs(c[-1][0]-p[0])<=0.31 and abs(c[-1][1]-p[1])<=0.31 and abs(c[-1][2]-p[2])<0.3 or any(abs(q[0]-p[0])<=0.21 and abs(q[1]-p[1])<=0.21 and abs(q[2]-p[2])<0.3 for q in c[-30:]): c.append(p); break
    else: cl.append([p])
for c in cl:
    a=np.array([q[:3] for q in c]); print(len(c),'x',a[:,0].min(),a[:,0].max(),'y',a[:,1].min(),a[:,1].max(),'h',a[:,2].min(),a[:,2].max(),'dir',sorted(set((q[3],q[4]) for q in c))[:3],'below',min(q[5] for q in c))
