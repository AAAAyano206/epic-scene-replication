"""Sparse image observations only. Never uses film pixels as output or camera calibration."""
from pathlib import Path
import numpy as np,cv2 as cv,json,hashlib,sys,subprocess as sp
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1];private=Path(sys.argv[1])
def read(n,t,count,roi):
 p=private/n
 with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
 x,y,w,h=roi
 cmd=['ffmpeg','-nostdin','-v','error','-ss',str(t),'-threads','2','-i',str(p),'-vf',f'fps=8,crop={w}:{h}:{x}:{y},scale=320:148:flags=area,format=gray','-frames:v',str(count),'-f','rawvideo','-']
 a=np.frombuffer(sp.check_output(cmd),'u1').reshape(count,148,320)
 lab=[]
 for m in a:
  # Contrast of visible contours in each clip. Never compare 8-bit levels as exposure stops.
  grad=cv.Sobel(m,cv.CV_32F,1,0);gy=cv.Sobel(m,cv.CV_32F,0,1)
  lab.append([float(m.mean()),float(np.percentile(cv.magnitude(grad,gy),90))])
 z=np.asarray(lab)
 return dict(source=n,sha256=digest,roi=roi,start=t,count=count,fps=8,proxy=[320,148],gray_mean=z[:,0].round(3).tolist(),
             gradient_p90=z[:,1].round(3).tolist(),median_ratio_of_adjacent_luminance_change=round(float(np.median(abs(np.diff(z[:,0])))/np.mean(z[:,0])),6))
table={'roll_camera':read('miami.webm',102,18,[592,452,780,330]),'street':read('mumbai-street.webm',3,32,[70,20,820,340])}
(d/'references/contrast.json').write_text(json.dumps(table,indent=2)+'\n')
for k,v in table.items():print(k,v['median_ratio_of_adjacent_luminance_change'])
