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
        pos=Vector((353.5-3.5*u,630.5+2.4*u,4.3-1.05*u))
        aim=Vector((337.9+1.5*u,644.4+.6*u,1.1))
        cam.location=pos
        cam.rotation_quaternion=(aim-pos).to_track_quat('-Z','Y')
        cam.data.lens=30.5+1.4*u
        cam.data.dof.focus_distance=(aim-pos).length''')
f.write_text(s.replace('cam.animation_data.action_slot', 'getattr(cam.animation_data, "action_slot", None)'))
