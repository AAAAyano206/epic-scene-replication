"""Re-use the fixed G12 inspection. Compare each treatment only to its neighbour."""
import json,sys,subprocess as sp,hashlib,importlib.util
from pathlib import Path
import numpy as np,cv2 as cv
cv.setNumThreads(1)
D=Path(__file__).resolve().parent;F=D.parent/'2026-12-22-foundry';ev=D/'evidence'
def load(s):
 spec=importlib.util.spec_from_file_location('audit_module',s);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
surface=load(F/'g12/old-surface.py'); diag=load(F/'judge/diagnose.py')
def put(k,v):(ev/k).write_text(json.dumps(v,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def probe(p):
 v=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration,avg_frame_rate,width,height,nb_frames','-of','json',str(p)]))['streams']
 assert len(v)==1 and v[0]['codec_type']=='video';info=v[0]
 cap=cv.VideoCapture(str(p));dt=hashlib.sha256();n=0
 while True:
  ok,im=cap.read()
  if not ok:break
  dt.update(im);n+=1
 cap.release()
 assert int(info['nb_frames'])==n==(107 if p.parent.name=='takes' else 96)
 if n==96:
  slow='slow' in p.stem
  assert abs(float(info['duration'])-(16 if slow else 4))<.0001
  assert info['avg_frame_rate']==('6/1' if slow else '24/1')
 return dict(sha256=sha(p),bytes=p.stat().st_size,decoded_bgr=dt.hexdigest(),**info)
def read(k):return json.loads((ev/k).read_text())
def inputs():
 paths=[F/'g10/programs/motion.mp4',F/'g10/programs/gates.npz',F/'g12/programs/panels.npz',F/'g13/programs/history.npz',F/'worker/timing.txt',F/'g12/constraint.py']
 K=F.parent/'2026-12-22-keelson'
 paths.extend(K/x for x in ['physics/hold-input.npz','physics/hold.csv','physics/control.csv','inputs/hero.png','inputs/end.png'])
 put('sources.json',{str(p.relative_to(D.parent.parent)):sha(p) for p in paths})
def one(n):
 p=D/'outputs'/(n+'.mp4'); m=diag.diagnose(p,ev/(n+'-diagnosis.json'),diag.DEFAULT_LIGHT)
 a=np.load(surface.PANELS);j=a['names'].tolist().index('old_damage_door')
 t=surface.assess(p,a['xy'][:,j],a['confidence'][:,j])
 put(n+'-surface.json',t)
 print(n,t['usable_comparisons'],t['decision'],[(r['code'],r['severity']) for r in m['ranked_problems']],flush=True)
def compare(src,dst):
 a,b=[cv.VideoCapture(str(x)) for x in (src,dst)];rows=[]
 for i in range(96):
  x,y=a.read()[1],b.read()[1];delta=cv.absdiff(x,y)
  rows.append([float(v.mean()) for v in [delta,delta[185:370,545:892],delta[370:535,310:820],delta[110:485,1050:1280]]])
 a.release();b.release()
 return {key:np.mean(rows[l:r],0).round(5).tolist() for key,l,r in [('early',0,25),('roll',31,39),('hit',40,56),('slide',56,96)]}
def final():
 media={str(p.relative_to(D)):probe(p) for p in sorted(D.rglob('*.mp4'))}
 for n in ['plain','flat','depth','shell','comparison']:
  assert media['outputs/'+n+'.mp4']['decoded_bgr']==media['outputs/'+n+'-slow.mp4']['decoded_bgr']
 put('media.json',media)
 paths=[F/'g15/outputs/base15.mp4']+[D/'outputs'/(n+'.mp4') for n in ['plain','flat','depth','shell']]
 pairs={'order':['global','pillar','contact','right_street']}
 jobs={}
 for x,y in zip(paths,paths[1:]):
  n=y.stem
  pairs[x.stem+'-to-'+n]=compare(x,y)
  steps=[json.loads(t) for t in (ev/(n+'.ndjson')).read_text().splitlines()]
  guide=[s for s in steps if s['event']=='guide']
  assert [s['step'] for s in guide]==list(range(14))
  assert read(n+'-flow.json')['source_hash']==sha(y)==read(n+'-diagnosis.json')['media']['sha256']
  assert read(n+'-settings.json')['seed']==9652259
  ts,tag=(ev/(n+'.txt')).read_text().splitlines()
  start,end=map(int,ts.split());job,code,gpu=tag.split()
  jobs[n]=dict(seconds=end-start,client_exit=int(code),task_prefix=job,gpu=int(gpu),guide_steps=len(guide),rms=[r['correction_rms'] for r in guide])
 put('jobs.json',jobs);put('deltas.json',pairs)
 assert len(set(tuple(x['rms']) for x in jobs.values()))==4
if __name__=='__main__':
 inputs()
 for n in sys.argv[1:]:
  if n=='final':final()
  else:one(n)
