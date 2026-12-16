"""Extract presentation frames from the delivered prints without resampling the clocks."""
from pathlib import Path
import subprocess as sp, json, hashlib, re, cv2 as cv, numpy as np
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
tmp=base.parents[1]/'.runtime/apex12'
def sampler(path,indices,rect=None,w=456):
    cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    for n in indices:
        cap.set(cv.CAP_PROP_POS_FRAMES,n)
        ok,frame=cap.read()
        assert ok and round(cap.get(cv.CAP_PROP_POS_FRAMES))==n+1
        if rect:
            x,y,width,height=rect
            frame=frame[y:y+height,x:x+width]
        yield cv.resize(frame,(w,round(w*frame.shape[0]/frame.shape[1])),interpolation=cv.INTER_AREA)
    cap.release()
def save(name,im):
    assert cv.imwrite(str(base/'evidence'/name),im,[1,95])
def tiled(pics,n):
    frames=list(pics)
    return np.vstack([np.hstack(frames[i:i+n]) for i in range(0,len(frames),n)])
take=[4399,4453,4454,4602,4626,4638,4664,4758,4778,4825,4867,4911]
save('review.jpg',tiled(sampler(base/'outputs/apex.mp4',take),3))
save('detail.jpg',tiled(sampler(base/'cinema/witness.mp4',[92,96,103,109,127,144,155,167],(395,24,560,560),336),4))
if (tmp/'rough/witness.mp4').is_file():
    save('lamp.jpg',np.hstack([next(sampler(p,[103],(534,228,364,330),364))for p in [tmp/'rough/witness.mp4',base/'cinema/witness.mp4']]))
frames=(base/'screen/engine.txt').read_text()
values=re.findall(r'^frame=(\d+) .*? ngx=0x1 gpu_wait_ms=([0-9.]+)',frames,re.M)
assert [int(v[0])for v in values]==list(range(632))
assert frames.count('reset=1')==1 and 'feature_create_result=0x1 mode=quality' in frames
report=dict(gpu_success=len(values),wait_ms_median=float(np.median([float(v[1])for v in values])),
            repeated_resets=0,master_frames=take,inputs={})
for p in [base/'physics/shot-087-96hz.json',base/'physics/deformation-96hz.npz',base.parent/'2026-12-16-contact/takes/contact.png',base.parent/'2026-12-16-velocity/outputs/velocity.mp4',base/'screen/highspeed.mp4',base/'screen/expose.mp4',base/'cinema/witness.mp4']:
    with p.open('rb')as f: report['inputs'][str(p.relative_to(base.parents[1]))]=hashlib.file_digest(f,'sha256').hexdigest()
(base/'evidence/renderer.json').write_text(json.dumps(report,indent=2)+'\n')
