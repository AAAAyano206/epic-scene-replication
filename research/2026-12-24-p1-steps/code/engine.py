"""Frozen Krea2 weights. Intervene inside Euler denoising, never after decoding."""
from pathlib import Path
import sys,time,json,hashlib
import numpy as np
from PIL import Image
import runtime as rt
import torch
import torch.nn.functional as F

def latent_map(name,w,h):
    return F.interpolate(rt.pixels(str(name))[...,0].unsqueeze(1),size=(h//8,w//8),mode='area').unsqueeze(2)

@torch.inference_mode()
def experiment(job,mode,cue,views,seed,scale,weight):
    started=time.monotonic()
    folder=Path('out')/job
    folder.mkdir(parents=True,exist_ok=False)
    w,h=1024*scale,576*scale
    condition='yard' if cue=='yard' else 'k3'
    prompts=json.loads(Path('prompts.json').read_text())[cue]
    clip=rt.encoder('bf16')
    text={j:rt.conditioning(clip,prompts[j-1]) for j in views}
    del clip
    rt.release()
    vae=rt.sd.VAE(sd=rt.comfy.utils.load_torch_file(str(rt.VAE)))
    from lighting import latent_delta,feedback
    probes={}
    deltas={}
    encoded={}
    for j in views:
        if mode in ('fbrake','fshade','fboth'):
            if cue=='yard':
                f='yard-a' if j<=3 else 'yard-b'
                src=Path('out')/f/'sample'
            else:
                src=Path('out')/('identity' if scale==1 else 'native/solo')
            deltas['fb',j],probes[j]=feedback(rt,vae,j,w,h,src/f'0{j}.png',mode!='fbrake',mode!='fshade')
        for kind in ('light','brake'):
            if kind==mode or mode in ('both','guided') or (kind=='brake' and mode=='pulse'):deltas[kind,j]=latent_delta(rt,vae,j,kind,w,h)
        for d in (('k1','k3') if mode=='lock' else (condition,)):
            im=rt.pixels(f'conds/{d}-depth/depth_0{j}.png')
            if scale!=1: im=F.interpolate(im.movedim(-1,1),size=(h,w),mode='bilinear',align_corners=False).movedim(1,-1)
            encoded[d,j]=rt.encode_depth(vae,im)
    rt.release()
    base=rt.MODELS/'diffusion_models/Krea2'/rt.PROFILES['turbo-bf16'].base
    model=rt.sd.load_diffusion_model(str(base),model_options={'dtype':torch.bfloat16})
    assert model.model.get_dtype()==torch.bfloat16
    adapter=rt.KreaControl(model,rt.ADAPTER)
    for key,z in deltas.items():
        deltas[key]=model.model.process_latent_in(z)-model.model.process_latent_in(torch.zeros_like(z))
    init=torch.zeros(1,16,1,h//8,w//8)
    state={}
    def generate(j,d,name,op='base'):
        t=time.monotonic()
        torch.cuda.reset_peak_memory_stats()
        dest=folder/name
        dest.mkdir(exist_ok=True)
        step=0
        mask=latent_map(f'maps/mask{j}.png',w,h)
        memory=[]
        if op=='share':
            links=np.load(f'maps/links{j-1}-{scale}.npz')
            ix=torch.from_numpy(links['ix'].astype('int64'))
        def wrapper(apply,args):
            nonlocal step
            pred=apply(args['input'],args['timestep'],**args['c'])
            if op in ('light','both') and step>=2:
                pred=pred+deltas['light',j].to(pred)*(.5 if step==2 else 1.)*(weight if op=='light' else .52)
            if op in ('brake','both') and step>=2:
                pred=pred+deltas['brake',j].to(pred)*weight*(.6 if step==2 else 1.)
            if op in ('pulse','guided') and 1<=step<=5:
                delta=deltas['brake',j].to(pred)
                delta=delta*(3.2/delta.norm(dim=1,keepdim=True).clamp_min(3.2))
                pred=pred+delta*weight*(.55 if step in (1,5) else 1.)
            if op=='guided' and 2<=step<=6:
                pred=pred+.29*deltas['light',j].to(pred)
            if op in ('fbrake','fshade','fboth') and step>=4:
                pred=pred+deltas['fb',j].to(pred)*weight*(.35,.52,.53,.47)[step-4]
            if op=='record':
                memory.append(pred.float().cpu())
            if op=='freeze':
                pred=torch.lerp(pred,state[j][step].to(pred),mask.to(pred)*weight)
            if op=='share' and step in (1,2,3,4,5):
                grid=pred.flatten(2).clone()
                for k in views:
                    pts=ix[ix[:,1]==k]
                    if not len(pts): continue
                    ref=state[k][step].flatten(2)[:,:,pts[:,2]].to(grid)
                    ids=pts[:,0].to(pred.device)
                    grid[:,:,ids]=torch.lerp(grid[:,:,ids],ref,weight)
                pred=grid.view_as(pred)
            step+=1
            return pred
        clone=model.clone()
        clone.model_options['model_function_wrapper']=wrapper
        with adapter.active(clone,encoded[d,j],1.) as calls:
            samples=rt.comfy.sample.sample(clone,rt.comfy.sample.prepare_noise(init,seed),8,1.,'euler','simple',text[j].copy(),[],init,seed=seed,disable_pbar=True)
        assert step==calls[0]==8,(step,calls)
        if memory:state[j]=memory
        rgb=vae.decode(samples).reshape(-1,h,w,3)[0]
        if not torch.isfinite(rgb).all() or rgb.std()<.005:raise ValueError('VAE output')
        f=dest/f'0{j}.png'
        Image.fromarray((rgb.float().clamp(0,1)*255).round().byte().cpu().numpy()).save(f)
        meta=dict(job=job,condition=d,cue=cue,view=j,width=w,height=h,seed=seed,op=op,
            strength=weight if op not in ('base','record') else 0,steps=step,
            depth_passes=calls[0],base=base.name,adapter=rt.ADAPTER.name,encoder=rt.ENCODERS['bf16'],
            peak_mib=round(torch.cuda.max_memory_allocated()/2**20),seconds=round(time.monotonic()-t,3),
            elapsed=round(time.monotonic()-started,3),sha256=hashlib.sha256(f.read_bytes()).hexdigest())
        if op.startswith('f') and j in probes:meta['probe_sha256']=probes[j]
        f.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
        print(f,meta['seconds'],meta['peak_mib'],flush=True)
    if mode=='lock':
        for j in views:
            generate(j,'k1','reference','record')
            generate(j,'k3','unlocked')
            generate(j,'k3','locked','freeze')
    elif mode=='share':
        for j in views:generate(j,'k3','solo','record')
        for j in views:generate(j,'k3','joint','share')
    elif mode in ('light','brake','both','pulse','guided','plain','fbrake','fshade','fboth'):
        for j in views:generate(j,condition,'sample',mode)
    else:raise ValueError(mode)
if __name__=='__main__':
    job,mode,cue,views,seed,scale,weight=sys.argv[1:]
    experiment(job,mode,cue,[int(j) for j in views],int(seed),int(scale),float(weight))
