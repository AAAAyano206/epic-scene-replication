"""Compress excess police reflections and one isolated specular flare in its own frame."""
import cv2 as cv
import numpy as np,subprocess as sp,csv,sys
from pathlib import Path
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
cap=cv.VideoCapture(str(d/'outputs'/(sys.argv[1]+'.mp4')))
proc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-r','24','-s','1344x624','-i','-','-threads','2','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','12','-movflags','+faststart',str(d/'outputs/final.mp4')],stdin=sp.PIPE)
rows=[];panels=[]
def soft(x,s):return cv.GaussianBlur(x,(0,0),s)
for f in range(96):
    ok,pic=cap.read();assert ok
    dst=pic.copy()
    if f<22 or 37<=f<=40:
        top=390 if f<24 else 456
        roi=pic[top:,434:994].astype('f')
        b,g,r=cv.split(roi)
        sat=np.clip((b-g-19)/50,0,1)
        if 37<=f<=39:
            sat=np.maximum(sat,np.clip((r-g-45)/90,0,1)*np.clip((b-g-6)/26,0,1))
        if f==40:
            # Short highlight preceding a dark frame. Only reduce its intensity.
            sat=np.clip((r-b-22)/47,0,1)*np.clip((r-86)/86,0,1)
        # The specular core can be white. Only include it next to saturated pixels.
        footprint=soft(cv.dilate(sat,np.ones((17,17),np.uint8)),5.2)
        matte=np.maximum(footprint,soft(sat,1.2))
        matte*=np.clip(np.arange(len(matte))[:,None]/24.,0.,1.)
        luminance=cv.cvtColor(roi,cv.COLOR_BGR2GRAY)[:,:,None]
        target=roi*.29+luminance*.71
        target=target/(1.+.0046*target)+2
        if f>=37:
            matte*=.52 if f<40 else .84
        dst[top:,434:994]=np.clip(roi+(target-roi)*matte[:,:,None],0,255).astype('uint8')
    if f in [9,14,15,16,37,38,39,40,41,42]:
        panels.append(np.hstack([a[380:,430:974] for a in [pic,dst]]))
    diff=cv.absdiff(pic,dst)
    rows.append([f,int((diff.max(axis=2)>4).sum()),int(diff.max())])
    proc.stdin.write(dst.tobytes())
proc.stdin.close();assert proc.wait()==0
cv.imwrite(str(d/'evidence/spill.jpg'),np.vstack(panels),[cv.IMWRITE_JPEG_QUALITY,94])
with (d/'evidence/spill.csv').open('w') as fp:
    w=csv.writer(fp,lineterminator='\n');w.writerow(['frame','pixels_difference_gt4','peak']);w.writerows(rows)
print([r for r in rows if r[1]>100])
