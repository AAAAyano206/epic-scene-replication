from reel import *
import bpy,avenue,lenses
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
s=bpy.context.scene
print(avenue.apply(s))
lenses.illumination(s);lenses.cameras(s,Take())
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'look.blend'),compress=True)
