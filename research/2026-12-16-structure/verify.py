"""Check the released files themselves, including the 2:1 inspection copy."""
import json,hashlib,cv2,subprocess
from pathlib import Path
w=Path(__file__).resolve().parent
d=w/'outputs'
cv2.setNumThreads(1)
def capture(name):
 cap=cv2.VideoCapture(str(d/(name+'.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
 assert cap.isOpened() and abs(cap.get(5)-24)<0.0001
 return cap
def sample(c):
 ok,img=c.read()
 assert ok
 return cv2.resize(img,(256,120),interpolation=cv2.INTER_AREA)
def diff(a,b):
 return round(float(cv2.absdiff(a,b).mean()),4)
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def finish(c):
 assert not c.read()[0]
 c.release()
ranges=json.loads((w/'focus.json').read_text())
focus={i for a,b in ranges.values() for i in range(a,b)}
screen=json.loads((w/'logs/screen.json').read_text())
assert screen['decoded_frames']==7200
for n,clip in screen['files'].items():assert digest(d/(n+'.mp4'))==clip['sha256']
for ref in screen['focus'].values():assert digest(w.parents[1]/ref['source'])==ref['source_sha256']
for n in ('watch','structure','structure-screen','action'):
 subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','1','-i',str(d/(n+'.mp4')),'-map','0:a:0','-f','null','-'],check=True)
master,watch,action,slow=[capture(n) for n in ('structure','watch','action','half')]
records={'master_to_watch':[],'master_to_action':[],'action_to_slow_even':[],'action_to_slow_odd':[]}
for i in range(7200):
 f=sample(master)
 records['master_to_watch'].append((i,diff(f,sample(watch))))
 if i in focus:
  x=sample(action)
  records['master_to_action'].append((i,diff(f,x)))
  records['action_to_slow_even'].append((i,diff(x,sample(slow))))
  records['action_to_slow_odd'].append((i,diff(x,sample(slow))))
for c in (master,watch,action,slow):finish(c)
r={k:dict(samples=len(v),worst_index_and_error=max(v,key=lambda e:e[1]),mean_error=round(sum(e[1] for e in v)/len(v),5)) for k,v in records.items()}
report=dict(description='Each video decoded to EOF. Mean absolute error on 256x120 BGR frames, compared by exact frame index. Audio tracks decoded separately. These comparisons check export integrity only.',screen_sha256=digest(w/'logs/screen.json'),watch_sha256=digest(d/'watch.mp4'),results=r)
(w/'logs/playback.json').write_text(json.dumps(report,indent=2)+'\n')
print(r)
