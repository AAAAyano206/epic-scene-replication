"""Retrieve and hash-check the official full-Stokes panoramas and their masks."""
from pathlib import Path
import subprocess,hashlib,concurrent.futures,sys,json
base='https://huggingface.co/datasets/yongheeoh/penvmap/resolve/main/'
root=Path('raw');root.mkdir(exist_ok=True)
def get(path):
    f=root/path
    f.parent.mkdir(exist_ok=True,parents=True)
    if not f.exists() or (path!='SHA256SUMS' and hashlib.sha256(f.read_bytes()).hexdigest()!=checks[path]):
        subprocess.run(['curl','--http1.1','-fsSL','--retry','2','--max-time','220',base+path+'?download=true','-o',str(f)+'.part'],check=True)
        Path(str(f)+'.part').rename(f)
    return f
checks={name:h for h,name in (line.split(None,1) for line in get('SHA256SUMS').read_text().splitlines() if line)}
def collect(path):
    f=get(path)
    h=hashlib.sha256(f.read_bytes()).hexdigest()
    assert h==checks[path],path
    print(path,f.stat().st_size,flush=True)
    return dict(path=path,sha256=h,bytes=f.stat().st_size)
paths=['full_stokes/metadata.csv']+['full_stokes/'+path.format(i)for i in (26,36,67)for path in ('penvmap/thetaphi/{}.exr','mask/saturation/{}.png','mask/privacy/{}.png','mask/invalid/{}.png')]
with concurrent.futures.ThreadPoolExecutor(4) as ex:files=list(ex.map(collect,paths))
(root/'probe-inputs.json').write_text(json.dumps(files,indent=1)+'\n')
