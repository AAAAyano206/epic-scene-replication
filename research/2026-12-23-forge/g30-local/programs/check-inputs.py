from pathlib import Path
import cv2 as cv, numpy as np,json,hashlib
D=Path(__file__).resolve().parents[1]
cv.setNumThreads(1)
def main():
    clips=[cv.VideoCapture(str(D/'inputs'/(n+'.mp4'))) for n in ('base','local','offset')]
    p=json.loads((D/'intervention.json').read_text());dx,dy=p['shift']
    rows=[]
    for i in range(129):
        a,b,c=[v.read()[1] for v in clips]
        d=b.astype('i2')-a
        e=c.astype('i2')-a
        y,x=np.nonzero(np.any(d!=0,axis=2))
        count=len(x)
        assert count==int(np.any(e!=0,axis=2).sum())==p['pixels_per_frame'][min(i,119)]
        m=d[y,x].astype('i4');n=e[y+dy,x+dx].astype('i4')
        assert np.array_equal(np.sign(m),np.sign(n))
        rows.append(dict(frame=i,count=count,local_rgb_abs=int(abs(m).sum()),offset_rgb_abs=int(abs(n).sum()),max_difference=int(abs(m-n).max(initial=0))))
    result=dict(local_rgb_abs=sum(r['local_rgb_abs'] for r in rows[:120]),offset_rgb_abs=sum(r['offset_rgb_abs']for r in rows[:120]),max_rgb_difference=max(r['max_difference']for r in rows),frames=rows)
    (D/'rgb-check.json').write_text(json.dumps(result,indent=1)+'\n')
    print({k:v for k,v in result.items() if k!='frames'})
if __name__=='__main__':main()
