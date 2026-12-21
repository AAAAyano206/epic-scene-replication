"""Record which generated controls were actually sent. No source frames or machine paths."""
from pathlib import Path
import hashlib,sys,json
base=Path(__file__).resolve().parents[1]
assets=Path(sys.argv[1])
def fingerprint(f):
 with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def select(root,names):
 return {s:fingerprint(root/s) for s in names}
record={
 'inputs':select(base.parent,['2026-12-21-fourway/evidence/ids.npz','2026-12-21-ratchet/track/control.npz','2026-12-21-ratchet/rigid/locked.mp4','2026-12-21-silverprint/suspension/coupled.mp4']),
 'guides':{x.name:fingerprint(x) for x in sorted(assets.iterdir()) if x.suffix in ('.png','.mp4','.npz')},
 'images_and_prompts':{x.name:fingerprint(x) for x in sorted((base/'prompts').iterdir()) if x.suffix in ('.txt','.png')},
 'reference_measurements':select(base,['evidence/photometry.json','optics/evidence/reference-statistics.json'])}
for name,v in json.loads((base/'evidence/jobs.json').read_text()).items():
 for e in v.get('trace',[]):
  if e['event']=='frames':assert record['guides'][v['parameters']['clip']]==e['sha256']
  if e['event']=='map':assert record['guides'][e['key']]==e['sha256']
(base/'evidence/inputs.json').write_text(json.dumps(record,indent=2)+'\n')
