"""Retime Crosshaul's original score and effects to the actual selected visual cues."""
from conform import D,Q,shots
from pathlib import Path
from copy import deepcopy
import json,subprocess as sp,sys,numpy as np
X=D.parent/'2026-12-17-crosshaul'
def main():
 score=json.loads((X/'sound/timeline.json').read_text())
 orig={i['id']:i for i in score['events']};events=[]
 rows=shots()
 cues=json.loads((D/'edit/accents.json').read_text())
 music=cues.pop('music')
 score['seed']=122124
 score['title']='双索 · 中间那条路'
 def t(key):
  if type(key)in (int,float):return key
  name,off=key.split('@')
  r=next(r for r in rows if r['clip']==name)
  return round((r['start']+int(off))/24,5)
 for n in ['wet-city-bed','yellow-pickup','blue-pickup','vault-and-twin-cables']:
  v=deepcopy(orig[n])
  if 'key_times' in v:
   v['key_times']=[round(x,3)for x in np.interp(v['key_times'],[0,7.63,18.79,21.13,28.0,34.17,42.21,51.45,57.92,64],[t(q)for q in music])]
  events.append(v)
 for i,(key,start,stop,db) in enumerate(cues['fx']):
  v=deepcopy(orig[key]);v['id']=key+'-'+str(i)
  if 'end'in v:
   begin,end=t(start),t(stop);assert end>begin
   def scale(x):return round(begin+(x-v['start'])/(v['end']-v['start'])*(end-begin),4)
   for name in ['pan_times','presence_times','key_times']:
    if name in v:v[name]=list(map(scale,v[name]))
   if 'activity_windows'in v:v['activity_windows']=[list(map(scale,w))for w in v['activity_windows']]
   v['end']=end
  v['start']=t(start);v['gain_db']+=db
  assert 0<=v['start']<64,key
  events.append(v)
 score['events']=events
 score['score']['accent_times']=[t(q)for q in cues['beats']]
 for sec in score['score']['sections']:
  for k in ['start','end']:
   sec[k]=round(float(np.interp(sec[k],[0,7.63,18.79,21.13,28.,34.17,42.21,51.45,57.92,64.],[t(q)for q in music])),4)
 mix=score['mix']
 mix['cabin_windows']=[dict(mix['cabin_windows'][0],start=r['start']/24,end=r['until']/24)for r in rows if r['clip'] in ['look','lock']]
 mix['duck_windows']=[dict(mix['duck_windows'][0],start=t(v)-.125,end=t(v)-.005,gain_db=-8.7)for v in cues['duck']]
 (D/'edit/mix.json').write_text(json.dumps(score,ensure_ascii=False,indent=2)+'\n')
 reviewed=[]
 for r in rows:
  if r['clip']not in cues['sound']:continue
  reviewed.append(dict(source=str((D/'takes'/(r['clip']+'.mp4')).relative_to(D.parents[1])),source_in=int(r['in'])/24,timeline_start=r['start']/24,duration=(r['until']-r['start'])/24,gain_db=-19,pan=.05,lowpass_hz=1850))
 (D/'edit/engines.json').write_text(json.dumps(dict(schema='crosshaul-h3-engine-manifest-v1',segments=reviewed),indent=2)+'\n')
 cmd=[sys.executable,X/'sound/build.py','--timeline',D/'edit/mix.json','--output-dir',Q/'sound','--runtime-dir',Q/'layers']
 if reviewed:cmd+=['--h3-engine-manifest',D/'edit/engines.json']
 sp.run(cmd,check=True)
if __name__=='__main__':main()
