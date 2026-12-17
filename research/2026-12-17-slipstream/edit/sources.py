"""Record the exact inherited master, new materials, solver states and camera inputs."""
from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parents[1]
root=here.parents[1]
def info(f):
    with f.open('rb') as src:digest=hashlib.file_digest(src,'sha256').hexdigest()
    return dict(source=str(f.relative_to(root)),bytes=f.stat().st_size,sha256=digest)
indices=['panels/*.npz','occupant/*.npz','street/*.npz','street/*-photos.json','art/*.png','assets/*.jpg','city/*.npz','asset/outputs/*/render-mesh.npz','asset/*.glb','frame/*.npz','cabin/*.npz','cabin/*.glb','frame/source/*','structure/*.npz','physics/*.npz','scene/*.npz','sound/samples/*.ogg','sound/*.m4a','sound/*.flac']
inputs=sorted({item for pattern in indices for item in here.glob(pattern)})
original=here.parent/'2026-12-16-keel/outputs/keel.mp4'
records=list(map(info,inputs+[original]))
assert records[-1]['sha256']=='25aaf222ad60e9318473b6c76fd0325734a23c5492d4f1629d418e90ab527e62'
(here/'evidence/negative.json').write_text(json.dumps(records,indent=2)+'\n')
