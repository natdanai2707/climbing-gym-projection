import bpy,bmesh,json,math,sys,numpy as np
sys.path.insert(0,'/home/claude/work')
import geo
def srgb2lin(c): return [((x/255)/12.92 if x/255<=0.04045 else (((x/255)+0.055)/1.055)**2.4) for x in c]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mk_mesh(name,V,F,mat):
    me=bpy.data.meshes.new(name); me.from_pydata(V.tolist(),[],F.tolist()); me.validate(); 
    ob=bpy.data.objects.new(name,me); sc.collection.objects.link(ob); me.materials.append(mat); 
    for p in me.polygons: p.use_smooth=False
    return ob
def principled(name,col,rough=.8,metal=0.,emit=0.,glass=0.,milky=False):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col[:3],1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if emit>0:
        b.inputs['Emission Color'].default_value=(*col[:3],1); b.inputs['Emission Strength'].default_value=emit
    if glass>0.3:
        out=nt.nodes['Material Output']; mix=nt.nodes.new('ShaderNodeMixShader'); tr=nt.nodes.new('ShaderNodeBsdfTransparent')
        if milky:
            tl=nt.nodes.new('ShaderNodeBsdfTranslucent'); tl.inputs['Color'].default_value=(.9,.92,.92,1)
            mix.inputs['Fac'].default_value=.45; nt.links.new(tr.outputs[0],mix.inputs[1]); nt.links.new(tl.outputs[0],mix.inputs[2])
        else:
            gl=nt.nodes.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value=.02
            mix.inputs['Fac'].default_value=.12; nt.links.new(tr.outputs[0],mix.inputs[1]); nt.links.new(gl.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],out.inputs['Surface'])
    return m
# ---- model geometry
mats,C=geo.load('/home/claude/work/out_w')
groups={}
for ch in C:
    L=ch['k'].split('#')[0]
    if L in ('ceiling',): continue
    P=ch['v'][ch['f']] if ch['inst'] is None else np.concatenate([ch['v'][ch['f']]+t for t in ch['inst']])
    groups.setdefault(ch['k'],[]).append(P)
for k,Ps in groups.items():
    P=np.concatenate(Ps).reshape(-1,3); F=np.arange(len(P)).reshape(-1,3)
    mt=mats.get(k) or {'color':[.6,.6,.6],'rough':.8,'metal':0,'glass':0,'emit':0,'names':[]}
    names=' '.join(mt.get('names') or [])
    col=mt['color']
    if 'Mirror' in names: m=principled(k,[.9,.92,.93],.02,1.0)
    elif k.startswith('site#') and '*3' in names:
        m=principled(k,[.26,.26,.25],.85,0)
        nt=m.node_tree; tc=nt.nodes.new('ShaderNodeTexCoord'); nz=nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=1.5
        ramp=nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(.2,.2,.19,1); ramp.color_ramp.elements[1].color=(.32,.32,.31,1)
        nt.links.new(tc.outputs['Object'],nz.inputs['Vector']); nt.links.new(nz.outputs['Fac'],ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'],nt.nodes['Principled BSDF'].inputs['Base Color'])
    elif 'Cladding_Metal' in names: m=principled(k,[.62,.62,.6],.45,.3)
    else: m=principled(k,col,max(.3,mt.get('rough',.8)),mt.get('metal',0),8.0 if mt.get('emit',0)>0 else 0,mt.get('glass',0),milky=k.startswith('roof#(0.85, 0.9, 0.925)'))
    # push every triangle 3 mm along its own normal: coincident back-to-back faces (wall skins, caps)
    # otherwise shadow each other in Cycles and render black
    T3=P.reshape(-1,3,3); nrm=np.cross(T3[:,1]-T3[:,0],T3[:,2]-T3[:,0]); ln=np.linalg.norm(nrm,axis=1,keepdims=True)
    keep=ln[:,0]>1e-9; nrm=np.where(ln>1e-9,nrm/np.maximum(ln,1e-12),0)
    T3=(T3+nrm[:,None,:]*0.003)[keep]; P=T3.reshape(-1,3); F=np.arange(len(P)).reshape(-1,3)
    ob=mk_mesh(k[:60],P,F,m)
# ---- procedural items from the live walk scene (geo chunks excluded), incl. foliage blades
import base64,os
PF=json.load(open('/home/claude/work/proc_full.json'))
imgs={}
def getimg(key):
    if key in imgs: return imgs[key]
    v=PF['t'].get(key)
    if key.startswith('file:'): path='/home/claude/work/wsite2/tex/'+key[5:]
    elif v and v.startswith('data:'):
        path=f'/home/claude/work/pano/{key[3:11]}.png'; open(path,'wb').write(base64.b64decode(v.split(',')[1]))
    else: imgs[key]=None; return None
    try: im=bpy.data.images.load(path); im.pack()
    except Exception as e: print('img fail',path,e); im=None
    imgs[key]=im; return im
for g in PF['g']:
    mi=g['mat']; P=np.frombuffer(base64.b64decode(g['p']),np.float32).reshape(-1,3).astype(np.float64)
    if not len(P): continue
    V=np.stack([P[:,0],-P[:,2],P[:,1]],1); F=np.arange(len(V)).reshape(-1,3)
    col=[min(1,c) for c in mi['color']]; isbasic=mi['type']=='MeshBasicMaterial'
    emis=max(mi['color']) if isbasic else max(mi['emis'])*2
    glass=(1-mi['op']) if mi['tr'] and mi['op']<0.5 else 0
    m=principled(g['id'],col,max(.25,mi['rough']),mi['metal'],(4.0*emis if isbasic else emis),glass,milky=False)
    nt=m.node_tree; bs=nt.nodes['Principled BSDF']
    if isbasic and max(mi['color'])<=1.05 and not mi['map']: bs.inputs['Emission Strength'].default_value=0
    if mi['tr'] and 0.5<=mi['op']<1: bs.inputs['Alpha'].default_value=mi['op']
    me=bpy.data.meshes.new(g['id']); me.from_pydata(V.tolist(),[],F.tolist())
    ob=bpy.data.objects.new(g['id'],me); sc.collection.objects.link(ob); me.materials.append(m)
    if mi.get('vc'):
        Cc=np.frombuffer(base64.b64decode(g['c']),np.float32).reshape(-1,3)
        ca=me.color_attributes.new('Col','FLOAT_COLOR','CORNER'); ca.data.foreach_set('color',np.concatenate([Cc,np.ones((len(Cc),1),np.float32)],1).ravel())
        an=nt.nodes.new('ShaderNodeVertexColor'); an.layer_name='Col'
        mul=nt.nodes.new('ShaderNodeMix'); mul.data_type='RGBA'; mul.blend_type='MULTIPLY'; mul.inputs['Factor'].default_value=1
        mul.inputs['A'].default_value=(*col,1); nt.links.new(an.outputs['Color'],mul.inputs['B']); nt.links.new(mul.outputs['Result'],bs.inputs['Base Color'])
        if mi.get('blade'): bs.inputs['Roughness'].default_value=.6; bs.inputs['Subsurface Weight'].default_value=0.0
    if mi['map']:
        im=getimg(mi['map'])
        if im:
            UV=np.frombuffer(base64.b64decode(g['uv']),np.float32).reshape(-1,2)
            uvl=me.uv_layers.new(name='UV'); uvl.data.foreach_set('uv',UV.ravel())
            tx=nt.nodes.new('ShaderNodeTexImage'); tx.image=im
            if mi['map'].startswith('file:'): im.colorspace_settings.name='sRGB'
            mul=nt.nodes.new('ShaderNodeMix'); mul.data_type='RGBA'; mul.blend_type='MULTIPLY'; mul.inputs['Factor'].default_value=1
            mul.inputs['A'].default_value=(*col,1); nt.links.new(tx.outputs['Color'],mul.inputs['B']); nt.links.new(mul.outputs['Result'],bs.inputs['Base Color'])
            if isbasic and emis>0: nt.links.new(mul.outputs['Result'],bs.inputs['Emission Color'])
    if not mi.get('blade'):
        bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-4); bm.to_mesh(me); bm.free()
    print('proc',g['id'],g['tris'],mi['type'],mi['map'],mi.get('vc'))
