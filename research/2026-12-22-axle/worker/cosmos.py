"""Submit once, resume with the saved job id, and fetch exactly that job's output."""
import json,time,sys,hashlib,requests,os
from pathlib import Path
port,label=sys.argv[1:3]
assert label in ('old','new','wet','detail','patrol','contact')
hint='depth'
assert hint in ('depth','seg','edge')
api='http://127.0.0.1:'+str(int(port))+'/v1/videos'
work=Path('results');work.mkdir(exist_ok=True)
out=work/(label+'.mp4');record=work/(label+'.json')
control=Path('in',label+'.mp4').resolve()
prompt=Path('prompts',('original' if label in ('old','new') else ('patrol' if label in ('patrol','contact') else 'depth'))+'.txt').read_text().strip()
form={'model':'nvidia/Cosmos3-Nano-Sim-Transfer','prompt':prompt,'size':'832x480','num_frames':'129','fps':'30','seed':'9652242','control_hint':hint,'control_path':str(control),'extra_params':json.dumps({'emphasize_control_in_prompt':False})}
def save():
    tmp=record.with_suffix('.tmp')
    tmp.write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n')
    tmp.replace(record)
if record.exists():
    info=json.loads(record.read_text())
    if 'id' not in info:raise RuntimeError('Uncertain response, inspect server before any new request')
    assert info['hint']==hint
else:
    info={'hint':hint,'submitted':time.time(),'sha256':hashlib.sha256(control.read_bytes()).hexdigest(),'params':{k:v for k,v in form.items() if k not in ('prompt','control_path')},'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest()}
    save()
    r=requests.post(api,files=[(k,(None,v)) for k,v in form.items()],timeout=180)
    if not r.ok:print(r.status_code,r.text[:900],flush=True)
    r.raise_for_status()
    job=r.json()
    info['id']=job['id'];info['status']=job['status'];save()
    print('submitted',hint,info['id'],flush=True)
target=api+'/'+info['id']
while time.time()-info['submitted']<1600:
    r=requests.get(target,timeout=45);r.raise_for_status();job=r.json()
    if job['status']!=info.get('status'):print(hint,job['status'],round(time.time()-info['submitted']),flush=True)
    info['status']=job['status'];save()
    if info['status']=='completed':break
    if info['status'] in ('failed','cancelled','canceled'):raise RuntimeError(str(job.get('error'))[:800])
    time.sleep(3)
else:raise TimeoutError(hint)
r=requests.get(target+'/content',timeout=120);r.raise_for_status()
assert r.content[4:8]==b'ftyp'
out.write_bytes(r.content)
info['downloaded']=time.time();info['elapsed_s']=round(info['downloaded']-info['submitted'],2)
info['output_sha256']=hashlib.sha256(r.content).hexdigest()
save()
print(hint,len(r.content),info['elapsed_s'],flush=True)
