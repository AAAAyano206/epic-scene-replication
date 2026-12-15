from core import OUT
from panel_check import triangles,measure
import bpy
bpy.ops.wm.open_mainfile(filepath=str(OUT/'plate-fix.blend'))
s=bpy.context.scene
for i in range(132,157):
 s.frame_set(i+1);g=bpy.context.evaluated_depsgraph_get(); vals={name:triangles(bpy.data.objects['Drive.'+name],g)for name in ['black','silver','bus']}
 a=bpy.data.objects['Drive.black.body'].data.shape_keys.key_blocks['Plastic / bonnet'].value
 print(i,round(a,3),measure(vals['black'],vals['silver']),measure(vals['silver'],vals['bus']))
