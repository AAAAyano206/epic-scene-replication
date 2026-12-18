"""Measure cropped frame changes alongside local Hypit candidates. Run outside public dataset."""
import cv2 as cv, numpy as np, json,sys
from pathlib import Path
cv.setNumThreads(1)
v,d=sys.argv[1:3];d=Path(d)
hypit={round(a['at']*30):a['score'] for a in json.loads((d/'bounds.json').read_text())['candidates']}
cap=cv.VideoCapture(v,cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
a=np.zeros((20110,5));pr=None
n=0
while True:
 ok,im=cap.read()
 if not ok:break
 im=cv.resize(im[68:408,12:-12],(128,56),interpolation=cv.INTER_AREA)
 if n==0: out=np.memmap(d/'frames.dat',shape=(20110,56,128,3),mode='w+',dtype='uint8')
 out[n]=im
 gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
 hist=cv.calcHist([im],[0,1,2],None,[8,8,8],[0,256]*3)
 if pr is not None:
  diff=cv.absdiff(pr,im)
  delta=diff.mean()/255
  histd=cv.compareHist(hist,ph,cv.HISTCMP_BHATTACHARYYA)
  # Keep a low-pass difference for reviewing textured motion.
  norm=cv.absdiff(cv.GaussianBlur(im,(9,9),3),cv.GaussianBlur(pr,(9,9),3)).mean()/255
  a[n]=[hypit.get(n,0),delta,histd,norm,gray.mean()]
 pr=im;ph=hist;n+=1
assert n==20110
np.save(d/'metrics.npy',a)
