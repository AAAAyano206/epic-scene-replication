"""Generate internal view correspondences for rigid reprojection refinement."""
from learn import *
import io
s=Scan();out=Path('work/pairs');out.mkdir(exist_ok=True)
for i,(fn,C,gt,P) in enumerate(obs(s,'fit')):
 uv,z,con,r=P
 if i%2:continue
 im,a=s.draw(P,t.cat([s.color(C).clamp(0,1),z[:,None]],1),480,640)
 save(im[:,:,:3],out/fn)
 dep=(im[:,:,3]/a.clamp_min(.0001))*(a>.9)
 Image.fromarray((dep*3000).clamp(0,65000).cpu().numpy().astype('uint16')).save(out/(fn+'.png'))
