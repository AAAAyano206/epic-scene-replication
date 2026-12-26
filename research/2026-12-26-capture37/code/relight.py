"""Relight the fitted BRDF, omitting simulated lamp multipliers, using the same new three lights."""
from pathlib import Path
import sys,json
import brdf,invert
import torch
from PIL import Image
import numpy as np

@torch.no_grad()
def render(q,dirs,*unused,**kw):
    paint,res,mean,std=q
    wi,wo=dirs
    features=(torch.tensor(invert.reciprocal_features(wi,wo),dtype=torch.float32)-mean)/std
    return (paint(torch.tensor(wi,dtype=torch.float32),torch.tensor(wo,dtype=torch.float32))*torch.exp(res(features))).numpy()

def main(w,destination):
    torch.set_num_threads(2)
    brdf.reciprocal_features=lambda a,b:(a,b)
    brdf.predict_linear=render
    for p in sorted((w/'out').glob('w[0-9]*-*')):
        seed,m=p.name[1:].split('-',1)
        exposure=json.loads((w/'out'/('raw-'+m)/'metrics.json').read_text())['previews']['exposure']
        dest=destination/seed/m
        dest.mkdir(parents=True,exist_ok=True)
        for prefix in ['s','w']:
            base=p.parent/(prefix+p.name[1:])
            state=torch.load(base/'weights.pt',map_location='cpu',weights_only=True)
            assert int(seed)==state['seed']
            branch=state['shared']['primary_neural_model']
            paint=invert.PaintGGX([.1,.1,.1])
            paint.load_state_dict(branch['paint_state_dict'])
            res=invert.ResidualMLP(invert.N_FEATURES)
            res.load_state_dict(branch['residual_state_dict'])
            model=(paint.eval(),res.eval(),state['feature_mean_train'],state['feature_std_train'])
            z=np.load(base/'pred.npz'); v=z['val_idx']
            y=render(model,(z['wi'][v],z['wo'][v]))*z['recovered_intensity'][z['light_id'][v],None]
            err=np.linalg.norm(y-z['pred'][v])/np.linalg.norm(z['pred'][v])
            print(prefix,seed,m,'relative reload error',err,flush=True)
            if not err<.001:raise ValueError('checkpoint disagreement')
            hi=brdf._render_radiance(model,'cpu',384,2,brdf.LIGHTING_SETUPS['light_b'])
            Image.fromarray(brdf._preview_uint8(hi,384,2,exposure)).save(dest/(prefix+'.png'))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
