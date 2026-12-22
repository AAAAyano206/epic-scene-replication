"""Validate each reference and delivery against its real cadence; retain source SHA-256."""
import subprocess as sp,numpy as np,cv2 as cv,json,hashlib
from pathlib import Path
from measure import d,movies
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def analyse(p):
    video=cv.VideoCapture(str(p))
    fps=video.get(cv.CAP_PROP_FPS);n=int(video.get(cv.CAP_PROP_FRAME_COUNT));assert fps>0,p
    dims=[int(video.get(i)) for i in (cv.CAP_PROP_FRAME_WIDTH,cv.CAP_PROP_FRAME_HEIGHT)]
    stamps=[float(r.split(',')[0]) for r in sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',str(p)]).decode().splitlines() if r.strip() and r[0].isdigit()]
    assert len(stamps)==n and max(abs(t-i/fps) for i,t in enumerate(stamps))<.00005,(p,n,len(stamps))
    decoded=set()
    for i in range(n):
        ok,bgr=video.read();assert ok
        decoded.add(hashlib.sha256(bgr.tobytes()).digest())
    assert not video.read()[0]
    video.release()
    duration=n/fps
    if p.parent.name!='takes':
        expect={'slow':16,'parts':16,'detail-5x':20,'feedback':20}.get(p.stem,4)
        if p.name in ('load.mp4','study.mp4','seat.mp4') and p.parent.name=='inputs':expect=4.3
        assert abs(duration-expect)<1e-4,(p,duration)
        if p.parent.name=='outputs':assert len(decoded)==n,(p,len(decoded))
    return dict(width=dims[0],height=dims[1],frames=n,fps=fps,seconds=duration,distinct=len(decoded),sha256=digest(p))
if __name__=='__main__':
    data={}
    for p in sorted(set(d.rglob('*.mp4'))|set(movies().values())):
        key=str(p.relative_to(d.parent))
        row=analyse(p)
        print(key,row['frames'],row['distinct'],row['seconds'],flush=True)
        data[key]=row
    (d/'evidence/files.json').write_text(json.dumps(data,indent=2)+'\n')
