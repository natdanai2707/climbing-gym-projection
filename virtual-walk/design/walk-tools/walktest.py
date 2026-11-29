# offline walk test: same rules as the engine (groundAt: highest surface <= feet+0.5; collide: boxes vs radius 0.26, body 1.75 m)
import json,math,sys
W=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'walk.json')); RAD=.26; S=W['spiral']
def spi(x,z):
    tt=x-S['cx']; k=-z-S['cy']; rt=math.hypot(tt,k)
    if rt>S['R']+.05 or rt<S['RI']-.05: return -1e9
    ot=((S['aEnd']+S['sweep']-math.degrees(math.atan2(k,tt)))%360+360)%360
    return -1e9 if ot>S['sweep'] else S['z0']+(min(S['n']-1,math.floor(ot/(S['sweep']/S['n'])))+1)*(S['z1']-S['z0'])/S['n']
def ground(x,z,feet):
    g=-1e9
    for a in W['walk']:
        if a[0]<=x<=a[1] and a[2]<=z<=a[3] and a[4]<=feet+.5 and a[4]>g: g=a[4]
    h=spi(x,z)
    if h<=feet+.5 and h>g: g=h
    return g
def collide(p):
    for c in W['col']:
        if p[1]>=c[5]-.06 or p[1]+1.75<=c[4]: continue
        x0,x1,z0,z1=c[0]-RAD,c[1]+RAD,c[2]-RAD,c[3]+RAD
        if x0<p[0]<x1 and z0<p[2]<z1:
            d=[p[0]-x0,x1-p[0],p[2]-z0,z1-p[2]]; m=min(d); i=d.index(m)
            if i==0:p[0]=x0
            elif i==1:p[0]=x1
            elif i==2:p[2]=z0
            else:p[2]=z1
def run(name,pts,expect=None,z0=None):
    x,y=pts[0]; p=[x,0,-y]; p[1]=ground(p[0],p[2],z0 if z0 is not None else 20) if z0 is not None else ground(p[0],p[2],1.2)
    for i,(tx,ty) in enumerate(pts[1:],1):
        for _ in range(4000):
            dx,dz=tx-p[0],-ty-p[2]; d=math.hypot(dx,dz)
            if d<0.12: break
            st=min(.04,d); q=[p[0]+dx/d*st,p[1],p[2]+dz/d*st]; g=ground(q[0],q[2],p[1])
            if g<-1e8: break
            q[1]=g; collide(q)
            if math.hypot(q[0]-p[0],q[2]-p[2])<.004: break
            p=q
        else: pass
        if math.hypot(tx-p[0],-ty-p[2])>0.3:
            ok=(expect=='blocked'); print(('OK  ' if ok else 'FAIL'),name,'stopped before point',i,'at x %.2f y %.2f z %.2f'%(p[0],-p[2],p[1]),'(expected block)' if ok else ''); return ok
    ok=expect is None or (expect!='blocked' and abs(p[1]-expect)<0.11)
    print(('OK  ' if ok else 'FAIL'),name,'end x %.2f y %.2f z %.2f'%(p[0],-p[2],p[1]),'' if expect is None else 'expected %s'%expect); return ok
R=[]
R.append(run('street -> front steps -> entrance deck',[(-9,93.2),(-5.6,93.2),(-3.3,93.2)],1.0,z0=0.5))
R.append(run('entrance door north (y 96.65) deck -> lobby',[(-3.3,96.65),(-1.0,96.65),(2.9,93.5)],1.0))
R.append(run('entrance door south (y 89.35) lobby -> deck',[(0.0,89.35),(-3.2,89.35)],1.0))
R.append(run('gate to climbing zone',[(9.16,90.2),(9.16,86.8),(5,80)],1.0))
R.append(run('gate to Edge',[(10.06,95.8),(10.06,99.2),(8,108)],1.0))
R.append(run('Edge front door',[(0.5,111.3),(-3.2,111.3)],1.0))
for i,(x,y) in enumerate([(6.25,94.63),(8.55,88.85),(8.55,90.15),(8.55,91.15),(10.66,92.45),(10.66,96.65)]): R.append(run(f'room door {i+1} at x {x} y {y}',[(x-0.9,y),(x+0.9,y)],1.0))
R.append(run('storage door climbing zone',[(15.48,83.5),(15.48,85.4)],1.0))
R.append(run('scissor stair lower flight floor -> landing +3.8',[(0.02,72.8),(0.02,77.95)],3.8))
R.append(run('scissor stair upper flight landing -> L2 bouldering +6.3',[(0.02,77.95),(-0.98,78.0),(-0.98,73.6),(3.0,72.0)],6.3,z0=3.8))
R.append(run('landing -> front L2 climbing side, south end',[(0.02,77.95),(-3.0,78.05),(-3.0,70.0)],3.4,z0=3.8))
R.append(run('front L2 climbing side -> barrier at y 88.4',[(-3.0,80.0),(-3.0,89.5)],'blocked',z0=3.8))
arc=[(S['cx']+0.85*math.cos(math.radians(a)),S['cy']+0.85*math.sin(math.radians(a))) for a in range(36,-181,-12)]
R.append(run('spiral stair lobby -> walkway +4.2',[(2.6,96.6)]+arc+[(0.45,95.38),(0.6,96.5)],4.2))
R.append(run('walkway -> central front L2 -> glass door -> Edge-side front L2',[(0.6,96.5),(-1.6,96.5),(-2.02,96.9),(-2.02,98.6),(-3.0,105.0)],3.8,z0=4.2))
R.append(run('walkway -> co-working',[(0.6,96.5),(2.6,96.9),(8.0,89.5)],4.2,z0=4.2))
R.append(run('front L2 Edge side to north end',[(-3.0,100.0),(-3.0,116.5)],3.4,z0=4.2))
print('PASS',sum(R),'of',len(R))
