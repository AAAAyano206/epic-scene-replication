"""Check amber marker count through approach and alignment before occlusion."""
from pathlib import Path
import cv2,json,numpy as np
import generate
cv2.setNumThreads(1)
w=Path(__file__).resolve().parent
sample=(0,26,48,54,60,65,68,95)
def amber(im,i):
 x0=1040 if i<16 else 965 if i<22 else 790
 b,g,r=cv2.split(im[370:545,x0:])
 mask=np.uint8((r>153)&(g>80)&(b<120)&(r.astype(float)>1.55*b))
 _,_,stats,xy=cv2.connectedComponentsWithStats(mask,8)
 return [[round(x+x0,1),round(y+370,1)]for (x,y),stat in zip(xy[1:],stats[1:]) if stat[4]>9]
clips=[cv2.VideoCapture(str(w/f'brake-v{i}.mp4'),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])for i in [3,4]]
source=generate._load()
tiles=[];counts=[];delta=[]
for i in range(138):
 a,b=[c.read()[1]for c in clips]
 if i>=50:delta.append(float(cv2.absdiff(source[i],b).mean()))
 if i<67:counts.append(dict(frame=i,v3=amber(a,i),v4=amber(b,i)))
 if i in sample:
  line=[]
  for tag,image in zip(('Source','V3','V4'),[source[i],a,b]):
   tile=cv2.resize(image[245:594,585:],(420,193),interpolation=cv2.INTER_AREA)
   cv2.rectangle(tile,(0,0),(108,23),(18,18,18),-1)
   cv2.putText(tile,f'{tag} f{i}',(4,16),0,.48,(255,248,209),1,cv2.LINE_AA);line.append(tile)
  tiles.append(np.hstack(line))
for c in clips:c.release()
cv2.imwrite(str(w/'review-v4.jpg'),np.vstack(tiles))
data=dict(decoded=len(source),post_reconnect_max_mean_absolute_error=max(delta),lamp_detection=counts)
(w/'v4-check.json').write_text(json.dumps(data,indent=1)+'\n')
print('old/new marker components f53-66',[(len(v['v3']),len(v['v4']))for v in counts[53:67]])
print('decoded',len(source),'max post reconnect MAE',max(delta))
