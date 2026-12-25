import json,sys,numpy as np,cv2
from pathlib import Path
D=Path(__file__).resolve().parents[1]
F=D/'frames'
stats={}
for k in sys.argv[1:]:
 met=json.load(open(D/('audit-'+k+'.json')))
 vals=[x for r in met.values() for x in r['wheel_edges'] if x is not None]
 active=[v['steering_edge_r'] for v in met.values() if v['steering_edge_r'] is not None]
 raw=json.load(open(F/k/'03.json'))['source']
 wheel=F/k/'03.png';orig=cv2.imread(str(wheel));m=cv2.imread(str(F/raw/'material3.png'),0)
 y=cv2.cvtColor(orig,cv2.COLOR_BGR2GRAY).astype('float32')
 dy=y-cv2.GaussianBlur(y,(0,0),2)
 pairs={};rim=np.zeros(m.shape,'uint8')
 cv2.circle(rim,(584,830),99,1,-1);cv2.circle(rim,(1564,824),103,1,-1)
 for label,id in [('alloy',5),('disc',12),('spoke',4)]:
    ma=cv2.erode(((m==id)&(rim>0)).astype('uint8'),np.ones((3,3),'uint8'))>0
    pairs[label]={'pixels':int(ma.sum()),'median_luma':float(np.median(y[ma])),'mean_absolute_highpass':round(float(np.mean(abs(dy[ma]))),3)}
 stats[k]={'wheel_r_median':round(float(np.median(vals)),5),'wheel_r_min':min(vals),'steering_r_min':min(active),'left_side_pair':pairs}
 print(k,stats[k]['wheel_r_median'],min(vals),min(active),[p['median_luma'] for p in pairs.values()],pairs['disc']['mean_absolute_highpass'])
(D/'surface.json').write_text(json.dumps(stats,indent=1)+'\n')
