"""Import one acknowledged SGLang request after transfer with its trusted digest."""
from pathlib import Path
import sys
import json
import hashlib
import subprocess as sp
import shutil
here=Path(__file__).resolve().parents[1]
root=here.parents[1]
tmp=root/'.runtime/redline'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,j):
    data=json.dumps(j,ensure_ascii=False,indent=2)+'\n'
    if p.exists():assert p.read_text()==data
    else:p.write_text(data)
for label in sys.argv[1:]:
    starts={}
    for s in (tmp/(label+'.motion')).read_text().splitlines():
        name,seed,stamp,ref=s.split()
        if ref=='start':
            starts[name]=int(stamp)
            continue
        assert not (here/'logs'/(name+'.jsonl')).exists()
        raw=tmp/(name+'.mp4')
        assert sha(raw)==ref
        job=(tmp/(name+'.receipt')).read_text().splitlines()[0].split()[-1]
        assert len(job)==36
        prm=here/'prompts'/(name+'.txt')
        src=here/'outputs/frames'/(name+'.png')
        dst=here/'outputs/takes'/raw.name
        if not dst.exists():shutil.copyfile(raw,dst)
        assert sha(dst)==ref
        rec=dict(state='success',prompt_id=job,seed=int(seed),sha256=ref,bytes=dst.stat().st_size,model='MiniMaxAI/MiniMax-H3',variant='fl2va',backend='SGLang',steps=4,requested_seconds=6,run_ms=(int(stamp)-starts[name])*1000,submitted_ms=starts[name]*1000,prompt_sha256=sha(prm))
        save(here/'logs'/(name+'.json'),rec)
        save(here/'logs'/(name+'-input.json'),dict(name=name,seed=int(seed),input=[dict(path=str(src.relative_to(root)),sha256=sha(src))],prompt=prm.read_text().strip()))
        sheet=here/'shots'/(name+'.jpg')
        if not sheet.exists():
            sp.run(['ffmpeg','-v','error','-threads','2','-i',dst,'-vf','select=not(mod(n\\,13)),scale=292:-2,tile=4x3','-frames:v','1','-y',sheet],check=True)
        print(name,ref[:10])
