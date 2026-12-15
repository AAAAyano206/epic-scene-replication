import bpy,glob,os,json
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(glob.glob("research/*aftershock/outputs/sill-fix.blend")[0]));s=bpy.context.scene
print(s.statistics(bpy.context.view_layer),len(bpy.data.actions))
for n in ['silver','black','amber','bus']:
 r=s.objects["Drive."+n]
 print(n,r.rotation_mode,len(r.children_recursive),[o.name for o in r.children_recursive if o.data and o.type=='MESH' and len(o.data.vertices)>450])
for i in [0,115,317,383]:
 s.frame_set(i+1)
 print(i,[(o.name,*(round(v,1) for v in o.location)) for o in sorted(s.objects,key=lambda o:o.name) if not o.parent and o.name.startswith(('Drive.', 'Queue.', 'Approach.','Idle.'))])
print([(o.name,o.type) for o in s.objects if not o.parent and o.type=='LIGHT'][:20])
print([(n.name,n.type) for n in s.world.node_tree.nodes])
