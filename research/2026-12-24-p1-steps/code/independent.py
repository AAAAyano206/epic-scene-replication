"""Launch one controlled batch using the existing Krea single-view runtime."""
import json,sys
from pathlib import Path
from runtime import render_jobs
dest, variant, numbers, seed = sys.argv[1:]
cues=json.loads(Path('prompts.json').read_text())[variant]
jobs=[]
for j in numbers:
    jobs.append(dict(prompt=cues[int(j)-1],width=1024,height=576,seed=int(seed),
                     out='out/'+dest+'/0'+j+'.png',model='turbo-bf16', encoder='bf16',
                     depth='conds/k3-depth/depth_0'+j+'.png',strength=1.0))
if any(Path(q['out']).exists() for q in jobs): raise FileExistsError(dest)
render_jobs(jobs)
