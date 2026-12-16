"""Reproject the original painted wing mirror around its tracked inboard edge.
The adjacent body is the same frame with a smooth boundary displacement, never colour-inpainted.
"""
from pathlib import Path
import json,cv2 as cv,numpy as np,subprocess as sp,hashlib,sys
p=Path(__file__).resolve().parent
w=p.parent
d=w.parent/'2026-12-16-impact/damage/quay-held.mp4'
cv.setNumThreads(1)
def ease(a,b,x):
 x=np.clip((x-a)/(b-a),0.,1.);return x*x*(3.-2.*x)
def reproject(f,cx,cy,i):
 # Camera pans through a grazing angle. Rotate glass toward the A pillar. The base and the quarter panel are fixed.
 x0,y0=round(cx)-77,round(cy)-62
 roi=f[y0:y0+124,x0:x0+174]
 yy,xx=np.indices(roi.shape[:2],dtype=np.float32)
 a,b=xx+x0-cx,yy+y0-cy
 r=ease(15,50,i)
 # Perspective magnification across the near and far rim, anchored at the stalk.
 left=-15.-r*4.
 right=23.+r*6.
 size=right-left
 hinge_x=left-3.
 theta=np.deg2rad(46.-r*4.)
 projected=size*np.cos(theta)
 u=(a-hinge_x)/projected
 v=(b-3)/21.
 # Monotone extension into disoccluded paint, horizontal derivative remains positive.
 spread=(size-projected)*(1.-ease(1.02,1.+(62.-r*8.)/projected,u))
 strength=ease(-44,-21,b)*(1.-ease(1,19,b))* (.38+.62*ease(-10.,10.,a-b*.22))
 inner=np.maximum(0.,np.minimum(1.,u))
 disp=(spread*inner+.60*ease(-.84,.1,u)*(1.-ease(.88,2.47,u)))*strength
 tangent=(1.-ease(1.,2.1,u))*ease(-.45,.05,u)*strength
 xmap=xx+disp+(np.clip(v,-1.,1.)*1.28)*tangent
 ymap=yy+(1.3-3.3*inner)*tangent+.055*disp
 corrected=cv.remap(roi,xmap.astype('f'),ymap.astype('f'),cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT)
 fold=ease(-1.,.12,u)*(1.-ease(.82,1.18,u))*ease(-17.,-11.,b)*(1.-ease(6.,15.,b))
 spec=(corrected[:,:,2].astype('f')<.83*corrected[:,:,0]+4).astype('f')
 spec=cv.GaussianBlur(spec,(5,5),1)
 corrected=np.clip(corrected*(1.-.18*fold[:,:,None]*spec[:,:,None]),0,255).astype('uint8')
 out=f.copy()
 out[y0:y0+124,x0:x0+174]=corrected
 assert np.array_equal(out[410:],f[410:])
 assert np.array_equal(out[:295],f[:295])
 return out,float(np.diff(xmap).min()),float(disp.max())
def main():
 cap=cv.VideoCapture(str(d),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1]);assert cap.grab()
 dest=p/'arrival.mp4'
 cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-s','1344x768','-pix_fmt','bgr24','-r','24','-i','-','-an','-c:v','libx264','-crf','13','-threads','2','-pix_fmt','yuv420p','-preset','veryfast','-movflags','+faststart',str(dest)]
 records=json.loads((w/'mirror/metrics.json').read_text())['frames']
 assert len(records)==136
 rows=[];meta=[]
 with sp.Popen(cmd,stdin=sp.PIPE) as pipe:
  for r in records:
   ok,frame=cap.read(); assert ok
   x,y,i=round(r['smoothed_x']),r['track'][1],r['source_frame']
   out,du,shift=reproject(frame,r['smoothed_x'],y,i)
   meta.append(dict(source=i,min_horizontal_step=du,max_shift_px=shift,changed_pixels=int(np.any(out!=frame,axis=2).sum())))
   pipe.stdin.write(out.tobytes())
   if i in (1,12,20,28,36,42,50,66,94,111,124,136):
    rows.append(np.vstack([f[y-64:y+73,x-99:x+121] for f in [frame,out]]))
  pipe.stdin.close();assert not pipe.wait()
 cap.release()
 grid=np.vstack([np.hstack(rows[i:i+4]) for i in range(0,len(rows),4)])
 cv.imwrite(str(p/'comparison.jpg'),grid,[1,97])
 print(min(v['min_horizontal_step'] for v in meta))
 (p/'tracking.json').write_text(json.dumps(dict(decoded=136,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),frames=meta),indent=1)+'\n')
if __name__=='__main__':main()
