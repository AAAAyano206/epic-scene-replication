"""Vertical comparison. Each column of motion comes from the same state time."""
from rushes import film,h
from pathlib import Path
import json
import numpy as np,cv2 as cv
w=h.parents[1]/'.runtime/harbor'
def review(a,b,first,last,label,hz):
    dest=w/label;dest.mkdir(exist_ok=True)
    for k in range(first,last):
        p=f'{k:04d}.jpg'
        x=cv.imread(str(w/a/p));y=cv.imread(str(w/b/p))
        assert x.shape==y.shape
        assert cv.imwrite(str(dest/p),np.vstack([x,y]),[int(cv.IMWRITE_JPEG_QUALITY),97])
    film(dest,label,first,last,hz)
if __name__=='__main__':review('plate-c','plate-west',903,960,'west-review',24)
