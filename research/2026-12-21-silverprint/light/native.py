"""Apply the test recipe to 480 matching native physical instants, no retiming."""
from pathlib import Path
import subprocess as sp
import numpy as np
import cv2 as cv
import json
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
lut=np.array(json.loads((d/'evidence/balance.json').read_text())['lut_bgr'],dtype=np.uint8).reshape(256,1,3)
cams=[cv.VideoCapture(str(d/f)) for f in ['suspension/coupled-120.mp4','light/light-120.mp4']]
for c in cams:assert c.isOpened() and c.get(cv.CAP_PROP_FPS)==120
def writer(title,fps):
 return sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r',str(fps),'-i','-','-an','-pix_fmt','yuv420p','-threads','2','-c:v','libx264','-preset','fast','-crf','14','-movflags','+faststart','-metadata','comment=Original animation; Malaga Urban Dataset Extract 04 CC BY 4.0',str(d/'light'/(title+'.mp4'))],stdin=sp.PIPE)
native=writer('balance-120',120)
slow=writer('balance-slow',48)
for n in range(480):
 (ok,a),(ok2,b)=[c.read() for c in cams]
 assert ok and ok2
 frame=cv.LUT(cv.addWeighted(a,.77,b,.23,0),lut).tobytes()
 native.stdin.write(frame)
 if 48<=n<240:slow.stdin.write(frame)
for c in cams:assert not c.read()[0];c.release()
for p in (native,slow):p.stdin.close();assert p.wait()==0
