"""Hold the settled world at 64 seconds and track the camera through the wrecks."""
from pathlib import Path
import sys
D=Path(sys.argv[1])
assert (D/'HARBOR-SCRATCH').exists()
f=D/'research/2026-12-17-switchyard/stage/capture.py'
s=f.read_text()
target='index=fr*step;a=state[index];s.frame_set(fr)'
assert s.count(target)==1
s=s.replace(target,'''index=64*120-1;a=state[index];s.frame_set(1535)
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        u=(fr-1452)/84.
        pos=Vector((345.-4.*u,623.+4.*u,12.-3.*u))
        aim=Vector((330.-.3*u,649.+.2*u,1.1))
        cam.location=pos
        cam.rotation_quaternion=(aim-pos).to_track_quat('-Z','Y')
        cam.data.lens=24.5+1.*u
        cam.data.dof.focus_distance=(aim-pos).length''')
f.write_text(s.replace('cam.animation_data.action_slot', 'getattr(cam.animation_data, "action_slot", None)'))
