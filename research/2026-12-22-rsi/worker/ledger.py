"""Match control maps, original jobs, RAFT measurements and decoded deliveries. No verdict from these checks."""
import hashlib,json,subprocess as sp,sys,cv2 as cv
from pathlib import Path
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
parent=D.parent/'2026-12-22-keelson'
def read(f):return json.loads(f.read_text())
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audit(folder):
 ev=folder/'evidence'; jobs={};media={}
 for f in sorted(folder.rglob('*.mp4')):
  meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,nb_frames,duration,codec_name','-of','json',str(f)]))['streams'][0]
  c=cv.VideoCapture(str(f));n=0
  while c.grab():n+=1
  c.release()
  assert n==int(meta['nb_frames'])
  if f.parent.name=='outputs':
   assert n==96 and float(meta['duration'])==(16 if 'slow' in f.name else 4)
  media[str(f.relative_to(folder))]=dict(**meta,sha256=digest(f),bytes=f.stat().st_size)
 for f in sorted(ev.glob('*-settings.json')):
  cfg=read(f);name=cfg['name']
  issued,end,job,exitcode,gpu=(ev/(name+'.txt')).read_text().split()
  trace=[json.loads(row) for row in (ev/(name+'.ndjson')).read_text().splitlines()]
  guide=[x for x in trace if x['event']=='guide']
  assert [x['step'] for x in guide]==list(range(14))
  assert len([x for x in trace if x['event']=='field' and x['active']])==3
  assert cfg['anchor']==.96 and cfg['steps']==14
  if folder.name=='g1':
   mode=cfg['clip'][:-4];inputs=parent/'inputs' if mode=='held' else folder/'inputs'/mode
   path=inputs/('held.mp4' if mode=='held' else 'clip.mp4');mask=inputs/'gates.npz'
  else:
   rec=read(folder/'choices.json')[name];mode=rec['mode']
   path=folder/'inputs'/rec['task']/'guide.mp4';mask=folder/'inputs'/(name+'.npz')
   assert cfg['seed']==rec['seed'] and int(gpu)==rec['gpu']
  assert digest(path)==next(x for x in trace if x['event']=='frames')['sha256']
  assert digest(mask)==next(x for x in trace if x['event']=='encoded')['map_sha256']
  h=media['outputs/'+name+'.mp4']['sha256']
  assert read(ev/(name+'-flow.json'))['source_hash']==read(ev/(name+'.json'))['media']['sha256']==read(ev/(name+'-probe.json'))['sha256']==h
  jobs[name]=dict(job=job,mode=mode,seed=cfg['seed'],gpu=int(gpu),elapsed=int(end)-int(issued),client_exit=int(exitcode),steps=14,prompt=digest(D/'worker/timing.txt'),source=digest(path),mask=digest(mask),output=h)
 assert len(set(x['job'] for x in jobs.values()))==len(jobs)
 (ev/'jobs.json').write_text(json.dumps(jobs,indent=2)+'\n')
 (ev/'media.json').write_text(json.dumps(media,indent=2)+'\n')
 print('calls, summed seconds, finished streams, media:',len(jobs),sum(x['elapsed'] for x in jobs.values()),len(set(x['output'] for x in jobs.values())),len(media))
if __name__=='__main__':audit(D/sys.argv[1])
