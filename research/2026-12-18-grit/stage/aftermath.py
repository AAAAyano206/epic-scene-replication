"""Render two aftermath views from the final pose. The pursuit unit brakes on the west approach."""
import sys,os
from pathlib import Path
root=Path(os.environ['ROOTPACK']);cam=os.environ.get('VIEW')
def attach(src):
    if cam not in ('left','right'):return src
    anchor='index=fr*step;a=state[index];s.frame_set(fr)'
    assert src.count(anchor)==1
    code="""index=7679;a=state[index];s.frame_set(1535)
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        u=(fr-1452)/84.
        pos=Vector((342.-6.*u,640.+4.*u,12.-3.*u))
        aim=Vector((314.+2.*u,642.,1.1))
        cam.location=pos
        cam.rotation_quaternion=(aim-pos).to_track_quat('-Z','Y')
        cam.data.lens=31.-3.*u
        cam.data.dof.focus_distance=(aim-pos).length"""
    if cam=='right':
        src=src.replace('    for fr in outframes:',"    backup=fleet.make('police',13,with_damage=False)\n    for fr in outframes:")
        code=code.replace('pos=Vector((342.-6.*u,640.+4.*u,12.-3.*u))',"""t=(fr-1452)/24
        dt=max(0.,2.72-t)
        x=303.25-3.29*dt**2
        backup.root.location=(x,635.59,.014)
        backup.root.rotation_euler.z=-1.57079632679
        backup.root.rotation_euler.x=-.019*min(1.,dt*4.)
        fleet.pose(backup,x-278.,0.,t)
        pos=Vector((316.34-1.93*u,640.15-1.14*u,3.33-1.33*u))""").replace("aim=Vector((314.+2.*u,642.,1.1))","aim=Vector((302.+3.*u,635.47,1.03))").replace('31.-3.*u','33.-6.*u')
    return src.replace(anchor,code).replace('cam.animation_data.action_slot', 'getattr(cam.animation_data, "action_slot", None)')
