"""Extract the same times in both encoding routes without modifying the videos."""
import cv2 as cv,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parents[1];cv.setNumThreads(1)
keys=['legacy-100-a','legacy-090-a','lossless-100-a','lossless-090-a']
frames=[0,18,38,49,54,61,87,119]; w=382;h=177
grid=np.zeros((len(frames)*(h+22),4*w,3),np.uint8)
for j,name in enumerate(keys):
    c=cv.VideoCapture(str(D/'runs'/(name+'.mp4')))
    t=-1
    for i,f in enumerate(frames):
        while t<f:
            ok,z=c.read();assert ok;t+=1
        x=j*w;y=i*(h+22)
        grid[y+22:y+h+22,x:x+w]=cv.resize(z[47:433],(w,h),interpolation=cv.INTER_AREA)
        cv.putText(grid,f'{name}   F{f:03d}   {f/30:.3f}s',(x+10,y+16),cv.FONT_HERSHEY_DUPLEX,.46,(230,238,226),1,cv.LINE_AA)
    c.release()
cv.imwrite(str(D/'outputs/review.jpg'),grid,[cv.IMWRITE_JPEG_QUALITY,92])
