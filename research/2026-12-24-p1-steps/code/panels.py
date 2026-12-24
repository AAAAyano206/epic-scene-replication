"""Anonymous row-major 3xN inspection proof. Detail rows retain sensor pixels."""
import cv2,numpy as np,sys
from pathlib import Path
job=Path(sys.argv[1]); mode=sys.argv[2]
imgs=[]
for p in sorted(job.glob('??.png')):
    orig=cv2.imread(str(p))
    s=cv2.resize(orig,(1024,576),interpolation=cv2.INTER_AREA)
    if mode=='rear':
        tmp=s[291:566,445:993].copy()
    elif mode=='wheels':
        tmp=orig[int(len(orig)*.57):int(len(orig)*.975),:];tmp=cv2.resize(tmp,(600,137),interpolation=cv2.INTER_AREA)
    else: tmp=cv2.resize(s,(400,225),interpolation=cv2.INTER_AREA)
    cv2.putText(tmp,p.stem,(4,23),0,.68,(5,203,255),2,cv2.LINE_AA)
    imgs.append(tmp)
while len(imgs)%3:imgs.append(np.zeros_like(imgs[-1]))
for i in range(0,len(imgs),18):
    a=imgs[i:i+18]
    cv2.imwrite(str(job/f'{mode}{i//18}.jpg'),np.vstack([np.hstack(a[j:j+3]) for j in range(0,len(a),3)]),[cv2.IMWRITE_JPEG_QUALITY,94])
