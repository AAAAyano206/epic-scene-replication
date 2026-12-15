from reel import *
import fleet, bpy, time
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene
take=Take()
print('retime',fleet.sync_background(s,take))
for k,spec in take.specs.items():
 r,kind=fleet.variant(s,k,spec,take);print('MODEL',k,kind,flush=True)
 print(fleet.motion(s,r,k,take,True))
for k in ('red','black','silver','amber','bus'): print('MOTION',k,fleet.motion(s,s.objects['Drive.'+k],k,take,False)['wheels'])
print(fleet.special(s))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'fleet.blend'),compress=True)
