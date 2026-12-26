"""Measure a relative angular envelope, not the unknown vehicle's full BRDF."""
from pathlib import Path
import numpy as np,hashlib,sys,json
p=Path(sys.argv[1])
raw=p.read_bytes()
assert np.frombuffer(raw,'<i4',count=3).tolist()==[90,90,180]
rgb=np.frombuffer(raw,'<f8',offset=12).reshape(3,90,90,180)*np.array([1.,1.15,1.66])[:,None,None,None]/1500
valid=(rgb.min(0)>=0)&(rgb.max(0)>0)
# Average around the specular ridge at theta_h close to zero, per viewing angle.
lum=np.einsum('i,ijkl->jkl',[.2126,.7152,.0722],rgb)
z=np.where(valid,lum,np.nan)[:8]
p50=np.nanmedian(z,axis=(0,2));ok=np.isfinite(p50)&(p50>0)
v=np.interp(np.arange(90),np.flatnonzero(ok),p50[ok]);v/=np.median(v[20:55])
Path('raw/ridge.json').write_text(json.dumps(dict(material=p.stem,source_hash=hashlib.sha256(raw).hexdigest(),valid_bins=int(ok.sum()),factor=v.tolist()),indent=1)+'\n')
print(p.stem,ok.sum(),v[::15])
