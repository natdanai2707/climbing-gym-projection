# Render the 360 cube faces of the Active Space walk mode. Run: blender -b scene.blend -P cube_dev.py -- <face px> <samples> [spot,spot]
# Same exposure rule and camera basis as blcube.py in the workspace. Skips spots that already have nz.jpg.
import bpy,sys,math,time,os,json,numpy as np
from mathutils import Vector,Matrix
B=os.path.dirname(os.path.abspath(__file__))
args=sys.argv[sys.argv.index('--')+1:]; N=int(args[0]); spp=int(args[1]); only=args[2].split(',') if len(args)>2 else None
OUT=os.path.join(B,args[3] if len(args)>3 else 'out'); TG=float(args[4]) if len(args)>4 else 0.42; LOG=os.path.join(B,'log.txt')
def log(*a):
    open(LOG,'a',encoding='utf-8').write(' '.join(str(x) for x in a)+'\n')
sc=bpy.context.scene; cam=sc.camera
sc.cycles.device='CPU'; sc.render.threads_mode='FIXED'; sc.render.threads=max(2,(os.cpu_count() or 4)-2)
sc.render.use_persistent_data=True
T={'px':((1,0,0),(0,1,0)),'nx':((-1,0,0),(0,1,0)),'pz':((0,0,1),(0,1,0)),'nz':((0,0,-1),(0,1,0)),'py':((0,1,0),(0,0,1)),'ny':((0,-1,0),(0,0,-1))}
tb=lambda v:Vector((v[0],-v[2],v[1]))
log('START',bpy.app.version_string,'threads',sc.render.threads,'N',N,'spp',spp)
for s in json.load(open(os.path.join(B,'spots.json'),encoding='utf-8')):
    name,x,y,z=s[0],s[2],s[3],s[4]
    if only and name not in only: continue
    d=os.path.join(OUT,name)
    if os.path.exists(os.path.join(d,'nz.jpg')): continue
    os.makedirs(d,exist_ok=True); t0=time.time()
    cam.data.type='PANO'; cam.rotation_euler=(math.pi/2,0,0); cam.location=(x,y,z+1.6)
    def probe(e):
        sc.view_settings.exposure=e; sc.render.resolution_x=256; sc.render.resolution_y=128; sc.cycles.samples=8
        sc.render.filepath=os.path.join(B,'probe_%s.png'%name); sc.render.image_settings.file_format='PNG'; bpy.ops.render.render(write_still=True)
        im=bpy.data.images.load(sc.render.filepath); a=np.array(im.pixels[:]).reshape(-1,4)[:,:3]; bpy.data.images.remove(im)
        clip=float((a.max(1)>0.97).mean()); med=float(np.median(a.mean(1)))
        return med if clip<0.06 else max(med,TG*(1+(clip-0.06)*6))
    ex=0.0
    for it in range(3):
        m=probe(ex)
        if abs(m-TG)<0.03 or (it>0 and TG<=m<TG+0.03): break
        ex+=max(-3,min(3,math.log2(TG/max(m,1e-3))*1.3))
    ex=round(ex,2); sc.view_settings.exposure=ex
    cam.data.type='PERSP'; cam.data.sensor_fit='HORIZONTAL'; cam.data.angle=math.pi/2; cam.data.clip_start=0.05
    sc.render.resolution_x=N; sc.render.resolution_y=N; sc.cycles.samples=spp
    sc.render.image_settings.file_format='JPEG'; sc.render.image_settings.quality=90
    for f in ('px','nx','py','ny','pz','nz'):
        F,U=T[f]; Fb,Ub=tb(F),tb(U); R=Fb.cross(Ub)
        cam.rotation_euler=Matrix((R,Ub,-Fb)).transposed().to_euler()
        sc.render.filepath=os.path.join(d,f+'.jpg'); bpy.ops.render.render(write_still=True)
    log('CUBE',name,'ex',ex,round(time.time()-t0),'s')
log('ALLDONE')
