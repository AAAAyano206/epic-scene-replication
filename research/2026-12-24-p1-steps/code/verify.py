"""Validate the published still-image ledger and cross-links without using a GPU."""
from pathlib import Path
import hashlib,json,re,sys
from PIL import Image
p=Path(__file__).resolve().parent.parent
q=json.loads((p/'inventory.json').read_text())
errors=[]
frames=list((p/'frames').rglob('??.png'))
refs={f['path']:f for group in q['images'].values() for f in group.values()}
assert len(frames)==len(refs)==q['stats']['outputs']
assert set(refs)=={str(f.relative_to(p)) for f in frames}
for f in frames:
    rel=f.relative_to(p).as_posix()
    doc=json.loads(f.with_suffix('.json').read_text())
    if hashlib.sha256(f.read_bytes()).hexdigest()!=refs[rel]['sha'] or refs[rel]['sha']!=doc['sha256']:errors.append(rel)
    with Image.open(f) as im:
        im.load()
        if im.size!=(doc['width'],doc['height']):errors.append(rel)
    if doc.get('regions') is not None and doc['depth_passes']!=8*(1+len(doc['regions'])):errors.append(rel+' forward count')
    if doc['condition'] in ('k1','k3'):
        d=p.parent/'2026-12-24-p1'
    else:d=p/'conds'
    assert (d/(doc['condition']+'-depth')/('depth_'+f.name)).exists(),f
for page in p.glob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',page.read_text()):
        if '://' in target or target.startswith('#'):continue
        if not (p/target.split('#')[0]).exists():errors.append(str(page.name)+' '+target)
for seq in json.loads((p/'blind-key.json').read_text()).values():
    for k in seq:assert k in [str(f.relative_to(p/'frames')) for f in frames],k
for rec in json.loads((p/'isolation.json').read_text()):
    assert rec['vehicle_after']<rec['vehicle_before'] and rec['bg_after']>0
for j in range(1,7):
    assert (p/'maps'/f'id{j}.png').is_file()
    for scale in (1,2):assert (p/'maps'/f'links{j-1}-{scale}.npz').is_file()
assert not errors,errors
print(q['stats'],'all checked')
