import numpy as np,sys,json,cv2 as cv
from pathlib import Path
d=Path(sys.argv[1]);v=sys.argv[2]
a=np.load(d/'metrics.npy');p=np.load(d/'prob.npy')[:,0]
def strength(i):
 h,m,c,t,y=a[i];return (.6*h+.4*m)*(.18+c)**.5
def align(i):
 return max(range(i-2,i+4),key=strength)
peak=[i for i in range(5,len(a)-4) if p[i]>=.18 and p[i]==max(p[i-4:i+5])]
print('net peaks',len(peak),'over .5',sum(p[i]>.5 for i in peak))
from collections import Counter
print('shifts',Counter(align(i)-i for i in peak))
peaks={align(i):float(p[i])for i in peak}
extra={}
for i in range(4,len(a)-4):
 h,m,c,t,y=a[i]
 if h<.045 or c<.19 or i in peaks:continue
 if strength(i)<max(map(strength,range(i-3,i+4))):continue
 amp=strength(i)/(.02+np.median([strength(j) for j in range(i-4,i+5)if j!=i]))
 if (amp>2.5 and c>.28 or c>.64 and m>.085 and amp>1.52) and not any(abs(z-i)<4 for z in peaks):extra[i]=amp
print('extra',len(extra))
print('net',list(peaks.items())[:9])
for n,r in [('net',peaks),('extra',extra)]:
 (d/(n+'.json')).write_text(json.dumps(r))
