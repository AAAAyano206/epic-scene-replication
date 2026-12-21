"""Audit final card assignments, contact geometry and per-shot GPU time."""
import json,hashlib,numpy as np
from pathlib import Path
T=Path(__file__).resolve().parent;Q=T.parents[2]/'.runtime/rivet'
def check():
 doc=json.loads((T/'structure.json').read_text())
 models=doc['components']
 matched=set();key=Q/'body/TaurusBL/TaurusD_BL_V4d.key'
 assert hashlib.sha256(key.read_bytes()).hexdigest()==doc['source_sha256']
 with key.open(errors='replace') as stream:
  for line in stream:
   if line.strip()!='*PART':continue
   title=next(row.strip() for row in stream if row.strip() and not row.startswith('$'))
   card=next(row for row in stream if row.strip() and not row.startswith('$'))
   k,s,m=card.split()[:3]
   if k not in models:continue
   assert k==s==m and models[k]['title']==title
   matched.add(k)
 assert matched==set(models)
 result=dict(verified_component_ids=len(matched),wheel_test_samples=72)
 for sample in ['before-contact','clearance']:
  a=np.loadtxt(T/(sample+'.tsv'))
  assert a.shape==(690,5) and not np.max(a[:,1:3]) and np.min(a[:,3])>=0
  ride=a[:72,3]*1000
  result[sample]=dict(low_mm=ride.min(),median_mm=np.median(ride),high_mm=ride.max(),spread_mm=np.ptp(ride),lowest_overall_m=a[:,3].min())
 a=np.loadtxt(T/'motion.tsv');total,ok,error=a.sum(0)
 result['motion']=dict(pairs=len(a),confident=int(total),within_4px=ok/total,mean_px=error/total)
 for prefix in ['t','v']:
  data=[json.loads((Q/'logs'/f'{prefix}-{k}-print.json').read_text()) for k in ('chase','bends','viaduct','funnel','impact','bridge')]
  assert sum(row['scene_samples'] for row in data)==28800
  result[prefix]=dict(scenes=6,samples=28800,render_s=round(sum(row['elapsed']for row in data),2),post_s=round(sum(row['seconds']for row in data),2))
  if prefix=='t':(T/'rejected.json').write_text(json.dumps(data,indent=1)+'\n')
 (T/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result)
if __name__=='__main__':check()
