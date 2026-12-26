"""Read masked linear HDR Stokes fields. Keep the target car independent of all maps."""
from pathlib import Path
import numpy as np,OpenEXR,hashlib,json
from PIL import Image
root=Path('raw/full_stokes')
files=json.load(open('raw/probe-inputs.json'))
for rec in files:
    assert hashlib.sha256((Path('raw')/rec['path']).read_bytes()).hexdigest()==rec['sha256']
stats=[]
for k in [26,36,67]:
    mask=np.logical_or.reduce([np.asarray(Image.open(root/'mask'/ch/f'{k}.png').convert('L'))>0 for ch in ('privacy','invalid','saturation')])
    with OpenEXR.File(str(root/'penvmap/thetaphi'/f'{k}.exr'),separate_channels=True) as src:
        f=src.channels()
        x=np.stack([np.stack([f[f'S{n}.{c}'].pixels for n in range(4)],-1)for c in 'RGB'],-2).astype('f')
    good=(~mask)&np.isfinite(x).all((2,3))&(x[...,0].mean(-1)>0)
    x[~good]=0
    # Compute valid mean over each cell in linear space. Flag holes instead of
    # filling with any pixels hidden by privacy, saturation or invalid masks.
    weight=good.reshape(256,4,512,4).sum((1,3))
    e=x.reshape(256,4,512,4,3,4).sum((1,3))/np.maximum(weight,1)[...,None,None]
    e[...,0]=np.maximum(e[...,0],0)
    w=np.sin(np.pi*(np.arange(256)+.5)/256)[:,None]*(weight>0)
    scale=(e[...,0].mean(-1)*w).sum()/w.sum()
    assert np.isfinite(scale) and scale>0
    e/=scale
    dop=np.linalg.norm(e[...,1:3],axis=-1)/np.maximum(e[...,0],.0001)
    stats.append(dict(id=k,valid_pixels=int(good.sum()),fraction=float(good.mean()),empty_bins=int((weight==0).sum()),mean_s0=float(scale),median_dolp=float(np.median(dop[weight>0])),p90_dolp=float(np.percentile(dop[weight>0],90))))
    np.save('raw/env%d.npy'%k,e.astype('f'))
    print(stats[-1])
    del x,f
Path('raw/probes.json').write_text(json.dumps(stats,indent=1)+'\n')
