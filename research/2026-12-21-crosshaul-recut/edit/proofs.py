from pathlib import Path
import cv2 as cv,numpy as np,sys
D=Path(__file__).resolve().parents[1]
Q=D.parents[1]/'.runtime/recut'
cv.setNumThreads(1)
def strip(path,frames=6,size=244):
 stream=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2]);count=int(stream.get(7))
 assert stream.isOpened() and count>0,path
 selected=set(np.linspace(0,count-1,frames).round().astype(int).tolist());line=[]
 for k in range(count):
  ok,pic=stream.read();assert ok
  if k not in selected:continue
  a=cv.resize(pic,(size,round(size*pic.shape[0]/pic.shape[1])),interpolation=cv.INTER_AREA)
  for w,col in [(3,(0,0,0)),(1,(210,242,255))]:cv.putText(a,path.stem+' '+str(k),(4,17),0,.43,col,w,cv.LINE_AA)
  line.append(a)
 stream.release()
 return np.hstack(line)
if __name__=='__main__':
 tag=sys.argv[1]
 files=[D/'takes'/f'{n}.mp4'for n in sys.argv[2:]]
 a=np.vstack([strip(f,5,222) for f in files])
 cv.imwrite(str(Q/(tag+'.jpg')),a,[cv.IMWRITE_JPEG_QUALITY,92])
