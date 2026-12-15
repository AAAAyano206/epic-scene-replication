import sys,time
from pathlib import Path
sys.path.insert(0,str(Path('skills/harbor-city').resolve()))
import bpy,street,architecture,photography as p
bpy.ops.wm.read_factory_settings(use_empty=True)
st=time.time()
s=p.prepare(880,5,'GPU')
print('ARCH',architecture.build()['stats'],flush=True)
street.build();p.light_rig()
print('BUILD',time.time()-st,flush=True)
for j, (loc,aim,lens) in enumerate([((1,-19,1.15),(4,9,4),29),((-8,-57,42),(10,21,12),38),((7,19,2.2),(-5,-12,3),34)]):
 p.camera('Pilot',loc,aim,lens)
 s.render.filepath=str(Path('.runtime/quay-test%d.png'%j).resolve())
 t=time.time();bpy.ops.render.render(write_still=True)
 print('ELAPSED',time.time()-t,flush=True)
