"""Pick a single handover within each overlap, never skip or blend exposures."""
from picture import *
from handoffs import window,mae
def match(seg):
 report=[]
 for k in range(len(seg)-1):
  a,b=seg[k:k+2]
  paths=[D/'takes'/(s['name']+'.mp4')for s in (a,b)]
  if not all(p.exists()for p in paths):continue
  l=window(paths[0],range(133,158));r=window(paths[1],range(25))
  g=cv.VideoCapture(str(O/'guide-120.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
  g.set(1,b['first'])
  guide=[g.read()[1] for _ in range(25)];g.release()
  from grade import compatible
  l,r=compatible(l,r)
  def residual(x,y,t):
   # Difference of generated and simulated frame changes. Use a wide area
   # for exposure match and a 2x downsample for broad structural motion.
   scale=lambda z:cv.resize(z,(672,312),interpolation=cv.INTER_AREA).astype('f')
   m=scale(x)-scale(guide[t-1])
   n=scale(y)-scale(guide[t])
   return round(float(abs(n-m).mean()+.7*abs((n-m).mean(axis=(0,1))).mean()),4)
  candidates=[]
  for i in range(6,20):
   expected=.5*(residual(l[i-1],l[i],i)+residual(r[i-1],r[i],i))
   measured=residual(l[i-1],r[i],i)
   intra=np.asarray([mae(m[j-1],m[j])for j in range(i-5,i+6)for m in [l,r]])
   percentile=float(np.mean(intra<=mae(l[i-1],r[i])))
   candidates.append(dict(percentile=round(percentile,3),frame=b['first']+i,index=i,expected=expected,observed=measured,score=round(measured-.28*expected+.018*abs(i-12)+.9*max(0,percentile-.745),4)))
  pick=min([d for d in candidates if d['percentile']<=.75]or candidates,key=lambda a:a['score'])
  report.append(dict(left=a['name'],right=b['name'],frame=pick['frame'],index=pick['index'],candidates=candidates))
 (E/'seams.json').write_text(json.dumps(report,indent=1)+'\n')
 return report
if __name__=='__main__':
 from join import choices
 for d in match(choices()):print(d['left'],d['frame'],d['candidates'][6],d['candidates'][d['index']-6])
