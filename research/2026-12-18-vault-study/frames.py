"""Generate private contact frames only. Never stage the output folder."""
import sys,json,cv2 as cv
from pathlib import Path
cv.setNumThreads(1)
v,folder=sys.argv[1:];d=Path(folder);cuts=json.loads((d/'final.json').read_text())
p=d/'still';p.mkdir(exist_ok=True)
cap=cv.VideoCapture(v,cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
timeline={}
for j,(l,r) in enumerate(zip(cuts,cuts[1:]),1):
 highlights={180:[5718,5746,5818],244:[8408,8461,8606],250:[8833,8863,8910],267:[9961,9970,9973],386:[12909,12918,12930]}
 for ix,n in enumerate(highlights.get(j,[l+min(3,(r-l)//5),(l+r)//2,r-1-min(3,(r-l)//5)])):
  assert l<=n<r
  timeline.setdefault(n,[]).append((j,ix))
for i in range(cuts[-1]):
 assert cap.grab()
 if i not in timeline:continue
 ok,frame=cap.retrieve();assert ok
 for j,ix in timeline[i]:
  sz=(400,226)if ix==1 else(240,136)
  assert cv.imwrite(str(p/f'{j}-{ix}.jpg'),cv.resize(frame,sz,interpolation=cv.INTER_AREA),[1,87])
print(sum(map(len,timeline.values())))
