"""Frame-accurate comparison of the independent generation attempts."""
from pathlib import Path
import cv2 as cv
import numpy as np
import json
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
def panel(pairs, filename, width):
    tiles=[]
    for name,indices in pairs:
        sample=[]
        cap=cv.VideoCapture(str(root/'takes'/(name+'.mp4')))
        for n in range(max(indices)+1):
            ok,fr=cap.read()
            assert ok, (name,n)
            if n not in indices: continue
            shrunk=cv.resize(fr,(width,round(width*fr.shape[0]/fr.shape[1])),interpolation=cv.INTER_AREA)
            box=cv.copyMakeBorder(shrunk,0,25,0,0,cv.BORDER_CONSTANT,value=(27,23,22))
            cv.putText(box,f'{name}   {n:03d}',(8,box.shape[0]-8),0,.48,(204,226,244),1,cv.LINE_AA)
            sample.append(box)
        cap.release()
        tiles.append(np.hstack(sample))
    cv.imwrite(str(root/'evidence'/filename),np.vstack(tiles),[cv.IMWRITE_JPEG_QUALITY,94])
if __name__=='__main__':
    panel([(x,[8,33,47,65,90]) for x in ['cross','junction','pass']], 'crossing.jpg',310)
    panel([(x,[14,33,44,60,87]) for x in ['slam','strike']], 'barrels.jpg',310)
