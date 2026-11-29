import bpy,sys,time,math
args=sys.argv[sys.argv.index('--')+1:]
name,x,y,z,res,spp=args[0],float(args[1]),float(args[2]),float(args[3]),int(args[4]),int(args[5]); ex=float(args[6]) if len(args)>6 else 0.3
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/pano/scene.blend')
sc=bpy.context.scene; sc.render.resolution_x=res; sc.render.resolution_y=res//2; sc.render.resolution_percentage=100
sc.cycles.samples=spp; sc.render.threads_mode='AUTO'
sc.camera.location=(x,y,z+1.6); sc.view_settings.exposure=ex
sc.render.filepath=f'/home/claude/work/pano/{name}.jpg'
import numpy as np
def probe(e):
    sc.view_settings.exposure=e; sc.render.resolution_x=256; sc.render.resolution_y=128; sc.cycles.samples=8
    sc.render.filepath='/tmp/probe.png'; sc.render.image_settings.file_format='PNG'; bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load('/tmp/probe.png'); a=np.array(im.pixels[:]).reshape(-1,4)[:,:3]; bpy.data.images.remove(im)
    clip=float((a.max(1)>0.97).mean()); med=float(np.median(a.mean(1))); return med if clip<0.06 else max(med,0.42*(1+(clip-0.06)*6))
if len(args)<=6:
    ex=0.0
    for it in range(3):
        m=probe(ex); print('probe',ex,round(m,3))
        if abs(m-0.42)<0.03: break
        if m>=0.42 and it>0 and m<0.45: break
        ex+=max(-3,min(3,math.log2(0.42/max(m,1e-3))*1.3))
    ex=round(ex,2)
sc.view_settings.exposure=ex; sc.render.resolution_x=res; sc.render.resolution_y=res//2; sc.cycles.samples=spp
sc.render.image_settings.file_format='JPEG'; sc.render.filepath=f'/home/claude/work/pano/{name}.jpg'
t=time.time(); bpy.ops.render.render(write_still=True); print('EXPOSURE',name,ex); print('RENDERED',name,round(time.time()-t),'s')
