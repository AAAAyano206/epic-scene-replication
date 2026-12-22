"""Collect native decoded frames before and after first contact for visual inspection."""
import cv2 as cv, numpy as np
from compare import paths,keys,ev,rates,sample
cv.setNumThreads(1)
times=[0, .50, .60, .667, .80, 1, 1.167, 1.333, 1.5, 1.667, 1.767, 1.833, 2, 2.333, 2.667, 3, 3.5, 3.967]
for key,fps in zip(keys,rates):
    path=paths[key]
    if not path.exists(): continue
    src=[cv.VideoCapture(str(path)),None]; tiles=[]
    for t in times:
        n=min(fps*4-1,round(t*fps))
        f=sample(src,n)
        tile=cv.copyMakeBorder(cv.resize(f,(448,208),interpolation=cv.INTER_AREA),24,0,1,1,cv.BORDER_CONSTANT,value=(25,19,13))
        cv.putText(tile,'%s   F%03d    %.3f s'%(key,n,n/fps),(9,17),cv.FONT_HERSHEY_SIMPLEX,.48,(198,225,240),1,cv.LINE_AA)
        tiles.append(tile)
    src[0].release()
    cv.imwrite(str(ev/(key.lower()+'-frames.jpg')),np.vstack([np.hstack(tiles[i:i+3]) for i in range(0,len(tiles),3)]),[cv.IMWRITE_JPEG_QUALITY,94])
