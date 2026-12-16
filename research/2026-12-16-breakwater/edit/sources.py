"""Record the exact inherited master, new materials, solver states and camera inputs."""
from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parents[1]
root=here.parents[1]
def info(f):
    with f.open('rb') as src:digest=hashlib.file_digest(src,'sha256').hexdigest()
    return dict(source=str(f.relative_to(root)),bytes=f.stat().st_size,sha256=digest)
indices=['art/*.png','assets/*.jpg','city/photography/*.png','city/*.npz','asset/outputs/*/render-mesh.npz','asset/*.glb','screen/glass-input.npz','structure/*.npz','physics/*.npz','sound/*.m4a','sound/*.flac']
inputs=sorted({item for pattern in indices for item in here.glob(pattern)})
original=here.parent/'2026-12-16-runout/outputs/runout.mp4'
records=list(map(info,inputs+[original]))
assert records[-1]['sha256']=='c14e5b70886437d3ed2d021acba1206db3174d9c899cca30a60a3ae949feeec4'
(here/'evidence/negative.json').write_text(json.dumps(records,indent=2)+'\n')