# ---- world, sun
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True; nt=w.node_tree
sky=nt.nodes.new('ShaderNodeTexSky')
try: sky.sky_type='NISHITA'
except Exception: pass
for a,v in (('sun_disc',True),('sun_elevation',math.radians(55)),('sun_rotation',math.radians(200)),('altitude',100)):
    try: setattr(sky,a,v)
    except Exception: pass
bg=nt.nodes['Background']; bg.inputs['Strength'].default_value=0.05; nt.links.new(sky.outputs[0],bg.inputs[0])
sun=bpy.data.lights.new('sun','SUN'); sun.energy=3.2; sun.angle=math.radians(1.0)
so=bpy.data.objects.new('sun',sun); so.rotation_euler=(math.radians(35),0,math.radians(200))
# ---- interior lights
wl=json.load(open('/home/claude/work/wsite2/walk.json'))['lights']
for i,L in enumerate(wl):
    x,zu,ny=L['p']; y=-ny; z=zu
    if (y>88.6 and z>6.6) or z>14.8: continue
    lt=bpy.data.lights.new(f'L{i}','SPOT'); lt.energy=L['W']*0.35; lt.spot_size=math.radians(min(170,L.get('spot',110))); lt.spot_blend=.6; lt.color=L['color']; lt.shadow_soft_size=.3
    lo=bpy.data.objects.new(f'L{i}',lt); sc.collection.objects.link(lo); lo.location=(x,y,z)
    d=np.array([L['d'][0],-L['d'][2],L['d'][1]]); 
    lo.rotation_mode='QUATERNION'; from mathutils import Vector; lo.rotation_quaternion=Vector((0,0,-1)).rotation_difference(Vector(d.tolist()))
for xx in (-0.2,4.6,9.4,14.2):
    for yy in (84.3,89.6,94.9):
        lt=bpy.data.lights.new('cw','AREA'); lt.energy=180; lt.size=1.2; lt.color=(1,.95,.88)
        lo=bpy.data.objects.new('cw',lt); sc.collection.objects.link(lo); lo.location=(xx,yy,6.3)
# ---- render settings
sc.render.engine='CYCLES'; cy=sc.cycles; cy.device='CPU'; cy.samples=48; cy.use_denoising=True
try: cy.denoiser='OPENIMAGEDENOISE'
except Exception: pass
cy.max_bounces=5; cy.diffuse_bounces=3; cy.glossy_bounces=2; cy.transmission_bounces=4; cy.transparent_max_bounces=8
cy.use_light_tree=True; cy.light_sampling_threshold=0.01
try: sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
except Exception: sc.view_settings.view_transform='Filmic'
sc.view_settings.exposure=0.3
cam=bpy.data.cameras.new('pano'); cam.type='PANO'
try: cam.panorama_type='EQUIRECTANGULAR'
except Exception: cam.cycles.panorama_type='EQUIRECTANGULAR'
co=bpy.data.objects.new('pano',cam); sc.collection.objects.link(co); sc.camera=co
co.rotation_euler=(math.radians(90),0,0)
sc.render.image_settings.file_format='JPEG'; sc.render.image_settings.quality=88
bpy.ops.wm.save_as_mainfile(filepath='/home/claude/work/pano/scene.blend')
print('objects',len(sc.objects))
