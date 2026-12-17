"""Avoid bleeding DLSS history onto disoccluded edges. No synthetic frames."""
import cv2 as cv, numpy as np,json,sys
from pathlib import Path

root=Path(sys.argv[1])
cv.setNumThreads(1)
target=root/'resolved';target.mkdir(exist_ok=True)
meta=json.loads((root/'sweep.json').read_text())
if len(sys.argv)>2:
    start,end=map(int,sys.argv[2:4])
    meta['frames']=[f for f in meta['frames'] if start<=f['frame']<end]
for f in meta['frames']:
    stem=f['stem'];dest=target/(stem+'.out')
    if dest.is_file() and dest.stat().st_size==1920*840*8:continue
    jx,jy=f['sample_offset']
    rgb=np.fromfile(root/'linear/source'/(stem+'.rgba'),dtype='<f2').reshape(560,1280,4).astype('f')
    # Scale the pixel centres, including Blender's sensor shift, in linear space.
    M=np.float32([[1.5,0,.25+1.5*jx],[0,1.5,.25-1.5*jy]])
    cur=cv.warpAffine(rgb,M,(1920,840),flags=cv.INTER_LANCZOS4,borderMode=cv.BORDER_REPLICATE)
    history=np.fromfile(root/'linear'/(stem+'.out'),dtype='<f2').reshape(840,1920,4).astype('f')
    cur=np.maximum(cur,0)
    # Preserve the temporal reconstruction on flat fields while limiting large
    # local excursions at the lightbar, decals, glazing, wheel and sparks.
    err=(abs(history[:,:,:3]-cur[:,:,:3])/(.22+cur[:,:,:3])).mean(axis=2)
    w=np.clip(.62-1.6*cv.GaussianBlur(err,(3,3),.68),.13,.59)[...,None]
    mix=cur+(history-cur)*w
    np.clip(mix,0,64000).astype('<f2').tofile(dest)
    if f['frame']%25==0:print('MERGE',stem,round(float(w.mean()),3),flush=True)
(target/'input.json').write_text(json.dumps(meta)+'\n')
