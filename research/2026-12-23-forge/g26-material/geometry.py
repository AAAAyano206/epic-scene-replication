"""Generate material classes and view-angle buffers natively at 120 Hz from Rebar F."""
from pathlib import Path
import sys,os,inspect,cv2 as cv,numpy as np,time
ROOT=Path(__file__).resolve().parents[3]
B=ROOT/'research/2026-12-23-rebar'
sys.path.insert(0,str(B/'programs'))
import render,lens
from unittest.mock import patch
def main(folder):
    folder.mkdir(parents=True,exist_ok=True)
    src=inspect.getsource(render.Scene.car)
    car=src.replace("np.zeros(len(v),'f')","m['paint'].astype('f')*.1")
    assert car!=src
    import textwrap
    exec(textwrap.dedent(car),render.__dict__)
    render.Scene.car=render.car
    old=Path.read_text
    def modified(self,*a,**kw):
        text=old(self,*a,**kw)
        if self.name=='scene.frag':
            start=text.rindex('geom=vec4(')
            text=text[:start]+"""float cat=0.;
 if(tag==1){
   if(glass< -1.5)cat=(metal<.50 && base.r<.095)?3.:0.;
   else if(glass>.5)cat=2.;
   else if(mat.w>.075 && mat.w<.12)cat=base.r<.16?1.:4.;
 }
 geom=vec4(cat/255.,nv,sky.r,1.);
}
"""
        return text
    with patch.object(Path,'read_text',modified):s=render.Scene('support',np.load(B/'evidence/light.npy'))
    s.env.write(np.zeros((624,1344,3),'u1').tobytes());s.env.build_mipmaps();s.env.use(0)
    start=time.time()
    for t in range(480):
        objects=s.assemble(t);k,r,tr,eye=lens.sample(t);sh=s.shader
        sh['seconds'].value=t/120.;sh['camera'].write(np.ascontiguousarray(r.T,dtype='f'));sh['eye'].value=tuple(eye)
        sh['K'].value=(2*k[0,0]/1344,2*k[1,1]/624,2*k[0,2]/1344-1,2*k[1,2]/624-1)
        sh['neural'].write(s.grade[t].astype('f').tobytes())
        _,seg=s.draw(objects,0)
        sel=seg[:,:,0]>0
        yy,xx=np.nonzero(sel)
        x0,y0,x1,y1=xx.min(),yy.min(),xx.max()+1,yy.max()+1
        roi=seg[y0:y1,x0:x1,:2].copy()
        roi[roi[:,:,0]==0]=0
        np.savez_compressed(folder/f'{t:03}.npz',roi=roi,pos=[x0,y0])
        if t%40==0:print(t,np.bincount(seg[:,:,0].ravel()),round(time.time()-start,1),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
