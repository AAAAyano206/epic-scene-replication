"""Record the exact inherited master, new materials, solver states and camera inputs."""
from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parents[1]
root=here.parents[1]
def info(f):
    with f.open('rb') as src:digest=hashlib.file_digest(src,'sha256').hexdigest()
    return dict(source=str(f.relative_to(root)),bytes=f.stat().st_size,sha256=digest)
indices=['art/*.png','assets/*.jpg','city/*.npz','asset/outputs/*/render-mesh.npz','asset/*.glb','frame/*.npz','cabin/*.npz','cabin/*.glb','frame/source/*','structure/*.npz','physics/*.npz','scene/*.npz','sound/samples/*.ogg','sound/*.m4a','sound/*.flac']
inputs=sorted({item for pattern in indices for item in here.glob(pattern)})
original=here.parent/'2026-12-16-breakwater/outputs/breakwater.mp4'
records=list(map(info,inputs+[original]))
assert records[-1]['sha256']=='2d145c96d08fd926deda4c098c1eba48e2d6dd863f844557a56a0c772fee02d0'
(here/'evidence/negative.json').write_text(json.dumps(records,indent=2)+'\n')
