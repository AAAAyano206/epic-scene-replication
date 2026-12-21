from pathlib import Path
import cv2 as cv, numpy as np,sys,json
cv.setNumThreads(1)
def sheet(p,dest,seq,nx,w):
    v=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2]); cells=[]
    for k,i in enumerate(seq):
        v.set(1,int(i));ok,a=v.read()
        if not ok:raise ValueError((p,i))
        a=cv.resize(a,(w,round(w*a.shape[0]/a.shape[1])),interpolation=cv.INTER_AREA)
        cv.putText(a,str(i),(3,17),0,.51,(0,0,0),3,cv.LINE_AA)
        cv.putText(a,str(i),(3,17),0,.51,(45,208,255),1,cv.LINE_AA)
        cells.append(a)
    while len(cells)%nx:cells.append(cells[-1]*0)
    cv.imwrite(str(dest),np.vstack([np.hstack(cells[k:k+nx]) for k in range(0,len(cells),nx)]))
if __name__=='__main__':sheet(sys.argv[1],sys.argv[2],list(map(int,sys.argv[5:])),int(sys.argv[3]),int(sys.argv[4]))
