"""Keep generated images byte-exact, whitelist only reproducibility fields."""
from pathlib import Path
import hashlib,json,shutil,sys
dest=Path(__file__).resolve().parent.parent
root=Path(sys.argv[1])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in sys.argv[2:]:
    for p in sorted((root/'out'/name).rglob('??.png')):
        if not p.stem.isdigit():continue
        a=json.loads(p.with_suffix('.json').read_text())
        f=dest/'frames'/p.relative_to(root/'out')
        f.parent.mkdir(exist_ok=True,parents=True)
        if f.exists():assert digest(f)==digest(p)
        else:shutil.copyfile(p,f)
        fields='job condition cue view width height seed op strength steps depth_passes base adapter encoder peak_mib seconds elapsed peak_allocated_mib probe_sha256'.split()
        meta={k:a[k] for k in fields if k in a}
        if 'op' not in a:
            meta.update(cue='fixed',op='base',view=int(f.stem),condition='k3')
        if 'regions' in a:
            meta.update(cue='yard',condition='rays' if 'rays-depth' in a['depth'] else 'yard',op='region',
                regions=[dict(kind=Path(t['mask']).stem,weight=t['weight']) for t in a['regions']])
        if name.startswith('sealed'):
            meta['op']='region-record' if f.parent.name=='record' else 'region-window'
        meta.update(sha256=digest(f))
        if 'sha256' in a: assert a['sha256']==meta['sha256']
        f.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
def rel(s):
    return str(Path(s).relative_to(root/'out'))
decode={i.parent.name:[rel(s) for s in json.loads(i.read_text())] for i in sorted(root.glob('s*/decode.json'))}
(dest/'blind-key.json').write_text(json.dumps(decode,indent=1)+'\n')
