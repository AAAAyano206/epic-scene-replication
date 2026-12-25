"""Denoise one camera against a physically rendered scene and measured visibility."""
from pathlib import Path
import json,sys,time,hashlib
import numpy as np
from PIL import Image
import torch,torch.nn.functional as F
import runtime as rt
from contextlib import contextmanager
def lum(x):
    return x.float().mean(1,keepdim=True)
def mask(a):
    return torch.from_numpy(a.astype(np.float32))[None,None]
def band(x,n):return F.avg_pool2d(x,n,1,n//2)
def spread(x,n):return F.max_pool2d(x,n,1,n//2)
def grid(x):return F.avg_pool2d(x,8,8).unsqueeze(2)
def ids(source,i,name):
    return np.asarray(Image.open(source/f'{name}{i}.png'))
def regions(source,i):
    ob=ids(source,i,'object');ma=ids(source,i,'material')
    obj=mask((ob>0)|(ma>0))
    wheel=mask(np.isin(ob,[13,14,31,32,33,34,35,36])|np.isin(ma,[5,6,7,12,13,14,15]))
    glass=mask((ob==60)|np.isin(ma,[10,11]))
    paint=mask(ma==2)
    slot=mask(np.isin(ma,[8,16,17,18]))
    parts=mask(np.isin(ma,[6,13,14,15,16,17,21]))
    glass=torch.maximum(glass,mask((ma==21)|((ma==3)&(np.indices(ma.shape)[0]<708))))
    wheel=torch.maximum(wheel,mask((ob>=71)&(ob<=74)))
    return [grid(band(spread(m,9),11)) for m in (obj,wheel,glass,paint,slot,parts)]
@torch.inference_mode()
def run(batch,src,i,modes,seed):
    src=Path('inputs')/src
    folder=Path('out')/batch;folder.mkdir(exist_ok=False,parents=True)
    w,h=Image.open(src/f'{i:02}.png').size
    text=json.loads(Path('cues.json').read_text())[i-1]
    clip=rt.encoder('bf16')
    cond=rt.conditioning(clip,text)
    del clip
    rt.release()
    vae=rt.sd.VAE(sd=rt.comfy.utils.load_torch_file(str(rt.VAE)))
    z=rt.encode_depth(vae,rt.pixels(str(src/f'{i:02}.png')))
    depth=rt.encode_depth(vae,rt.pixels(str(src/f'depth{i}.png')))
    rt.release()
    model=rt.sd.load_diffusion_model(str(rt.MODELS/'diffusion_models/Krea2'/rt.PROFILES['turbo-bf16'].base),model_options={'dtype':torch.bfloat16})
    adapter=rt.KreaControl(model,rt.ADAPTER)
    physical=model.model.process_latent_in(z)
    init=torch.zeros_like(z)
    obj,wheel,glass,paint,slot,parts=regions(src,i)
    Y,X=torch.meshgrid(torch.arange(h//8),torch.arange(w//8),indexing='ij')
    # A rear mark is too small for the material ID. Calibrate a guard area per camera.
    roi={4:(1700,733,138,56),5:(1024,770,242,88),8:(370,723,133,59)}.get(i)
    emblem=0*obj
    if roi:
        x,y,dx,dy=roi
        emblem=((1.3-((X*8-x)/dx)**2-((Y*8-y)/dy)**2)*2).clamp(0,1)[None,None,None]
    rim=grid(band(spread(mask(ids(src,i,'material')==21),15),17))
    # Occlusion-aware glass: protect the projected rim and the A-pillar together.
    ma=ids(src,i,'material')
    tyre=grid(band(mask(ma==7),9))
    steering=torch.zeros_like(obj)
    sy,sx=np.where(ma==21)
    if sx.size:
        x=(sx.max()+sx.min())/2;y=(sy.max()+sy.min())/2
        steering=((1.4-((X*8-x)/143)**2-((Y*8-y)/89)**2)*2).clamp(0,1)[None,None,None]
    info=json.loads((src/f'{i:02}.json').read_text())
    mirror=torch.zeros_like(obj)
    if i not in [1,5]:
        q=np.array([.425,(1 if i in [2,3,4] else -1)*1.017,.85,1])@np.linalg.inv(info['cam_to_world']).T
        x=w/2-w*50/36*q[0]/q[2];y=h/2+w*50/36*q[1]/q[2]
        mirror=((1.3-((X*8-x)/123)**2-((Y*8-y)/82)**2)*2.5).clamp(0,1)[None,None,None]
    for mode in modes.split(','):
        start=time.monotonic();torch.cuda.reset_peak_memory_stats();count=0
        def wrap(apply,args):
            nonlocal count
            pred=apply(args['input'],args['timestep'],**args['c'])
            step=count;count+=1
            ref=physical.to(pred)
            if mode in ('trace','loose','cast','cast2','guard','fidelity','optics'):factor=(.25,.30,.32,.32,.29,.22,.14,.06)[step]
            elif mode=='tight':factor=(.61,.65,.69,.67,.6,.50,.38,.23)[step]
            elif mode=='null':return pred
            else:raise ValueError(mode)
            retain=1-obj*(1-factor)
            retain=torch.maximum(retain,paint*(factor+.095))
            retain=torch.maximum(retain,glass*(factor+.04))
            if mode in ('trace','cast','cast2','guard','fidelity','optics'):
                # Freeze hard features in latent space, leave room for tyre and leather microstructure.
                strength=(.82,.84,.84,.8,.74,.68,.58,.49)[step]
                retain=torch.maximum(retain,wheel*strength)
                retain=torch.maximum(retain,glass*(strength+.06))
                retain=torch.maximum(retain,slot*.7)
                retain=torch.maximum(retain,parts*.92)
                retain=torch.maximum(retain,emblem*.995)
                if mode in ('cast','cast2','guard','fidelity','optics'):
                    retain=torch.maximum(retain,paint*(strength-.05))
            if mode in ('fidelity','optics'):
                # No high-band injection on the rim, glass, trim, lamps, mirror or brakes.
                # Keep a soft boundary round each part. The response may vary on the clearcoat.
                raised=spread(wheel.squeeze(2),5).unsqueeze(2)
                over=torch.maximum(torch.maximum(raised,glass),torch.maximum(parts,rim))
                retain=torch.maximum(retain,raised*(.955-.018*step))
                retain=torch.maximum(retain,glass*.93)
                retain=torch.maximum(retain,rim*.992)
                if mode=='optics':
                    keep=torch.maximum(steering,mirror)
                    # The tire may gain detail. Avoid any changes to wheel metal, valve and brake.
                    rim_metal=spread((wheel-tyre).clamp(0,1).squeeze(2),3).unsqueeze(2)
                    rubber=tyre*(1-rim_metal)
                    retain=retain*(1-.69*rubber)
                    retain=torch.maximum(retain,keep*.999)
                    over=torch.maximum(over,keep)
                delta=(pred-ref).float()
                low=F.avg_pool2d(delta.reshape(-1,1,*delta.shape[-2:]),5,1,2,count_include_pad=False).reshape_as(delta)
                room=(paint*(1-over)*(1-slot)*(1-emblem)).clamp(0,1).to(delta)
                addition=.123*torch.tanh((delta-low)*1.9)
                return (ref.float()+(1-retain.clamp(0,1)).to(delta)*delta+room*(addition-.045*low)).to(pred)
            if mode=='guard':
                # Keep broad irradiance fields, but let the denoiser describe the small-scale residual.
                # Filtering along the two spatial axes only. No blending of decoded pixels.
                delta=(pred-ref).float()
                low=F.avg_pool2d(delta.reshape(-1,1,*delta.shape[-2:]),7,1,3,count_include_pad=False).reshape_as(delta)
                lock=torch.maximum(parts,emblem)
                room=(obj*(1-lock)*torch.maximum(wheel*.65,torch.maximum(paint,glass*.72))).to(delta)
                allowance=(.14,.16,.19,.225,.265,.30,.33,.36)[step]
                blend=(1-retain.clamp(0,1)).to(delta)*delta
                return (ref.float()+blend+room*(allowance*(delta-low)-.12*low)).to(pred)
            return torch.lerp(pred,ref,retain.clamp(0,1).to(pred))
        clone=model.clone();clone.model_options['model_function_wrapper']=wrap
        with adapter.active(clone,depth,1.) as calls:
            s=rt.comfy.sample.sample(clone,rt.comfy.sample.prepare_noise(init,seed),8,1.,'euler','simple',cond.copy(),[],init,seed=seed,disable_pbar=True)
        assert calls[0]==count==8
        rgb=vae.decode(s).reshape(-1,h,w,3)[0]
        assert torch.isfinite(rgb).all() and rgb.std()>.005
        dest=folder/mode;dest.mkdir()
        f=dest/f'{i:02}.png'
        Image.fromarray((rgb.float().clamp(0,1)*255).round().byte().cpu().numpy()).save(f)
        meta=dict(view=i,width=w,height=h,mode=mode,source=src.name,seed=seed,model=rt.PROFILES['turbo-bf16'].base,depth_passes=count,
            seconds=round(time.monotonic()-start,2),peak_mib=round(torch.cuda.max_memory_allocated()/1048576),
            source_sha256=hashlib.sha256((src/f.name).read_bytes()).hexdigest())
        f.with_suffix('.json').write_text(json.dumps(meta,indent=1)+'\n')
        print('DONE',f,meta['seconds'],flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4],int(sys.argv[5]))
