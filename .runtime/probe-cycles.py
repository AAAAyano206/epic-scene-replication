import bpy,time,sys
from pathlib import Path
s=bpy.context.scene
s.render.engine="CYCLES"
if sys.argv[1]=='GPU':
 p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='METAL';p.refresh_devices()
 for dev in p.devices:dev.use=dev.type=='METAL'
s.cycles.device=sys.argv[1]
s.cycles.samples=4;s.cycles.max_bounces=3;s.cycles.use_denoising=True
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.render.use_persistent_data=True
for n in range(2):
 s.render.filepath=str(Path('.runtime/probe-'+sys.argv[1]+str(n)+'.png').absolute());st=time.time()
 bpy.ops.render.render(write_still=True)
 print('MEASURE',sys.argv[1],n,time.time()-st,flush=True)
