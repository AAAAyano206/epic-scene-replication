"""Flag the colour of exhausted path transparency in this daylight setup."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json
cv.setNumThreads(1)
out=[]
for name in sys.argv[1:]:
    for f in sorted(Path(name).glob('[0-9]*.jpg')):
        im=cv.imread(str(f))
        assert im is not None, f
        roi=im[im.shape[0]//4:]
        mask=cv.inRange(roi,(187,183,178),(193,189,184))
        mask=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((5,5),np.uint8))
        n,_,stats,_=cv.connectedComponentsWithStats(mask)
        if n<2:continue
        x,y,w,h,area=stats[1+stats[1:,4].argmax()].tolist()
        if area>32:out.append([int(f.stem),area,x,y+im.shape[0]//4,w,h])
print(json.dumps(out))
