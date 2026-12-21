"""Construct only the *conditioning* streams. None are pasted into a delivery."""
from pathlib import Path
import sys, subprocess as sp, numpy as np, cv2 as cv
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
old=root.parent/'2026-12-21-fourway'
cache=Path(sys.argv[1]);cache.mkdir(parents=True,exist_ok=True)
ctrl=np.load(root/'track/control.npz')
labels=np.load(old/'evidence/ids.npz')['ids']
steps=ctrl['event_display_frame']
tokens=ctrl['police_keypoints_px']
cues, weights=[],[]
def circle(dst,xy,r,v):
 if np.isfinite(xy).all():cv.circle(dst,tuple(np.round(xy/3).astype(int)),r,v,-1)
def paint(i):
 # Label dilation tolerates wheel lift and camera-registration mismatch.
 ground=np.zeros((208,448),np.uint8)
 ids=labels[i,1::3,1::3]
 fields=[]
 for k,amount in enumerate([71,85,116,158],1):
  surface=(ids==k).astype(np.uint8)
  if not np.any(surface): continue
  outline=cv.morphologyEx(surface,cv.MORPH_GRADIENT,np.ones((9,9),np.uint8))
  ground=np.maximum(ground,np.maximum(surface*round(.54*amount),outline*amount))
 for j in range(2):
  projected=ctrl['rope_px'][i,j]/3
  visible=np.isin(ctrl['rope_visibility'][i,j],[1,3])
  tension=ctrl['solver_tension_n'][i,j]
  for q in range(36):
   if visible[q] and visible[q+1]:
    cv.line(ground,tuple(np.rint(projected[q]).astype(int)),tuple(np.rint(projected[q+1]).astype(int)),int(112+88*min(1.,tension/60000)),5)
 for k,(frame,pts) in enumerate(zip(steps,([1,2,4],[3,5],[0,2,4],[0],[0,2,3,4,5]))):
  if abs(i-int(frame))<=3:
   for t in pts:circle(ground,tokens[i,t],22,255)
 # Exterior of the impacted region after separation is kept under positional guidance.
 if i>=17:circle(ground,tokens[i,1],15,192)
 return cv.copyMakeBorder(cv.GaussianBlur(ground,(11,11),3),24,24,0,0,cv.BORDER_CONSTANT)
for i in range(96):weights.append(paint(i))
weights.extend([weights[-1]]*11)
np.savez_compressed(cache/'object.npz',condition=np.array(weights))
# Match the photographic poses at five sparse event bands via auxiliary exposures.
def key(name,src,crop):
 path=cache/(name+'.png')
 sp.run(['ffmpeg','-loglevel','error','-y','-i',str(root/'prompts'/src),'-vf','crop='+crop+',scale=1344:624:flags=lanczos','-frames:v','1',str(path)],check=True)
 return cv.imread(str(path))
pictures={0:key('photo','start.png','1302:600:0:0'),14:key('press','start.png','1302:600:0:606'),
          25:key('trip','inserts.png','928:562:0:1'),41:key('land','inserts.png','928:562:0:566'),95:key('end','inserts.png','928:562:0:1132')}
# Only the conditioning stream is time registered. Decode every native sample of the new video.
a=cv.VideoCapture(str(old/'outputs/c3.mp4'))
idx=np.rint(np.interp(np.arange(96),[0,*steps.tolist(),95],[0,12,16,28,42,53,95])).astype(int)
assert np.min(np.diff(idx))>=0
np.savetxt(root/'evidence/timing.csv',np.column_stack([np.arange(96),idx]),fmt='%d',delimiter=',',header='target_frame,appearance_input_frame',comments='')
wr=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-threads','2','-crf','13','-pix_fmt','yuv420p',str(cache/'pulse.mp4')],stdin=sp.PIPE)
at=-1
for i,j in enumerate(idx):
 while at<j:
  ok,frame=a.read(); assert ok
  at+=1
 rgb=frame
 for center,span in [(0,0),(14,1),(25,1),(41,1),(95,1)]:
  if abs(i-center)<=span:rgb=pictures[center]
 wr.stdin.write(rgb.tobytes())
wr.stdin.close();assert wr.wait()==0
a.release()
