"""Obtain CC0 maps for Asphalt 02 (Poly Haven)."""
from pathlib import Path
import hashlib,subprocess as sp,json
D=Path(__file__).resolve().parents[1];base=D.parents[1]/'.runtime/grit/materials'
base.mkdir(parents=True,exist_ok=True)
links={}
for key in ('diff','nor_gl','rough'):
    url=f'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/asphalt_02/asphalt_02_{key}_2k.jpg'
    p=base/f'{key}.jpg'
    if not p.exists():sp.run(['curl','--fail','-sSL',url,'-o',str(p)],check=True)
    links[key]=dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
f=D/'evidence/asphalt.json'
if f.exists():assert json.loads(f.read_text())==links
else:f.write_text(json.dumps(links,indent=2)+'\n')
