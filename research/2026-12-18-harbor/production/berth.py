"""Top is the original clean dock. Bottom is the weathered material and additional hardware."""
from prints import w,h,film
from pathlib import Path
import cv2 as cv,numpy as np
cv.setNumThreads(1)
d=w/'berth-pair';d.mkdir(exist_ok=True)
for i in range(168,312):
    before,after=('plate-basin','plate-spray') if i<252 else ('plate-salt','plate-grit')
    f=f'{i:04d}.jpg'
    a,b=[cv.imread(str(w/s/f)) for s in [before,after]]
    assert a.shape==b.shape==(588,1344,3)
    assert cv.imwrite(str(d/f),np.vstack((a,b)),[cv.IMWRITE_JPEG_QUALITY,98])
film(d,'berth-pair',168,312,24,w/'editorial/premiere/feature.wav',286.)
