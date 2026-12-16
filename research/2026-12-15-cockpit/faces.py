"""Screen full-width forward windshield shots. Not for mirrors, profiles or close crops."""
import cv2
import json
from pathlib import Path
import statistics
from examine import base, crop, moments, original, read, repo
model=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_alt2.xml')
def largest(im):
    if im.shape[1]>704:
        im=cv2.resize(im,(704,round(im.shape[0]*704/im.shape[1])),interpolation=cv2.INTER_AREA)
    gray=cv2.equalizeHist(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY))
    boxes=model.detectMultiScale(gray,scaleFactor=1.08,minNeighbors=5,minSize=(42,42))
    if len(boxes)==0:return None
    x,y,w,h=map(int,max(boxes,key=lambda b:b[2]*b[3]))
    return round((x+w/2)/im.shape[1],3)
def study(c,drive='left'):
    times=moments(c,7)
    centers=[largest(crop(im,c)) for im in read(repo/c['source'],times)]
    found=[x for x in centers if x is not None]
    median=round(statistics.median(found),3) if found else None
    if len(found)<4:
        rule='insufficient'
    elif abs(median-.5)<=.075:
        rule='center-risk'
    elif (median>.5)!=(drive=='left'):
        rule='side-risk'
    else:
        rule='inspect-seat-and-wheel'
    return dict(take=c['take'],frame=times,face_x=centers,median=median,flag=rule)
if __name__=='__main__':
    tests={str(i):study(original[i-1]) for i in [17,29,32,35,36,54,56,84,86]}
    if (base/'approved.json').exists():
        final=json.loads((base/'approved.json').read_text())
        tests={key:{'before':record,'after':study(final[int(key)-1])} for key,record in tests.items()}
    (base/'logs'/'face-screen.json').write_text(json.dumps(tests,indent=2)+'\n')
    for i,rec in tests.items():print(i,rec)
