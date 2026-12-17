"""Export the exact negative's intrinsics and extrinsics for Gaussian projection."""
from pathlib import Path
import sys, json, math, numpy as np
from path import camera
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gaussian.district import blender_camera_packet

def impacts():
    physical=json.loads((ROOT/'physics/events.json').read_text())
    street=json.loads((ROOT/'impact/events.json').read_text())
    return [(e['t'],e['impulse']) for e in physical]+[(e['t'],10500.) for e in street if e['count']>=8]

def project(state,events,frame,width,height,proof=False,fps=24):
    if proof=='sky':
        from insert import camera as secondary
        eye,target,lens,angle=secondary(state,frame/fps)
    else:
        eye,target,lens,angle=camera(state,frame/fps,events,proof)
    forward=target-eye;forward/=np.linalg.norm(forward)
    right=np.cross(forward,[0,0,1]);right/=np.linalg.norm(right);up=np.cross(right,forward)
    c=np.cos(np.radians(angle));s=np.sin(np.radians(angle))
    matrix=np.eye(4);matrix[:3,:3]=np.array([c*right+s*up,c*up-s*right,-forward]).T;matrix[:3,3]=eye
    view,K=blender_camera_packet(matrix,lens,width,height)
    return dict(view=view,K=K,width=width,height=height,frame=frame)
if __name__=='__main__':
    dest=Path(sys.argv[1]);dest.mkdir(exist_ok=True,parents=True)
    size=tuple(map(int,sys.argv[2:4])) if len(sys.argv)>=4 else (1152,504)
    events=impacts();state=np.load(ROOT/'physics/state.npz')['state']
    sky = "sky" in sys.argv
    for i in (range(930,995) if sky else range(1536)):
        np.savez(dest/f'{i:04}.npz',**project(state,events,i,*size,'sky' if sky else False))
