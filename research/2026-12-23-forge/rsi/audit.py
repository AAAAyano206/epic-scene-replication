"""Frozen evaluator. Generated proposals cannot change this file."""
from pathlib import Path
import json,numpy as np,cv2 as cv,sys
D=Path(__file__).resolve().parents[1]
B=D.parent/'2026-12-23-rebar'
sys.path.insert(0,str(B/'programs'))
from fidelity import nearest
cv.setNumThreads(1)
def inspect(name,buffer):
    v=cv.VideoCapture(str(D/'outputs'/(name+'.mp4')))
    ref=cv.VideoCapture(str(B/'outputs/support.mp4'))
    assert v.get(7)==96 and v.get(5)==24
    rows=[]
    for i in range(96):
        a=ref.read()[1];b=v.read()[1]
        tag,part,depth,vis=cv.split(cv.imread(str(buffer/f'support-{i:03d}.png'),-1))
        masks={'wheel':(tag==1)&(part==0),'door':(tag==1)&(part==64),'vault':tag==2,
               'car':cv.morphologyEx((tag==1).astype('uint8'),cv.MORPH_GRADIENT,np.ones((7,7),'u1'))>0}
        ag,bg=[cv.cvtColor(k,cv.COLOR_BGR2GRAY) for k in (a,b)]
        row=dict(frame=i)
        for k,m in masks.items():
            q=nearest(ag,bg,m)
            row[k]=None if q is None else q[2]
        car=(tag==1).astype('u1')
        focus=cv.dilate(car,np.ones((17,17),'u1'))>0
        hsv=cv.cvtColor(b,cv.COLOR_BGR2HSV)
        hot=(hsv[...,0]>4)&(hsv[...,0]<31)&(hsv[...,1]>120)&(hsv[...,2]>210)&focus
        row['orange_pixels']=int(hot.sum())
        row['texture']=round(float(cv.Laplacian(bg,cv.CV_32F)[focus].std()/max(1e-4,cv.Laplacian(ag,cv.CV_32F)[focus].std())),4)
        row['luma_change']=round(float(cv.absdiff(ag,bg)[focus].mean()),4)
        rows.append(row)
    def median(k,start=0,end=96):
        a=[r[k] for r in rows[start:end] if r[k] is not None]
        return round(float(np.median(a)),4) if a else None
    stats={k:median(k) for k in ('car','vault','wheel','door','texture','luma_change')}
    stats.update(roll=median('car',31,39),impact=median('car',39,54),slide=median('car',54),
      max_orange_air=max(r['orange_pixels'] for r in rows[20:39]),
      visible_door_frames=sum(r['door'] is not None for r in rows),
      first_outline_outlier=next((r['frame'] for r in rows if (r['car'] or 0)>6),None))
    target=D/'evidence'/(name+'-review.json')
    target.write_text(json.dumps(dict(stats=stats,rows=rows),indent=1)+'\n')
    print(name,stats)
    return stats
if __name__=='__main__':
    for n in sys.argv[2:]: inspect(n,Path(sys.argv[1]))
