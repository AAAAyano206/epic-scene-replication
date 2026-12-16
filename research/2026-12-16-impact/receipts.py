"""Check each cloud receipt against its downloaded content, never exposing signed transport details."""
from pathlib import Path
import json,hashlib,cv2
w=Path(__file__).resolve().parent;log=w/'logs';out=w/'outputs'
events={};jobs=dict(row.split() for row in (log/'jobs.txt').read_text().splitlines())
links={n:[a,b] for n,a,b in [row.split()for row in (w/'prompts/pairs.list').read_text().splitlines()]}
def hashed(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def file(p):return str(p.relative_to(w))
def prompt(n):
 for folder in ['director','prompts']:
  f=w/folder/(n+'.txt')
  if f.is_file():return file(f)
 raise ValueError(n)
for row in (log/'events.txt').read_text().splitlines():
 n,seed,t,key=row.split()
 code=(n if int(seed)>=16162000 else n+"-image")
 if key=='start':
  assert code not in events
  events[code]={'name':n,'seed':int(seed),'start_unix':int(t)}
 else:
  v=events[code];assert v['seed']==int(seed);movie=code in jobs
  f=out/(n+('.mp4' if movie else '.png'))
  assert hashed(f)==key,(f,key)
  if movie:
   c=cv2.VideoCapture(str(f),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]);assert c.get(5)==24
   size=[int(c.get(3)),int(c.get(4))];count=int(c.get(7));c.release()
   a,b=links.get(n,[n,'-'])
   v.update(job=jobs[n],frames=count,seconds=round(count/24,6),first=file(out/(a+'.png')),last=file(out/(b+'.png')) if b!='-' else None)
  else:
   im=cv2.imread(str(f));size=list(im.shape[1::-1])
  assert size==[1344,768],size
  v.update(file=file(f),bytes=f.stat().st_size,sha256=key,elapsed_s=int(t)-v['start_unix'],size=size,prompt=prompt(n if movie else n+'-image'))
assert all('file' in v for v in events.values()) and set(jobs)=={n for n,v in events.items() if 'job' in v}
for p in sorted(log.glob('take-*.list')):
 for row in p.read_text().splitlines():
  n,seed,sec=row.split();assert int(seed)==events[n]['seed']
  events[n]['requested_s']=int(sec)
summary=dict(images=len(events)-len(jobs),videos=len(jobs),requested_s=sum(v.get('requested_s',0)for v in events.values()),frames=sum(v.get('frames',0)for v in events.values()),elapsed_s=max(v['start_unix']+v['elapsed_s']for v in events.values())-min(v['start_unix']for v in events.values()),last_frame_inputs=sum(bool(v.get('last'))for v in events.values()))
(log/'receipts.json').write_text(json.dumps(dict(summary=summary,takes=list(events.values())),ensure_ascii=False,indent=2)+'\n')
print(summary)
