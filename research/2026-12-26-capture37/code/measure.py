"""Read measured MERL data in half/difference coordinates (isotropic material).
Datasets and rendered derivatives: CC BY-SA 4.0. See sources.md.
"""
import json,hashlib,sys
import numpy as np
from pathlib import Path
def make():
    # Shared 20 lamp directions. Add a cluster around the narrow specular lobe.
    a,b,c=np.meshgrid(np.arange(2,82,4), np.arange(1,86,2.), np.arange(.7,180,6.),indexing='ij')
    m,n,o=np.meshgrid(np.arange(2,82,4), np.arange(-1.93,2.0,.25),np.array([.06,.28,.58,1.5,2.6,3.8,5.1]),indexing='ij')
    i,e,p=[np.deg2rad(np.r_[x.ravel(),y.ravel()])for x,y in [(a,m),(b,m+n),(c,180-o)]]
    wi=np.stack([np.sin(i),0*i,np.cos(i)],1)
    wo=np.stack([np.sin(e)*np.cos(p),np.sin(e)*np.sin(p),np.cos(e)],1)
    h=wi+wo;h/=np.linalg.norm(h,axis=1,keepdims=True)
    th=np.arccos(np.clip(h[:,2],-1,1));ph=np.arctan2(h[:,1],h[:,0])
    xx=np.cos(ph)*wi[:,0];yy=-np.sin(ph)*wi[:,0]
    td=np.arccos(np.clip((wi*h).sum(1),-1,1))
    pd=np.arctan2(yy,xx*np.cos(th)-wi[:,2]*np.sin(th))%np.pi
    ix=(np.minimum((90*np.sqrt(th*2/np.pi)).astype(int),89)*90+np.minimum(np.rad2deg(td).astype(int),89))*180+np.minimum(np.rad2deg(pd).astype(int),179)
    _,rows=np.unique(ix,return_index=True)
    return wi[rows],wo[rows],ix[rows]
def main(source,dst):
    wi,wo,ix=make();info={}
    for f in sorted(source.glob('*.binary')):
        data=f.read_bytes()
        assert tuple(np.frombuffer(data,'<i4',3))==(90,90,180)
        rgb=np.frombuffer(data,'<f8',offset=12).reshape(3,-1).T[ix]*[1,1.15,1.66]/1500.
        ok=np.isfinite(rgb).all(1)&(rgb>=0).all(1)&(rgb.sum(1)>0)
        np.savez(dst/(f.stem+'.npz'),wi=wi[ok].astype('f'),wo=wo[ok].astype('f'),rgb=rgb[ok].astype('f'),index=ix[ok])
        info[f.stem]=dict(sha256=hashlib.sha256(data).hexdigest(),valid=int(ok.sum()),removed=int((~ok).sum()),incident=len(np.unique(wi[ok,2])))
    print(json.dumps(info,indent=1))
if __name__=='__main__':main(*map(Path,sys.argv[1:3]))
