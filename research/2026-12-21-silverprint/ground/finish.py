"""Apply the test recipe to 480 matching native physical instants, no retiming."""
from pathlib import Path
import subprocess as sp
import numpy as np
import cv2 as cv
import json
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
lut=np.array(json.loads((d/'evidence/balance.json').read_text())['lut_bgr'],dtype=np.uint8).reshape(256,1,3)
camera=cv.VideoCapture(str(d/'ground/ground-120.mp4'))
assert camera.isOpened() and camera.get(cv.CAP_PROP_FPS)==120
def writer(title,fps):
 return sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r',str(fps),'-i','-','-an','-pix_fmt','yuv420p','-threads','2','-c:v','libx264','-preset','fast','-crf','14','-movflags','+faststart','-metadata','comment=Original animation; Malaga Urban Dataset Extract 04 CC BY 4.0',str(d/'ground'/(title+'.mp4'))],stdin=sp.PIPE)
guide=writer('guide',24)
slow=writer('slow',60)
for n in range(480):
 ok,x=camera.read();assert ok
 frame=cv.LUT(x,lut).tobytes()
 if n%5==0:guide.stdin.write(frame)
 if 72<=n<312:slow.stdin.write(frame)
assert not camera.read()[0]
camera.release()
for p in (guide,slow):p.stdin.close();assert p.wait()==0
