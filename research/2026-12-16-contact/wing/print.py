"""Compare the two five-minute masters and inspect the actual distribution prints."""
from pathlib import Path
import subprocess as sp
import json
import cv2 as cv
import numpy as np
cv.setNumThreads(1)
here=Path(__file__).resolve().parent
base=here.parent
def master(name):
    f=base/'outputs'/f'{name}.mp4'
    def run(*args):
        return sp.check_output(['ffmpeg','-v','error','-nostdin','-i',str(f),*args,'-hash','sha256','-']).decode()
    s=run('-map','0:v','-c','copy','-f','framehash')
    rows=[line.split(',')for line in s.splitlines()if not line.startswith('#')]
    assert len(rows)==7200
    return sorted((int(r[2]),r[-1])for r in rows),run('-map','0:a','-c','copy','-f','hash').strip()
(a,old),(b,new)=map(master,('final','guard'))
diff=[i for i,(x,y) in enumerate(zip(a,b))if x!=y]
assert diff==list(range(6307,6443))and old==new
rows=[]
for name in ('final','guard'):
    cap=cv.VideoCapture(str(base/'outputs'/f'{name}-screen.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    assert cap.set(1,6307)
    frames=[]
    for k in range(45):
        ok,im=cap.read()
        assert ok and cap.get(1)==6308+k
        if k in [0,8,16,24,29,32,36,44]:
            tile=im[168:316,220:555].copy()
            cv.putText(tile,str(6307+k),(7,18),cv.FONT_HERSHEY_SIMPLEX,.49,(0,0,0),3,16)
            cv.putText(tile,str(6307+k),(7,18),cv.FONT_HERSHEY_SIMPLEX,.49,(250,250,250),1,16)
            frames.append(tile)
    cap.release()
    rows.append(frames)
cv.imwrite(str(here/'print.jpg'),np.vstack([np.hstack(row[k:k+4])for k in (0,4)for row in rows]),[cv.IMWRITE_JPEG_QUALITY,97])
obj=dict(changed_range=[min(diff),max(diff)],changed_packets=len(diff),matched_packets=7200-len(diff),unchanged_audio=old)
print(obj)
(here/'print.json').write_text(json.dumps(obj,indent=1)+'\n')
