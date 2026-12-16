"""Make brief, frame-exact comparisons from the finished films, with no generated frames."""
from pathlib import Path
import cv2,numpy as np, subprocess as sp,json
w=Path(__file__).resolve().parent;d=w/'outputs';old=w.parent/'2026-12-16-impact'/'outputs'
cv2.setNumThreads(1)
def run(args):
 sp.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-threads','1','-filter_threads','1','-filter_complex_threads','1','-y']+list(map(str,args)),check=True)
args=['-c:v','libx264','-threads','2','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart']
run(['-i',old/'impact-screen.mp4','-threads','1','-i',d/'structure-screen.mp4','-filter_complex','[0:v]trim=start_frame=1408:end_frame=1501,setpts=PTS-STARTPTS,scale=864:405[a];[1:v]trim=start_frame=1408:end_frame=1501,setpts=PTS-STARTPTS,scale=864:405[b];[a][b]vstack=inputs=2[p]','-map','[p]','-an',*args,d/'light-review.mp4'])
run(['-ss','200.25','-i',d/'structure.mp4','-an','-vf','trim=end_frame=226,settb=1/24,setpts=2*N,tpad=stop_mode=clone:stop=1,fps=fps=24:round=near','-frames:v',452,*args,d/'roll-half.mp4'])
caps=[cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]) for p in [old/'impact-screen.mp4',d/'structure-screen.mp4']]
tiles=[]
for i in [1440,1466,4601,4929,4993]:
 frames=[]
 for c in caps:
  c.set(1,i);ok,x=c.read();assert ok and c.get(1)==i+1
  x=cv2.resize(x,(704,330),interpolation=cv2.INTER_AREA)
  cv2.rectangle(x,(0,0),(145,27),(24,25,27),-1)
  cv2.putText(x,('V8' if not frames else 'V9')+f' {i//1440:02}:{i//24%60:02}:{i%24:02}',(6,19),0,.56,(234,236,249),1,cv2.LINE_AA)
  frames.append(x)
 tiles.append(np.hstack(frames))
for c in caps:c.release()
cv2.imwrite(str(w/'shots/reel.jpg'),np.vstack(tiles),[cv2.IMWRITE_JPEG_QUALITY,94])
cv2.imwrite(str(w/'shots/lights.jpg'),np.vstack(tiles[:2]),[cv2.IMWRITE_JPEG_QUALITY,94])
for s in ['light-review','roll-half']:
 cap=cv2.VideoCapture(str(d/(s+'.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
 n=0
 while cap.read()[0]:n+=1
 assert n==(452 if s=='roll-half' else 93),n
 print(s,n);cap.release()
