"""Verify every output frame and proof of original model requests."""
from pathlib import Path
import json,hashlib,subprocess as sp
D=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
seen=set(); manifest={}
for q in sorted((D/'runs').glob('*.json')):
    n=q.stem; r=json.loads(q.read_text())
    assert r['id'] not in seen
    seen.add(r['id']);assert r['params']['seed']=='9652242'
    assert r['output_sha256']==sha(q.with_suffix('.mp4')) and r['sha256']==sha(D/'inputs'/(n[:-2]+'.mp4'))
    assert r['prompt_sha256']==hashlib.sha256((D/'prompt.txt').read_text().strip().encode()).hexdigest()
    assert r['status']=='completed'
assert len(seen)==8
for p in sorted(D.rglob('*.mp4')):
    proc=sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',str(p),'-f','null','-'],capture_output=True)
    assert proc.returncode==0 and not proc.stderr,(p,proc.stderr[:180])
    info=json.loads(sp.check_output(['ffprobe','-loglevel','error','-show_streams','-select_streams','v:0','-of','json',str(p)]))['streams'][0]
    speed=6 if p.stem.endswith('-slow')else 30
    frames=120 if p.parent.name=='outputs' else 129
    assert int(info['nb_frames'])==frames and info['r_frame_rate']==f'{speed}/1'
    assert abs(float(info['duration'])-frames/speed)<1e-4
    manifest[str(p.relative_to(D))]=dict(sha256=sha(p),fps=speed,frames=frames,seconds=frames/speed,width=info['width'],height=info['height'])
assert len(manifest)==34,len(manifest)
(D/'manifest.json').write_text(json.dumps(manifest,indent=1)+'\n')
print(len(seen),'jobs',len(manifest),'clips decoded')
