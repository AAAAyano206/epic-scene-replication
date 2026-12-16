"""Reconcile seed, worker clock, returned duration, hash and accepted source interval."""
from pathlib import Path
import hashlib, json, subprocess as sp
here=Path(__file__).resolve().parents[1]
folder=here/'takes'
meta=[]
selection=json.loads((here/'edit/selection.json').read_text())
jobs=dict(r.split() for r in (folder/'jobs.list').read_text().splitlines())
for kind,ext in [('stills','.png'),('shots','.mp4')]:
    starts={}
    for s in (folder/(kind+'.events')).read_text().splitlines():
        label,seed,time,value=s.split()
        if value=='start':
            assert label not in starts
            starts[label]=int(time)
            continue
        path=folder/(label+ext)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==value
        probe=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames,duration,r_frame_rate','-of','json',path]))['streams'][0]
        item=dict(name=path.name,seed=int(seed),seconds=int(time)-starts.pop(label),bytes=path.stat().st_size,sha256=value,media=probe)
        if ext=='.mp4':
            item.update(job=jobs[label],requested_seconds=4,step_count=4,input=label+'.png',selected=[[x['first'],x['first']+x['count']] for x in selection if x['source']=='takes/'+path.name])
            assert all(0<=a<b<=int(probe['nb_frames']) for a,b in item['selected'])
        if ext=='.png': item['media']={k:v for k,v in probe.items() if k in ('width','height')}
        meta.append(item)
    assert not starts
assert len(meta)==6
(here/'evidence/generation.json').write_text(json.dumps(meta,indent=2)+'\n')
