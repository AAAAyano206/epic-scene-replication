"""Write NGX input metadata before the first EXR reaches the spool."""
import sys,json
from pathlib import Path
from blender_setup import sample_offset,write_metadata
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
from camera.path import camera
from blender_setup import apply_frame
camera_obj=SimpleNamespace()
class Data(dict):
    type='PERSP';shift_x=0.;shift_y=0.;clip_start=.1;clip_end=1200.;sensor_width=36.;lens=27.
d=Data();camera_obj.type='CAMERA';camera_obj.data=d
s=SimpleNamespace(camera=camera_obj,render=SimpleNamespace(resolution_x=1280))
state=np.load(ROOT/'physics/state.npz')['state'];allframes=[]
events=json.loads((ROOT/'physics/events.json').read_text())
events.extend([(e['t'],10500.) for e in json.loads((ROOT/'impact/events.json').read_text()) if e['count']>=8])
for i in range(6098,6655):
    d.lens=float(camera(state,i/120,events,'impact')[2])
    allframes.append(apply_frame(s,i,6098))
write_metadata(sys.argv[1],fps=120,frames=allframes)
