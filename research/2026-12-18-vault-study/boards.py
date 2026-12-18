import numpy as np,cv2 as cv,sys,json
from pathlib import Path
cv.setNumThreads(1)
d=Path(sys.argv[1]);a=np.load(d/'metrics.npy')
data=np.memmap(d/'frames.dat',dtype='uint8',shape=(20110,56,128,3),mode='r')
def board(bins,mode,ncol,nrow):
 for page,i in enumerate(range(0,len(bins),ncol*nrow)):
  rows=[];arr=bins[i:i+ncol*nrow]
  for z,frames in enumerate(arr):
   if z%ncol==0:rows.append([])
   row=np.hstack([data[n] for n in frames[1:]])
   row=cv.copyMakeBorder(row,13,2,0,2,cv.BORDER_CONSTANT)
   cv.putText(row,frames[0],(0,11),cv.FONT_HERSHEY_SIMPLEX,.38,(200,245,255),1,cv.LINE_AA);rows[-1].append(row)
  while len(rows[-1])<ncol:rows[-1].append(np.zeros_like(row))
  cv.imwrite(str(d/f'{mode}{page}.jpg'),np.vstack([np.hstack(r) for r in rows]),[1,93])
if __name__=='__main__':
 net={int(i):p for i,p in json.loads((d/'net.json').read_text()).items()}
 extra=[int(i)for i in json.loads((d/'extra.json').read_text())]
 def test(i):return [f'{i}   {net.get(i,0):.2f}  h {a[i,0]:.2f}',i-3,i+2]
 board([test(i)for i in sorted(extra+[i for i,p in net.items()if p<.48])],'weak',4,13)
 cuts=[0]+sorted(net)+[len(data)]
 if (d/'final.json').exists():cuts=json.loads((d/'final.json').read_text())
 board([[f'{j+1}    {l/30:.2f}',(l+r)//2] for j,(l,r) in enumerate(zip(cuts,cuts[1:]))],'mid',8,10)
 board([[f'{j+1}    {l/30:.2f}',l+min(3,(r-l)//4),r-1-min(3,(r-l)//4)] for j,(l,r) in enumerate(zip(cuts,cuts[1:]))],'pair',4,15)
