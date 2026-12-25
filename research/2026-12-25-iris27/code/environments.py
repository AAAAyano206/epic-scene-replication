import cv2, numpy as np,hashlib
from pathlib import Path
for f,name,exposure in [('panos/sky.hdr','cloud',.62),('panos/mall_parking_lot.hdr','sun',.55),('panos/shanghai_bund.hdr','dusk',.25)]:
 a=cv2.imread(f,-1)
 b=cv2.resize(a,(4096,2048),interpolation=cv2.INTER_AREA)
 im=(np.clip(b/(b+exposure),0,1)**.4545*255).astype('uint8')
 cv2.imwrite('data/'+name+'.jpg',im,[1,97])
 print(name,hashlib.sha256(Path(f).read_bytes()).hexdigest())
def hires():
 a=cv2.imread('panos/mall8.hdr',-1)
 im=np.empty_like(a,dtype=np.uint8)
 for i in range(0,len(im),128):
  b=a[i:i+128]
  im[i:i+128]=(np.clip(b/(b+.55),0,1)**.4545*255).astype('uint8')
 cv2.imwrite('data/mall.jpg',im,[1,98])
 print('mall',hashlib.sha256(Path('panos/mall8.hdr').read_bytes()).hexdigest())
if Path('panos/mall8.hdr').exists():hires()
