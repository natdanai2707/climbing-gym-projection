# Add the extra fixtures of lights2.json (wall-wash floods + front up/down wall lights) with visible geometry,
# and set the power of the existing 52 downlight sources. Writes fixtures2.json (boxes for the walk glb).
# usage: python3 addlights2.py <in.blend> <out.blend> <W front dl> <W boulder dl> <E wall> <W up> <W down>
import bpy,sys,json,math
from mathutils import Vector
src,dst=sys.argv[1],sys.argv[2]; WF,WB,EW,WU,WD=[float(a) for a in sys.argv[3:8]]
bpy.ops.wm.open_mainfile(filepath=src); sc=bpy.context.scene
for o in [o for o in bpy.data.objects if o.name.startswith(('DL','FX'))]: bpy.data.objects.remove(o,do_unlink=True)
def mat(name,col,emit=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=.5
    if emit: b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=emit
    return m
BLK=mat('FXblk',(.025,.025,.025)); LIT=mat('FXlit',(1,.95,.875),8.0); boxes=[]
def box(m,x0,x1,y0,y1,z0,z1,n):
    boxes.append(('blk' if m is BLK else 'lit',[round(v,4) for v in (x0,x1,y0,y1,z0,z1)]))
    V=[(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]
    F=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    me=bpy.data.meshes.new(n); me.from_pydata(V,[],F); me.materials.append(m)
    ob=bpy.data.objects.new(n,me); sc.collection.objects.link(ob)
def spot(n,p,aim,W,cone,blend=.6,soft=.08):
    lt=bpy.data.lights.new(n,'SPOT'); lt.energy=W; lt.spot_size=math.radians(cone); lt.spot_blend=blend; lt.color=(1,.95,.875); lt.shadow_soft_size=soft
    lo=bpy.data.objects.new(n,lt); sc.collection.objects.link(lo); lo.location=p
    d=(Vector(aim)-Vector(p)).normalized(); lo.rotation_mode='QUATERNION'; lo.rotation_quaternion=Vector((0,0,-1)).rotation_difference(d)
n=0
for x,y,z in json.load(open('/home/claude/work/downlights.json')):
    front=x<-1.3 and 3.1<z<4.05; bould=5.9<z<6.0
    if not (front or bould): continue
    spot('DL%d'%n,(x,y,z-0.06),(x,y,z-5),WF if front else WB,180,.7); n+=1
L=json.load(open('/home/claude/work/lights2.json'))
for i,f in enumerate(L['floods']):
    x,y,z=f['p']; W=EW*f['r']**2*4*math.pi**2/f['cos']
    spot('FXf%d'%i,(x,y,z),f['aim'],W,f['cone'],.5,.12)
    box(BLK,x-.14,x+.14,y-.14,y+.14,z+.06,z+.2,'FXfh%d'%i); box(LIT,x-.1,x+.1,y-.1,y+.1,z+.045,z+.06,'FXfl%d'%i)
    box(BLK,x-.015,x+.015,y-.015,y+.015,z+.2,f['rod'],'FXfr%d'%i)
for i,s in enumerate(L['updown']):
    x,y,z=s['p']; dx=s['dx']; xc=x-dx*0.02
    box(BLK,xc-.05,xc+.05,y-.07,y+.07,z-.14,z+.14,'FXuh%d'%i); box(LIT,xc-.04,xc+.04,y-.06,y+.06,z+.14,z+.148,'FXut%d'%i); box(LIT,xc-.04,xc+.04,y-.06,y+.06,z-.148,z-.14,'FXub%d'%i)
    spot('FXuu%d'%i,(xc+dx*.03,y,z+.17),(xc+dx*.6,y,z+2),WU,150,.6); spot('FXud%d'%i,(xc+dx*.03,y,z-.17),(xc+dx*.25,y,z-2),WD,110,.6)
for i,e in enumerate(L.get('entrance',[])):
    x,y,z=e['p']; spot('FXe%d'%i,(x,y,z-0.07),(x,y,z-5),e['W'],180,.7)
    box(BLK,x-.11,x+.11,y-.11,y+.11,z-.03,z,'FXeh%d'%i); box(LIT,x-.08,x+.08,y-.08,y+.08,z-.035,z-.03,'FXel%d'%i)
for i,(x,y,z) in enumerate(L.get('entrance_existing',[])): spot('FXx%d'%i,(x,y,z-0.06),(x,y,z-5),WF,180,.7)
json.dump(boxes,open('/home/claude/work/fixtures2.json','w'))
print('FIXTURES dl',n,'floods',len(L['floods']),'updown',len(L['updown']),'entrance',len(L.get('entrance',[])),'boxes',len(boxes),'flood W',[round(EW*f['r']**2*4*math.pi**2/f['cos']) for f in L['floods']][:8])
bpy.ops.wm.save_as_mainfile(filepath=dst)
