"""Compare decoded frame differences with a same-seed, same-method rerun; no pose correction."""
import cv2 as cv,json,numpy as np,sys
from pathlib import Path
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
def diff(a,b):
 caps=[cv.VideoCapture(str(x)) for x in (a,b)]
 rows=[]
 for i in range(96):
  frames=[cap.read()[1] for cap in caps]
  m=cv.absdiff(*[x[72:696] if x.shape[0]==768 else x for x in frames])
  rows.append([i,float(m.mean()),float(m[190:558,233:952].mean()),float((m.max(axis=2)>16).mean())])
 for c in caps:c.release()
 r=np.array(rows)
 return dict(global_mae=round(float(r[:,1].mean()),4),landing_roi_mae=round(float(r[36:56,2].mean()),4),whole_frame_fraction_over16=round(float(r[:,3].mean()),5))
if __name__=='__main__':
 r=sys.argv[1];p=d/r/'outputs'
 if r=='g1':
  pairs=[('ref','coherent')]+[('ref',q) for q in ['a','b','c']]+[('p'+str(i),'s'+str(i)) for i in range(3)]
 else:
  stem=r if len(r)==2 else 'x'+r[1]
  pairs=[(stem+str(i)+'p',stem+str(i)+'s')for i in range(2)]
 def movie(k):return d.parent/'2026-12-22-keelson/outputs/coherent.mp4' if k=='coherent' else p/(k+'.mp4')
 data={a+'_'+b:diff(movie(a),movie(b)) for a,b in pairs if movie(a).is_file() and movie(b).is_file()}
 for a,b in pairs:
  if a+'_'+b not in data:continue
  raw_a=movie(a).parent.parent/'takes'/(a+'.mp4')
  raw_b=movie(b).parent.parent/'takes'/(b+'.mp4')
  data[a+'_'+b]['pre_export']=diff(raw_a,raw_b)
 (d/r/'evidence/deltas.json').write_text(json.dumps(data,indent=2)+'\n')
 for k,v in data.items():print(k,v['landing_roi_mae'])
