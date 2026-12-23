"""Temporal integration from independently rendered 120 Hz poses."""
import cv2 as cv,numpy as np,sys,shutil,subprocess as sp
from pathlib import Path
from review import O,E,check,slow
import json
cv.setNumThreads(1)
name=sys.argv[1];src=Path(sys.argv[2])
h=name+'-120'
shutil.copyfile(src/(name+'.mp4'),O/(h+'.mp4'))
v=cv.VideoCapture(str(O/(h+'.mp4')))
assert v.get(7)==480 and v.get(5)==120
pipe=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-threads','3','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(name+'.mp4'))],stdin=sp.PIPE)
for i in range(96):
    x,y,z,_,end=[v.read()[1] for _ in range(5)]
    # The first frame of the new plate is the opening of each shutter.
    # 2.5 ticks, or just under 1/48 second of exposure.
    v1=cv.addWeighted(x,.52,y,.48,0)
    pic=cv.addWeighted(v1,.80,z,.20,0)
    pipe.stdin.write(pic.tobytes())
pipe.stdin.close();assert pipe.wait()==0
v.release()
if name=='steel':
    from controls import generate
    # Read the exposed video, with G-buffers from the first physical tick.
    controls=src/'visibility';controls.mkdir(exist_ok=True)
    for f in src.glob('steel-*.png'):shutil.copy(f,controls/f.name)
    shutil.copyfile(O/'steel.mp4',controls/'steel.mp4')
    generate(controls)
(E/f'{name}-120-audit.json').write_text(json.dumps(slow(h),indent=1)+'\n')
