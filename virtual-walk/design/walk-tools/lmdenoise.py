import bpy,sys
src=sys.argv[sys.argv.index('--')+1]; dst=sys.argv[sys.argv.index('--')+2]
sc=bpy.context.scene
img=bpy.data.images.load(src); W,H=img.size
sc.render.resolution_x=W; sc.render.resolution_y=H; sc.render.resolution_percentage=100
ng=bpy.data.node_groups.new('comp','CompositorNodeTree')
sc.compositing_node_group=ng
n_img=ng.nodes.new('CompositorNodeImage'); n_img.image=img
n_dn=ng.nodes.new('CompositorNodeDenoise')
out=ng.nodes.new('NodeGroupOutput'); ng.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor')
ng.links.new(n_img.outputs['Image'],n_dn.inputs['Image']); ng.links.new(n_dn.outputs['Image'],out.inputs[0])
for i in n_dn.inputs: print('in',i.name)
# render the compositor only: empty scene
for o in list(sc.objects): bpy.data.objects.remove(o,do_unlink=True)
sc.render.engine='CYCLES'; sc.cycles.samples=1; sc.cycles.device='CPU'
sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_depth='32'
sc.view_settings.view_transform='Standard'; sc.render.filepath=dst
bpy.ops.render.render(write_still=True); print('DENOISED',dst)
