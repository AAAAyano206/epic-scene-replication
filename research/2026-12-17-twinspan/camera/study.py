"""Private screening. Source pictures stay outside the distribution tree."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json,hashlib
cv.setNumThreads(1)
ref=Path(sys.argv[1]); dest=Path(sys.argv[2]);dest.mkdir(exist_ok=True,parents=True)
assert Path(__file__).resolve().parents[1] not in dest.resolve().parents
v=cv.VideoCapture(str(ref));fps=v.get(cv.CAP_PROP_FPS)
i=0;prev=None;stats=[]; board=[];count=0
while True:
 ok,im=v.read()
 if not ok:break
 s=i/fps
 roi=im[40:424,10:-10]
 tiny=cv.resize(roi,(128,60),interpolation=cv.INTER_AREA)
 l=cv.cvtColor(tiny,cv.COLOR_BGR2GRAY)
 hist=cv.calcHist([tiny],[0,1,2],None,[8]*3,[0,256]*3).ravel()
 hist/=hist.sum()
 if prev is not None:
  diff=cv.absdiff(l,prev)
  stats.append([round(s,3),round(float(diff.mean()),2),round(float(abs(hist-h0).sum())/2,3),round(float(l.mean()),2),round(float(l.std()),2)])
 prev=l;h0=hist
 if i%30==0:
  thumb=cv.resize(roi,(220,100),interpolation=cv.INTER_AREA)
  cv.putText(thumb,'%02d:%02d'%(round(s)//60,round(s)%60),(3,96),0,.43,(0,0,0),3,cv.LINE_AA)
  cv.putText(thumb,'%02d:%02d'%(round(s)//60,round(s)%60),(3,96),0,.43,(255,255,255),1,cv.LINE_AA)
  board.append(thumb)
  if len(board)==60:
   cv.imwrite(str(dest/f'{count:02d}.jpg'),np.vstack([np.hstack(board[a:a+6])for a in range(0,60,6)]));count+=1;board=[]
 i+=1
if board:
 board.extend([np.zeros_like(thumb)]*((6-len(board)%6)%6))
 cv.imwrite(str(dest/f'{count:02d}.jpg'),np.vstack([np.hstack(board[a:a+6])for a in range(0,len(board),6)]))
st=np.array(stats); flags=(st[:,1]>24)&(st[:,2]>.30)
cuts=st[flags,0];cuts=cuts[np.r_[True,np.diff(cuts)>.2]]
print(i,round(i/fps,3),'cuts',len(cuts))
for a,b in [(90,206),(208,296),(302,455)]:
 z=cuts[(cuts>=a)&(cuts<b)];print(a,b,len(z),np.median(np.diff(z)))
np.savetxt(dest/'analysis.csv',st,fmt='%.3f',delimiter=',')
np.savetxt(dest/'cuts.csv',cuts,fmt='%.3f')
