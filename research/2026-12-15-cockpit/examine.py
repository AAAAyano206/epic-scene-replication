"""Frame addresses in this directory are zero-based. Sample source motion before grading."""
from pathlib import Path
import json
import cv2
import numpy as np
cv2.setNumThreads(1)
base=Path(__file__).resolve().parent
v2=base.parent/'2026-12-15-crossing'
repo=base.parents[1]
original=json.loads((v2/'edit.json').read_text())
def read(p,frames):
    cap=cv2.VideoCapture(str(p), cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
    assert cap.isOpened(),p
    cap.set(cv2.CAP_PROP_POS_FRAMES,frames[0])
    for j in range(frames[0],frames[-1]+1):
        assert cap.grab(),(str(p),j)
        if j in frames:
            ok,im=cap.retrieve()
            assert ok
            yield im
    cap.release()
def moments(c,count=3):
    return np.linspace(c['first'],c['first']+c['frames']-1,count).round().astype(int).tolist()
def crop(im,c):
    x,y,w=c['left'],c['top'],c['width']
    h=692 if c['take']=='junction-b' else w*15//32
    assert y>=0 and x>=0 and x+w<=im.shape[1] and y+h<=im.shape[0],c
    im=im[y:y+h,x:x+w]
    return cv2.flip(im,1) if c['flip'] else im
def panel(rows,ids,file,width=416,n=3):
    grid=[]
    for number in ids:
        c=rows[number-1]
        imgs=[]
        times=moments(c,n)
        for j,im in zip(times,read(repo/c['source'],times)):
            im=cv2.resize(crop(im,c),(width,width*15//32),interpolation=cv2.INTER_AREA)
            top=np.full((23,width,3),20,dtype='uint8')
            cv2.putText(top,f"{number:02}  {c['take']}    {j}",(7,16),0,.46,(192,215,227),1,cv2.LINE_AA)
            imgs.append(np.vstack([top,im]))
        grid.append(np.hstack(imgs))
    assert cv2.imwrite(str(file),np.vstack(grid),[cv2.IMWRITE_JPEG_QUALITY,92])
if __name__=='__main__':
    panel(original,[54,56,84,86,35],base/'shots'/'before.jpg')
    panel(original,[17,32,46,57,58,59,60,61,82],base/'shots'/'before-axes.jpg',352)
