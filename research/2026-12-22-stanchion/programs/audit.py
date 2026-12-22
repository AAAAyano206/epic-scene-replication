"""Run the unchanged image diagnostics, paired intervention tests and stream validation."""
from pathlib import Path
import json,sys,importlib.util,hashlib
import numpy as np
D=Path(__file__).resolve().parents[1];F=D.parent/'2026-12-22-foundry'
P=D.parent/'2026-12-22-prism'
spec=importlib.util.spec_from_file_location('prism',P/'inspect-shot.py')
pr=importlib.util.module_from_spec(spec);spec.loader.exec_module(pr)
sys.path[:0]=[str(F/'g12'),str(F/'judge')]
from observe import pair
from compare import compare
def read(p):return json.loads(p.read_text())
def put(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
names={'first':['anchor','door','roof','both'],'retake':['repeat','memory','strain','coupled']}
def audit(stage,final):
 root=D/stage;ev=root/'evidence';out=root/'outputs'
 pr.D=root;pr.ev=ev
 pr.inputs()
 sources=read(ev/'sources.json')
 for k in [F/'geometry/target.npz',F/'geometry/occlusion.npz',F.parent/'2026-12-22-negative/outputs/final.mp4',root/'operator.py',D/'programs/intervention.py']:
  sources[str(k.relative_to(D.parent.parent))]=sha(k)
 put(ev/'sources.json',sources)
 base,b,c,d=group=names[stage]
 jobs={};summary={}
 freeze=read(F/'g10/evidence/motion-diagnosis.json')
 def score(z):return {r['code']:r['severity'] for r in z['ranked_problems']}
 for n in group:
  movie=out/(n+'.mp4')
  if not (ev/(n+'-surface.json')).exists():pr.one(n)
  st=[json.loads(t) for t in (ev/(n+'.ndjson')).read_text().splitlines()]
  guide=[t for t in st if t['event']=='guide']
  assert [t['step'] for t in guide]==list(range(14))
  assert st[0]['sha256']==sha(F/'g10/programs/motion.mp4')
  assert next(t['map_sha256'] for t in st if t['event']=='encoded')==sha(F/'g10/programs/gates.npz')
  edits=[t for t in st if t['event']=='value_edit']
  if n!='anchor':
   assert len(edits)==33
   assert {(t['layer'],t['step']) for t in edits}=={(x,k) for x in [12,24,36] for k in range(2,13)}
   assert all(t['qk_unchanged'] and t['changed']>0 and t['maximum_relative']<1 and
              t['interface']==sha(D/'programs/intervention.py') and t['program']==sha(root/'operator.py') and
              t['state']==sha(ev/(n+'.attn.npz')) for t in edits)
  else:assert not edits
  extra=[t for t in st if t['event']=='material_step']
  if stage=='retake' and n!=base:
   assert [t['step'] for t in extra]==list(range(3,13)) and all(t['rms']>0 for t in extra)
   ctrl=next(t for t in st if t['event']=='material_bound')
   assert ctrl['program']==sha(root/'material.py') and ctrl['state']==sha(ev/(n+'.material.npz'))
   assert all((t['cells'],t['door'])=={'memory':(180,180),'strain':(616,0),'coupled':(796,180)}[n] for t in extra)
  else:assert not extra
  assert read(ev/(n+'-settings.json'))['seed']==9652259
  ts,tag=(ev/(n+'.txt')).read_text().splitlines()
  start,end=map(int,ts.split());job,code,gpu=tag.split()
  jobs[n]=dict(seconds=end-start,client_exit=int(code),task_prefix=job,gpu=int(gpu),guide_steps=len(guide),hook_calls=len(edits),material_steps=len(extra),
   by_part=np.sum([t['by_part'] for t in edits],axis=0).tolist() if edits else [],output=sha(movie),rms=[t['correction_rms'] for t in guide])
  diag=read(ev/(n+'-diagnosis.json'));surf=read(ev/(n+'-surface.json'))
  assert sha(movie)==diag['media']['sha256']==surf['sha256']
  risk=score(diag)
  delta=compare(read(ev/(base+'-diagnosis.json')),diag)
  signal=pair([out/(base+'.mp4'),movie])
  clk=signal['clock'][1]
  checks=dict(improved=delta['candidate_for_visual_review'],old=surf['decision']=='no_growth_detected',
              clock=clk['still']==0 and clk['abrupt']<=1,light=risk['light_appearance_distance']<score(freeze)['light_appearance_distance']+5)
  summary[n]=dict(risk=risk,clock=clk,usable=surf['usable_comparisons'],growth=surf['decision'],checks=checks,delta=delta,
      verdict='review' if all(checks.values()) else 'reject')
  if final:assert read(ev/(n+'-flow.json'))['source_hash']==sha(movie)
  print(n,list(risk.values()),surf['usable_comparisons'],surf['decision'],checks,flush=True)
 prior=P/'outputs/plain.mp4' if stage=='first' else D/'first/outputs/both.mp4'
 repeat=pair([prior,out/(base+'.mp4')])
 pairs={'repeat_exact':sha(prior)==sha(out/(base+'.mp4')),'prior':sha(prior),'noise':repeat}
 for x,y in [(base,b),(base,c),(b,d),(c,d),(base,d)]:
  data=pair([out/(x+'.mp4'),out/(y+'.mp4')]);pairs[x+'-'+y]=data
  print(x,y,round(data['panel'],3),round(data['roof'],3),round(data['background'],3))
  if x==base and y!=base:
   key='panel' if y==b else 'roof'
   passed=all(data[k]>1.25*max(.0001,repeat[k]) for k in (['panel','roof'] if y==d else [key]))
   summary[y]['checks']['above_repeat']=passed
   if not passed:summary[y]['verdict']='reject'
 put(ev/'gate.json',dict(permit_expansion=False,results=summary))
 put(ev/'jobs.json',jobs);put(ev/'pairs.json',pairs)
 if final:
  media={str(p.relative_to(root)):pr.probe(p) for p in sorted(root.rglob('*.mp4'))}
  for n in group+['comparison']:
   assert media['outputs/'+n+'.mp4']['decoded_bgr']==media['outputs/'+n+'-slow.mp4']['decoded_bgr']
  put(ev/'media.json',media);print('verified media',len(media))
if __name__=='__main__':audit(sys.argv[1],'final' in sys.argv)
