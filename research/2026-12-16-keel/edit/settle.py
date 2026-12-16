"""Confirm ambiguous thumbnail matches at original resolution using luma and high-frequency detail."""
from pathlib import Path
import cv2 as cv,numpy as np,json
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
check=json.loads((root/'evidence/preliminary/cadence.json').read_text())['ambiguous']
def read(path,indices):
    if not indices:return {}
    c=cv.VideoCapture(str(root/path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    start=min(indices)
    assert c.set(cv.CAP_PROP_POS_FRAMES,start)
    result={}
    for i in range(start,max(indices)+1):
        assert c.grab()
        if i in indices:
            ok,x=c.retrieve()
            assert ok and int(c.get(cv.CAP_PROP_POS_FRAMES))==i+1
            y=cv.cvtColor(x,cv.COLOR_BGR2GRAY)
            assert y.shape==(900,1920)
            result[i]=y
    c.release()
    return result
def scores(a,b):
    return [float(cv.norm(a,b,cv.NORM_L2SQR)/a.size),float(cv.norm(cv.Laplacian(a,cv.CV_16S),cv.Laplacian(b,cv.CV_16S),cv.NORM_L2SQR)/a.size)]
ref=read('screen/native.mp4',{j for i in check for j in [i-1,i,i+1]})
slow=read('outputs/slow.mp4',set(check))
proof={}
for i in check:
    s=[scores(ref[k],slow[i])for k in (i-1,i,i+1)]
    proof[i]=dict(mse_previous_current_next=s,nearest_offset=(np.argmin(s,axis=0)-1).tolist())
print([v['nearest_offset']for v in proof.values()])
(root/'evidence/settle.json').write_text(json.dumps(dict(method='1920x900 squared distance, luma and Laplacian of luma. Current frame has offset 0.',frames=proof),indent=2)+'\n')
