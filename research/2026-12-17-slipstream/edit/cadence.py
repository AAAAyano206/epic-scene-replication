"""Match every presented slow frame to its unretimed 120 Hz source, with one-frame offset controls."""
from pathlib import Path
import numpy as np,cv2 as cv,subprocess as sp,json
cv.setNumThreads(1)
home=Path(__file__).resolve().parents[1]
def small(name):
    cmd=['ffmpeg','-nostdin','-v','error','-filter_threads','1','-threads','1','-i',home/name,'-an',
         '-vf','scale=256:120:flags=area,format=gray','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as dec:
        while True:
            frame=dec.stdout.read(30720)
            if not frame:break
            assert len(frame)==30720
            yield np.frombuffer(frame,dtype='u1')
        assert dec.wait()==0
def check():
    correct=[];early=[];late=[]
    previous=None
    for a,b in zip(small('screen/native.mp4'),small('outputs/slow.mp4'),strict=True):
        correct.append(cv.norm(a,b,cv.NORM_L1)/len(a))
        if previous is not None:
            early.append(cv.norm(previous[0],b,cv.NORM_L1)/len(a))
            late.append(cv.norm(a,previous[1],cv.NORM_L1)/len(a))
        previous=(a,b)
    n=len(correct)
    def score(v):
        return dict(mean=float(np.mean(v)),p95=float(np.percentile(v,95)),peak=float(max(v)))
    ambiguous=[i for i in range(1,n-1) if correct[i]>=min(early[i-1],late[i])]
    assert n==2150
    assert np.mean(correct)<min(np.mean(early),np.mean(late))*.3
    row=dict(source_hz=120,display_hz=24,source_frames=n,display_frames=n,measure='Mean absolute luma difference after 256 x 120 area reduction, 8-bit',
             paired=score(correct),previous_source=score(early),next_source=score(late),ambiguous_count=len(ambiguous),ambiguous=ambiguous)
    print(row['paired'],row['previous_source'],row['next_source'],len(ambiguous))
    (home/'evidence/cadence.json').write_text(json.dumps(row,indent=2)+'\n')
if __name__=='__main__':check()
