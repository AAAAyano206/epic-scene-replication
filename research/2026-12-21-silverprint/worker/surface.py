"""Learn one stationary colour transform from the six photographs, with no spatial correspondence."""
import sys,json,subprocess as sp
from pathlib import Path
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
assets=Path(sys.argv[1])
name=sys.argv[2] if len(sys.argv)>2 else 'surface'
source=base/('light/light.mp4' if name in ('sunlit','balance') else 'suspension/coupled.mp4')
def render_pair():
 return cv.VideoCapture(str(source)),cv.VideoCapture(str(base/'suspension/coupled.mp4'))
def next_sample():
 ok,x=cap.read();ok2,y=control.read();assert ok and ok2
 # Integrate two co-located radiance passes of the same geometry and shutter instant.
 if name=='balance':return cv.addWeighted(y,.77,x,.23,0)
 return x
cap,control=render_pair()
a=cv.imread(str(base/'prompts/action.png'))
h,w=a.shape[:2]
refs=[cv.imread(str(assets/'photo.png'))]
refs.extend(a[i*h//2+2:(i+1)*h//2-2,j*w//2+2:(j+1)*w//2-2] for i in range(2) for j in range(2))
refs.append(cv.imread(str(assets/'end.png')))
marks=(0,14,25,35,47,95)
def pixels(x):
 return cv.resize(x,(448,208),interpolation=cv.INTER_AREA).reshape(-1,3).astype('f')
src=[]
for i in range(96):
 x=next_sample()
 if i in marks:src.append(pixels(x))
cap.release();control.release()
p=np.concatenate(src);q=np.concatenate([pixels(x)for x in refs])
# One smooth per-channel monotone film curve, shared by every object and every frame.
percent=[.1,1,3,7,12,20,30,40,50,60,70,80,88,93,97,99,99.9]
knots=np.percentile(p,percent,axis=0)
goals=np.percentile(q,percent,axis=0)
lut=[]
z=np.arange(256)
for k in range(3):
 x,y=knots[:,k],goals[:,k]
 x,ii=np.unique(x,return_index=True)
 target=np.interp(z,np.r_[0,x,255],np.r_[0,y[ii],255])
 ramp=np.clip(target-z,-70,60)*.91
 smooth=np.convolve(np.pad(ramp,(7,7),mode='edge'),np.hanning(15)/7,mode='valid')
 lut.append(np.maximum.accumulate(np.clip(z+smooth,0,255)))
lut=np.array(lut).T.round().astype('uint8')
(base/'evidence'/(name+'.json')).write_text(json.dumps(dict(frames=marks,percentiles=percent,src=knots.tolist(),target=goals.tolist(),lut_bgr=lut.tolist()),indent=2)+'\n')
cap,control=render_pair()
enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-threads','2','-crf','12','-pix_fmt','yuv420p',str(assets/(name+'.mp4'))],stdin=sp.PIPE)
for i in range(96):
 x=next_sample()
 frame=cv.LUT(x,lut.reshape(256,1,3))
 enc.stdin.write(frame.tobytes())
cap.release();control.release()
enc.stdin.close();assert enc.wait()==0
