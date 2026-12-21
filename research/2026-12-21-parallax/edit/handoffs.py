"""Compare two estimates of identical exposures and measure the actual one-frame join."""
from picture import *
from grade import compatible
from join import choices
from audit import tile,grid
def window(path,ids):
 c=capture(path);buf=[]
 for i in range(max(ids)+1):
  assert c.grab()
  if i in ids:buf.append(c.retrieve()[1][72:696].copy())
 c.release()
 return buf
def mae(a,b):
 return round(cv.absdiff(a,b).mean(),4)
def main():
 manifest=choices();rows=[];images=[]
 for left,right in zip(manifest,manifest[1:]):
  lf=D/'takes'/(left['name']+'.mp4');rf=D/'takes'/(right['name']+'.mp4')
  if not lf.exists() or not rf.exists():continue
  l=window(lf,range(133,158));r=window(rf,range(25))
  matchfile=E/'seams.json'
  seams=json.loads(matchfile.read_text()) if matchfile.exists() else []
  i=next((t['index']for t in seams if t['left']==left['name']and t['right']==right['name']),12)
  raw=mae(l[i-1],r[i])
  old=mae(l[i],r[i])
  l,r=compatible(l,r)
  seam=mae(l[i-1],r[i])
  intra=np.asarray([mae(m[j-1],m[j]) for j in range(i-5,i+6)for m in [l,r]])
  dist=[mae(x,y)for x,y in zip(l,r)]
  rows.append(dict(raw_change=raw,raw_same_time=old,graded_same_time=mae(l[i],r[i]),first_right=right['first']+i,join_change=seam,median_motion=round(float(np.median(intra)),3),change_percentile=int(np.mean(intra<=seam)*100),same_time_mae=dist))
  images.extend([tile(img,title) for img,title in [(l[i-1],'left -1'),(l[i],'left 0'),(r[i],'right 0'),(r[i+1],'right +1')]])
  print(right['first']+i,seam,round(float(np.median(intra)),3),dist[i])
 if rows:
  grid(images,'handoff-review.jpg',4)
  (E/'handoffs.json').write_text(json.dumps(rows,indent=1)+'\n')
if __name__=='__main__':main()
