"""Evaluate two learned lobes and direct measured-table sampling on the same sphere."""
from pathlib import Path
import json,sys
import numpy as np
from PIL import Image
import torch
import brdf,lobe

def table(wi,wo):
    h=wi+wo; h/=np.maximum(np.linalg.norm(h,axis=1,keepdims=True),1e-10)
    a=np.arccos(h[:,2].clip(0,1)); az=np.arctan2(h[:,1],h[:,0])
    x=wi[:,0]*np.cos(az)+wi[:,1]*np.sin(az)
    y=-wi[:,0]*np.sin(az)+wi[:,1]*np.cos(az)
    b=np.arccos((wi*h).sum(1).clip(0,1))
    c=np.arctan2(y,x*np.cos(a)-wi[:,2]*np.sin(a))%np.pi
    pos=(np.minimum((90*np.sqrt(a*2/np.pi)).astype(int),89)*90+np.minimum(np.rad2deg(b).astype(int),89))*180+np.minimum(np.rad2deg(c).astype(int),179)
    return pos

def photographic(w,base):
    torch.set_num_threads(2)
    first=brdf.reciprocal_features;inference=brdf.predict_linear
    for f in sorted((w/'raw').glob('*.binary')):
        m=f.stem
        dest=base/'frames'/'calibrated'/m;dest.mkdir(parents=True,exist_ok=True)
        rgb=np.fromfile(f,dtype='<f8',offset=12).reshape(3,-1).T.clip(min=0)*[1,1.15,1.66]/1500.
        exposure=json.loads((w/'out'/('raw-'+m)/'metrics.json').read_text())['previews']['exposure']
        for name,func in [('measured',table),('raw',first),('lobe',lobe.radial)]:
            brdf.reciprocal_features=func
            if name=='measured':
                net=None
                brdf.predict_linear=lambda _,i,*a,**kw:rgb[i]
            else:
                net,_=brdf.load_weights(w/'out'/(name+'-'+m)/'weights.pt','cpu')
                brdf.predict_linear=inference
            high=brdf._render_radiance(net,'cpu',384,2,brdf.LIGHTING_SETUPS['light_b'])
            im=brdf._preview_uint8(high,384,2,exposure)
            Image.fromarray(im).save(dest/(name+'.png'))
        print(m,flush=True)
if __name__=='__main__':photographic(Path(sys.argv[1]),Path(__file__).resolve().parents[1])
