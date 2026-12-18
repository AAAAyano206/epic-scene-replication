"""A separate patrol brakes north of the overturned interceptor. Start from endhold."""
from pathlib import Path
import sys
d=Path(sys.argv[1])
assert (d/'HARBOR-SCRATCH').exists()
f=d/'research/2026-12-17-switchyard/stage/capture.py'
s=f.read_text()
assert 'u=(fr-1452)/84.' in s
s=s.replace('    for fr in outframes:',"""    backup=fleet.make('police',13,with_damage=False)
    for fr in outframes:""")
s=s.replace('pos=Vector((345.-4.*u,623.+4.*u,12.-3.*u))',"""t=(fr-1452)/24
        dt=max(0.,2.63-t)
        y=663.7+2.89*dt**2
        backup.root.location=(337.94,y,.018)
        backup.root.rotation_euler.z=3.141592653589793
        backup.root.rotation_euler.x=-.011*min(1.,dt*5.)
        fleet.pose(backup,683.69-y,0.,t)
        pos=Vector((345.53-2.16*u,651.41-1.19*u,3.98-1.74*u))""").replace('aim=Vector((330.-.3*u,649.+.2*u,1.1))','aim=Vector((338.3,663.3-3.34*u,1.+.09*u))').replace('cam.data.lens=24.5+1.*u','cam.data.lens=35.2-7.43*u')
assert 'backup=fleet' in s
f.write_text(s)
