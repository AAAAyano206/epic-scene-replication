"""Independent uncut wide camera. The five-to-one exposure picks the middle native sample."""
from stage import Scene,ROOT,np,cv,filmout
from optic import curve,perspective
import sys
s=Scene((1920,900),ROOT/'assets')
path=ROOT/'wide';path.mkdir(exist_ok=True)
preview='--preview' in sys.argv
if not preview:enc=filmout(ROOT/'screen/estuary.mp4',1280,600,24,'14',2)
# Stabilised crane. Stay inside the calibrated channel and above the bridge furniture.
keys=[(0,-14.,-43.,19.,3.,18.,3.75,36.),(375,-18.,-31.,12.6,2.,12.,3.22,37.),
      (830,-21.,-23.,11.7,4.,8.,3.05,40.),(1070,-22.,-15.,10.1,5.,6.,2.73,41.),
      (1288,-23.,-4.,11.2,5.,4.,2.4,44.),(1550,-23.,7.,11.8,3.,2.,2.23,43.),
      (2150,-17.,25.,13.5,1.,0.,3.12,39.)]
q=s.m['pos'][:,0,1].astype(float)
a=np.arange(-65,66);weight=np.exp(-a*a/680.)
cy=np.convolve(np.pad(q,65,'reflect',reflect_type='odd'),weight/weight.sum(),'valid')
for j in range(430):
    i=j*5+2
    if preview and j not in [0,42,92,137,177,212,231,252,277,306,374,429]:continue
    for u in [i-1,i]:
        k=curve(keys,u);offset=np.array([0.,cy[u],0.])
        eye=offset+k[:3];aim=offset+k[3:6]
        s.cam[u]=(eye,aim,k[6],perspective(eye,aim,k[6],32/15))
    raw=s.render(i).read(components=3,alignment=1)
    rgb=cv.resize(np.frombuffer(raw,'u1').reshape(900,1920,3)[::-1],(1280,600),interpolation=cv.INTER_AREA)
    if preview:cv.imwrite(str(path/f'{j:04}.jpg'),rgb[:,:,::-1])
    else:enc.stdin.write(rgb.data)
if not preview:enc.stdin.close();assert enc.wait()==0
