# Add real light sources at the mz19 downlights (under front L2 and under the L2 bouldering slab).
# The fixtures were emissive squares only, so the areas below the two slabs got almost no light.
# Each fixture also gets a weak upward fill (area light, hidden from camera and reflections) so the soffit and the
# beams under the slab read instead of going black.
# usage: python3 addlights.py <in.blend> <out.blend> <W front> <W boulder> <W fill front> <W fill boulder>
import bpy,sys,json,math
src,dst,WF,WB,UF,UB=sys.argv[1],sys.argv[2],*[float(a) for a in sys.argv[3:7]]
bpy.ops.wm.open_mainfile(filepath=src); sc=bpy.context.scene
for o in [o for o in bpy.data.objects if o.name.startswith('DL')]: bpy.data.objects.remove(o,do_unlink=True)
P=json.load(open('/home/claude/work/downlights.json')); n=0
for x,y,z in P:
    front=x<-1.3 and 3.1<z<4.05; bould=5.9<z<6.0
    if not (front or bould): continue
    lt=bpy.data.lights.new('DL%d'%n,'SPOT'); lt.energy=WF if front else WB; lt.spot_size=math.radians(180); lt.spot_blend=.7
    lt.color=(1,.95,.875); lt.shadow_soft_size=.08
    lo=bpy.data.objects.new('DL%d'%n,lt); sc.collection.objects.link(lo); lo.location=(x,y,z-0.06); n+=1
    up=bpy.data.lights.new('DLu%d'%n,'AREA'); up.shape='DISK'; up.size=1.0; up.energy=UF if front else UB; up.color=(1,.95,.875)
    uo=bpy.data.objects.new('DLu%d'%n,up); sc.collection.objects.link(uo); uo.location=(x,y,z-(1.0 if front else 1.5)); uo.rotation_euler=(math.pi,0,0)
    uo.visible_camera=False; uo.visible_glossy=False; uo.visible_transmission=False
print('DOWNLIGHTS',n,WF,WB,UF,UB)
bpy.ops.wm.save_as_mainfile(filepath=dst)
