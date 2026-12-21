"""Extract aggregate photometry only, never distribute a source frame or an audio sample."""
import sys,cv2 as cv,numpy as np,csv,hashlib,json
from pathlib import Path
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1])
with src.open("rb") as stream:digest=hashlib.file_digest(stream,"sha256").hexdigest()
assert digest=='2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982'
table=list(csv.DictReader((D.parent/'2026-12-18-vault-study/shots.csv').open(encoding='utf-8-sig')))
cap=cv.VideoCapture(str(src))
assert cap.isOpened() and cap.get(7)==20110
# Normalized by the 320 x 180 shot thumbnails used for choosing patches.
regions={'road':[(54,13,91,155,148),(152,49,109,266,152),(174,18,117,90,139)],
 'dark':[(152,104,52,227,82),(174,62,50,151,72),(54,204,56,289,106)],
 'window':[(152,139,37,205,47),(166,204,40,272,65),(174,80,35,139,43)],
 'white':[(166,84,54,142,70),(349,53,40,108,49)],
 'street':[(174,205,21,307,53),(160,176,24,221,96)],
 'metal':[(167,211,72,293,96),(160,90,24,124,45)]}
q=[1,5,15,30,50,70,85,95,99]
report={'source_sha256':digest,'size':[852,480],'fps':30,'quantiles':q,'regions':{},'reserved':[53,81,161,164,168,359]}
for kind,boxes in regions.items():
 curves=[];spots=[]
 for k,x,y,x1,y1 in boxes:
  mid=int(table[k-1]['入帧'])+int(table[k-1]['帧数'])//2
  cap.set(1,mid-1)
  for i in range(3):
   ok,im=cap.read();assert ok
   p=im[round(y*480/180):round(y1*480/180),round(x*852/320):round(x1*852/320)]
   g=cv.cvtColor(p,cv.COLOR_BGR2GRAY)
   curves.append(np.percentile(g,q))
   spots.append((p.astype('f')-g[:,:,None]).mean((0,1)))
 report['regions'][kind]={'patches':boxes,'luma':np.median(curves,axis=0).round(3).tolist(),'bgr_minus_y':np.median(spots,axis=0).round(3).tolist()}
cap.release()
(D/'evidence/photometry.json').write_text(json.dumps(report,indent=2)+'\n')
for k,x in report['regions'].items(): print(k,x['luma'][::2])
