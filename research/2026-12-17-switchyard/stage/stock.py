"""A single fixed display transform, never a per-frame exposure match."""
from pathlib import Path
import numpy as np, cv2 as cv, sys
cv.setNumThreads(1)
from functools import lru_cache
@lru_cache(maxsize=3)
def mask(h,w):
    x=np.linspace(-1,1,w,dtype='f');y=np.linspace(-1,1,h,dtype='f')
    r=x[None,:]**2+.71*y[:,None]**2
    return (1-.073*r**1.75)[...,None]
X=[0,12,28,52,76,104,137,167,200,222,241,255]
LUT=np.round(np.interp(np.arange(256),X,[4,7,17,45,81,120,164,200,222,237,246,251])).astype('uint8')
def print_frame(src,i,interior=False):
    h,w=src.shape[:2]
    if not interior:
        # Suppress isolated high-energy samples on fog, glass and metallic rims.
        mid=cv.medianBlur(src,3)
        base=cv.min(src,cv.add(mid,(29,29,29,0)))
        light=cv.cvtColor(base,cv.COLOR_BGR2GRAY)
        v=cv.LUT(light,LUT)
        gain=np.float32(v)/np.maximum(light,12)
        x=base.astype('f')
        chroma=x-light[...,None]
        x=v[...,None]+chroma*(.88+.16*gain[...,None])
        x=x*np.array([.955,1.01,1.052],np.float32)+np.array([2.55,.35,.08],np.float32)
    else:
        x=src.astype('f')*.976+2.
    # A small halation radius and negative-edge falloff. No optical flow,
    # temporal averaging, artificial camera jitter or duplicate exposures.
    low=cv.resize(x,(w//4,h//4),interpolation=cv.INTER_AREA)
    halo=cv.GaussianBlur(np.maximum(low-158.,0),(0,0),2.7)
    x+=cv.resize(halo,(w,h))*np.array([.071,.091,.140],np.float32)
    x*=mask(h,w)
    x+=np.random.default_rng(807188+i).standard_normal(size=(h,w,1),dtype='f')*1.26
    return np.uint8(np.clip(x,0,255))
def write(src,dest,i,interior=False):
    out=print_frame(src,i,interior)
    assert cv.imwrite(str(dest),out,[cv.IMWRITE_JPEG_QUALITY,98])
if __name__=='__main__':
    inp=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
    for p in sorted(inp.glob('[0-9]*.jpg')):
        if (out/p.name).exists():continue
        im=cv.imread(str(p));assert im is not None
        write(im,out/p.name,int(p.stem))
