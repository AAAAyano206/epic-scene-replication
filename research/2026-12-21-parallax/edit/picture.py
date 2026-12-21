"""Replace exactly the previous 138 collision frames. Preserve compressed stereo soundtrack."""
from sequence import *
import subprocess as sp,hashlib,os
import cv2 as cv,numpy as np
sys.path.append(str(T/'edit'))
cv.setNumThreads(1)
O=D/'outputs';E=D/'evidence'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def capture(p):
 cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 assert cap.isOpened() and abs(cap.get(5)-24)<.01,p
 return cap
def mix(model=False):
 target=O/("h3.mp4" if model else "parallax.mp4")
 a=frame('hit');b=frame('lead');n=rows()[-1]['last']
 assert (a,b,n)==(753,891,1520)
 source=REC/'outputs/recoil.mp4'
 cmd=['ffmpeg','-v','error','-nostdin','-y','-threads','2','-i',source,'-threads','2','-i',O/('h3-120.mp4' if model else 'impact-120.mp4'),'-filter_complex_threads','1','-filter_complex',
 f"[0:v]split[left][right];[left]trim=end_frame={a},setpts=N/(24*TB)[a];[right]trim=start_frame={b},setpts=N/(24*TB)[b];[1:v]select='not(mod(n,5))',setpts=N/(24*TB)[shot];[a][shot][b]concat=n=3:v=1:a=0[v]",
 '-map','[v]','-map','0:a:0','-r','24','-fps_mode','cfr','-c:v','libx264','-preset','fast','-threads','3','-crf','14','-c:a','copy','-movflags','+faststart','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment=City of Helsinki Helsinki 3D+ 2017 CC BY 4.0, Gaussian resampling and image adaptation. https://creativecommons.org/licenses/by/4.0/','-metadata','title=双索 · 放行（轨迹重绘版）',target]
 sp.run(cmd,check=True)
 if model:return
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-threads','2','-i',target,'-filter_threads','1','-vf','scale=1008:468:flags=lanczos','-c:v','libx264','-threads','3','-crf','21','-c:a','copy','-movflags','+faststart',O/'screen.mp4'],check=True)
 def stream(f):return sp.check_output(['ffmpeg','-v','error','-nostdin','-i',f,'-map','0:a','-c:a','copy','-f','hash','-hash','sha256','-']).decode().strip()
 audio=stream(source)
 assert audio==stream(target)==stream(O/'screen.mp4')
 (E/'audio.json').write_text(json.dumps(dict(from_file='recoil.mp4',same_audio_payload=audio),indent=1)+'\n')
if __name__=='__main__':mix()
