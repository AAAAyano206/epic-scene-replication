"""Measure visible pixels and projection. No image-space prior from the S plate."""
import sys,json,cv2 as cv,numpy as np
from pathlib import Path
from props import a,D,p,pose
import lens,boom
from review import sha
boom.install()
root=Path(sys.argv[1]);rec=[]
for t in range(0,480,5):
    m=cv.imread(str(root/('nested-%03d.png'%(t//5))),-1)
    tag,piece,depth,vis=cv.split(m)
    def bounds(obj):
        yy,xx=np.nonzero(tag==obj)
        return [int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())] if len(xx) else []
    car,box=bounds(1),bounds(2)
    rec.append(dict(frame=t//5,car=car,box=box,police_pixels=int((tag==1).sum()),door_pixels=int(((tag==1)&(piece==64)).sum()),vault_pixels=int((tag==2).sum()),roof_peak_m=float(max(a[t][k] for k in ('p0','p1','p2','p3')))))
print('wall',[(i,rec[i]['door_pixels']) for i in [12,22,24,28,31,35,36,37,38,40,44,49,52,95]])
print('bounds',np.array([r['car']for r in rec]).min(0),np.array([r['car']for r in rec]).max(0))
print('gap',min(row['car'][0]-row['box'][2] for row in rec[40:]))
s=D.parent/'2026-12-23-spindle/free/evidence'
files=[s/'states.csv',s/'contacts.csv',s/'model.xml',*map(lens._source_path,range(96)),lens.CONCRETE,lens.ASPHALT,D.parent/'2026-12-17-switchyard/vehicles/assets/sedan.glb']
(D/'evidence/visibility.json').write_text(json.dumps({'frames':rec,'source_sha256':{f.name:sha(f) for f in files},'license':lens.LICENSE},ensure_ascii=False,indent=1)+'\n')
