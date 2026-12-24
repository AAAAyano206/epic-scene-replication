"""Create anonymous proof sheets. Never changes the source evidence."""
import cv2, numpy as np,sys,random,json
from pathlib import Path
root=Path(sys.argv[1])
job=root/sys.argv[2]
job.mkdir(exist_ok=False)
s=[str(i) for x in sys.argv[3:] for i in sorted(Path(x).glob('[0-9][0-9].png'))]
random.SystemRandom().shuffle(s)
assert s
for i in range(0,len(s),4):
    lines=[]
    for j in range(i,min(i+4,len(s))):
        im=cv2.imread(s[j])
        # Full car at the 1024 inspection scale, plus indexed lossless original.
        (job/('%02d.png'%j)).symlink_to(Path(s[j]).resolve())
        v=cv2.resize(im,(1024,576),interpolation=cv2.INTER_AREA)[116:503,64:960].copy()
        cv2.putText(v,str(j),(9,32),0,.86,(8,203,255),2,cv2.LINE_AA)
        lines.append(v)
    cv2.imwrite(str(job/f'page{i//4}.png'),np.vstack(lines))
(job/'decode.json').write_text(json.dumps(s,indent=1))
