"""Decode the same timestamps and compare to the original unconditioned generation."""
from pathlib import Path
from review import stream,ev
import numpy as np,cv2 as cv,json
cv.setNumThreads(1)
out={}
for k in ('light','firm','anchor'):
    if not (ev.parent/'outputs'/(k+'.mp4')).exists():continue
    d=[]
    for a,b in zip(stream('c3'),stream(k)):
        d.append(float(np.square(cv.absdiff(a,b).astype('f')).mean()))
    assert len(d)==96
    out[k]={'rgb_psnr_db':round(10*np.log10(255**2/np.mean(d)),3),'frame_mse':np.round(d,4).tolist()}
    print(k,out[k]['rgb_psnr_db'])
(ev/'difference.json').write_text(json.dumps(out,indent=2)+'\n')
