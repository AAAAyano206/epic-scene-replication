import subprocess as sp, json, re,hashlib
from pathlib import Path
p=Path(__file__).resolve().parents[1]
rows={}
for vid in sorted(p.rglob("*.mp4")):
 info=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(vid)]))['streams']
 assert len(info)==1,vid
 s=info[0]
 hz=int(s['r_frame_rate'].split('/')[0])
 assert (s['width'],s['height']) in ((1344,624),(1920,1008),(1920,1080)),vid
 assert hz in (24,48,60,120) and s['r_frame_rate']==str(hz)+'/1' and float(s['duration'])==4.0 and int(s['nb_frames'])==4*hz,vid
 check=sp.check_output(['ffmpeg','-v','error','-xerror','-threads','2','-i',str(vid),'-map','0:v:0','-threads','1','-f','framemd5','-']).decode()
 hs=[line.split(',')[-1].strip() for line in check.splitlines() if not line.startswith('#')]
 assert len(hs)==len(set(hs))==4*hz,vid
 rows[str(vid.relative_to(p))]={'sha256':hashlib.sha256(vid.read_bytes()).hexdigest(),'width':s['width'],'height':s['height'],'fps':hz,'frames':len(hs),'distinct':len(set(hs)),'duration':4}
 print(vid.name,hz,len(hs),len(set(hs)),flush=True)
(p/'evidence/files.json').write_text(json.dumps(rows,indent=2)+'\n')
for f in p.rglob('*.md'):
 for target in re.findall(r'\]\(([^)]+)\)',f.read_text()):
  if not target.startswith('http') and not (f.parent/target).exists(): raise FileNotFoundError((f,target))
ledger=json.loads((p/'evidence/jobs.json').read_text())
for name,job in ledger.items():
 assert job['elapsed_s']>0
 assert [e['step'] for e in job['trace'] if e['event']=='guide']==(list(range(14)) if job['parameters']['guide'] else [])
 assert rows[f'outputs/{name}.mp4']['frames']==96
assert len(ledger)==10
assert ledger['anchor']['parameters']['guide'] and not ledger['open']['parameters']['guide']
for field in ('seed','key','last','steps','frames'):
 assert ledger['anchor']['parameters'][field]==ledger['open']['parameters'][field]
assert ledger['anchor']['parameters']['clip']=='ground.mp4'
assert rows['ground/guide.mp4']['sha256']==next(x['sha256'] for x in ledger['anchor']['trace'] if x['event']=='frames')
assert ledger['steel']['parameters']['clip']==ledger['surface']['parameters']['clip']=='balance.mp4'
for pair in [('surface','steel'),('plate','frame'),('plain','print'),('impact','dense')]:
 a,b=[ledger[k]['parameters'] for k in pair]
 assert all(a[k]==b[k] for k in a if k not in ('name','clip'))
print('verified',len(rows),'videos and',len(ledger),'inference traces')
