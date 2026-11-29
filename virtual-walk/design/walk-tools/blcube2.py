import bpy,sys,math,time,os,numpy as np
from mathutils import Vector,Matrix
args=sys.argv[sys.argv.index('--')+1:]
name,x,y,z,N,spp=args[0],float(args[1]),float(args[2]),float(args[3]),int(args[4]),int(args[5])
faces=args[6].split(',') if len(args)>6 else ['px','nx','py','ny','pz','nz']
bpy.ops.wm.open_mainfile(filepath=os.environ.get('SCENE','/home/claude/work/pano/scene.blend'))
sc=bpy.context.scene; cam=sc.camera; sc.render.threads_mode='AUTO'
cam.location=(x,y,z+1.6)
# auto exposure from a small equirect probe (same rule as before)
def probe(e):
    sc.view_settings.exposure=e; sc.render.resolution_x=256; sc.render.resolution_y=128; sc.cycles.samples=8
    sc.render.filepath='/tmp/probe_%s.png'%name; sc.render.image_settings.file_format='PNG'; bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(sc.render.filepath); a=np.array(im.pixels[:]).reshape(-1,4)[:,:3]; bpy.data.images.remove(im)
    clip=float((a.max(1)>0.97).mean()); med=float(np.median(a.mean(1)))
    return med if clip<0.06 else max(med,float(os.environ.get('TARGET','0.42'))*(1+(clip-0.06)*6))
ex=0.0
for it in range(3):
    m=probe(ex)
    TG=float(os.environ.get('TARGET','0.42'))
    if abs(m-TG)<0.03 or (it>0 and TG<=m<TG+0.03): break
    ex+=max(-3,min(3,math.log2(TG/max(m,1e-3))*1.3))
ex=round(ex,2); sc.view_settings.exposure=ex
# three.js basis: x=bx, y=bz, z=-by.  face -> (forward, up) in three coords
T={'px':((1,0,0),(0,1,0)),'nx':((-1,0,0),(0,1,0)),'pz':((0,0,1),(0,1,0)),'nz':((0,0,-1),(0,1,0)),'py':((0,1,0),(0,0,1)),'ny':((0,-1,0),(0,0,-1))}
tb=lambda v:Vector((v[0],-v[2],v[1]))
cam.data.type='PERSP'; cam.data.sensor_fit='HORIZONTAL'; cam.data.angle=math.pi/2; cam.data.clip_start=0.05
sc.render.resolution_x=N; sc.render.resolution_y=N; sc.cycles.samples=spp
sc.render.image_settings.file_format='JPEG'; sc.render.image_settings.quality=90
os.makedirs(os.environ.get('OUT','/home/claude/work/cube')+'/'+name,exist_ok=True); t0=time.time()
for f in faces:
    F,U=T[f]; Fb,Ub=tb(F),tb(U); R=Fb.cross(Ub)
    M=Matrix((R,Ub,-Fb)).transposed(); cam.rotation_euler=M.to_euler()
    sc.render.filepath=os.environ.get('OUT','/home/claude/work/cube')+f'/{name}/{f}.jpg'; bpy.ops.render.render(write_still=True)
print('CUBE',name,'ex',ex,round(time.time()-t0),'s',flush=True)
