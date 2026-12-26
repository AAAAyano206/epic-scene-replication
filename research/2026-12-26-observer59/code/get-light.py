"""Fetch only the 48 contracted lighting views and their calibration manifests."""
import json,sys,subprocess,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
items=json.loads((root/'log'/'illumination-sources.json').read_text())
base='https://huggingface.co/datasets/OpenIllumination/OpenIllumination/resolve/main/lighting_patterns/obj_01_car/'
for name,sha,n in items:
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    f=Path('raw')/name
    f.parent.mkdir(parents=True,exist_ok=True)
    if not f.exists():
        subprocess.run(['curl','--retry','2','-fsSL',base+name,'-o',str(f)],check=True)
    assert len(f.read_bytes())==n and hashlib.sha256(f.read_bytes()).hexdigest()==sha
