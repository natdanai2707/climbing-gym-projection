import bpy,sys,time
spp=int(sys.argv[sys.argv.index('--')+1]); N=int(sys.argv[sys.argv.index('--')+2])
bpy.ops.wm.open_mainfile(filepath='/home/claude/work/pano/bake.blend')
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=spp; sc.cycles.use_denoising=False
sc.render.bake.margin=8; sc.render.bake.margin_type='EXTEND'
for g in (0,1):
    t0=time.time()
    img=bpy.data.images.new(f'LM{g}',N,N,float_buffer=True,alpha=False)
    obs=[o for o in sc.objects if o.get('bake') and o.get('grp')==g]
    mats=set(s.material for o in obs for s in o.material_slots if s.material)
    added=[]
    for m in mats:
        nt=m.node_tree; n=nt.nodes.new('ShaderNodeTexImage'); n.image=img; n.name='LMBAKE'
        for x in nt.nodes: x.select=False
        n.select=True; nt.nodes.active=n; added.append((nt,n))
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True); o.data.uv_layers.active=o.data.uv_layers['LM']
    bpy.context.view_layer.objects.active=obs[0]
    bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT','INDIRECT'},uv_layer='LM',use_clear=True,margin=8)
    img.filepath_raw=f'/home/claude/work/pano/LM{g}.exr'; img.file_format='OPEN_EXR'; img.save()
    for nt,n in added: nt.nodes.remove(n)
    print('BAKED',g,len(obs),round(time.time()-t0),'s',flush=True)
