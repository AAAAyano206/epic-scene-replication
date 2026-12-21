"""Export reproducible inference clocks and model evidence without service addresses or queue receipts."""
from pathlib import Path
import json,hashlib,subprocess as sp
D=Path(__file__).resolve().parents[1];Q=D.parents[1]/'.runtime/parallax'
jobs=[]
for take in sorted((D/'takes').glob('*[1-5].mp4')):
 name=take.stem
 s=json.loads((D/'prompts/segments.json').read_text())[int(name[-1])-1]
 log=[json.loads(line)for line in (D/f'evidence/{name}.txt').read_text().splitlines()]
 clocks=(Q/f'logs/{name}.clock').read_text().split()
 meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=width,height,avg_frame_rate,nb_frames,duration','-of','json',take]))['streams'][0]
 assert len(clocks)==2 and int(meta['nb_frames'])==s['frames']
 assert log[0]['event']=='frames' and log[1]['event']=='encode'
 assert [z['step'] for z in log if z['event']=='guide']==list(range(s['steps']))
 assert hashlib.sha256((Q/'clips'/s['clip']).read_bytes()).hexdigest()==log[0]['sha256']
 jobs.append(dict(name=name,seconds=int(clocks[1])-int(clocks[0]),video_sha256=hashlib.sha256(take.read_bytes()).hexdigest(),**meta))
(D/'evidence/jobs.json').write_text(json.dumps(jobs,indent=2)+'\n')
print(len(jobs),sum(j['seconds']for j in jobs))
