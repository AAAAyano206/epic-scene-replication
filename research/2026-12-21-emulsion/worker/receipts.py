"""Export timings, seeds, hashes and local job names, excluding private endpoints."""
import json,hashlib,subprocess as sp
from pathlib import Path
D=Path(__file__).resolve().parents[1];Q=D.parents[1]/'.runtime/emulsion'
out=[]
for clock in sorted((Q/'logs').glob('*.clock')):
 tag,kind=clock.stem.rsplit('-',1); args=(D/'prompts'/(tag+'.args')).read_text().split()
 pic,seed,seconds,reference=args
 source=D/('stills/'+tag+'.png' if kind=='image' else 'takes/'+tag+'.mp4')
 ts=clock.read_text().split()
 assert len(ts)==2 and clock.with_suffix('.receipt').exists()
 def digest(p):
  with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
 meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,nb_frames,duration','-of','json',source]))['streams'][0]
 out.append(dict(job=clock.stem,kind=kind,seed=int(pic if kind=='image' else seed),conditioning=None if kind=='image' else [reference]+(['end']if tag=='transfer'else []),seconds_requested=int(seconds)if kind=='video'else 0,elapsed_seconds=int(ts[1])-int(ts[0]),sha256=digest(source),**meta))
print([(a['job'],a['elapsed_seconds'])for a in out])
(D/'evidence/jobs.json').write_text(json.dumps(out,indent=1)+'\n')
