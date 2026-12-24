"""Measure differential VAE latents of analytical lighting and part albedo guides."""
import torch
import torch.nn.functional as F
from PIL import Image
import numpy as np

def guide(j,kind,w,h):
    def read(name):
        a=torch.from_numpy(np.array(Image.open(f'maps/{name}{j}.png'))).float()/255
        if a.ndim==2:a=a.unsqueeze(2)
        return a
    ids=read('id')
    inside=(ids.sum(2,keepdim=True)>0).float()
    light=read('light')
    shadow=read('shadow')
    # Non-view-dependent proxies: neutral dark surface or neutral ground.
    neutral=(.62-.397*inside).expand(-1,-1,3)
    if kind=='light':
        # Broad illumination. Preserve generated paint highlights and glass.
        paint=(ids[:,:,2:]>.9)&(ids[:,:,0:1]<.3)
        illum=neutral*(1-.49*shadow+.56*(light-.59)*paint)
        x=torch.cat([neutral,illum],2)
    else:
        # Actual visible red caliper fragments from the brake mesh, never disk rubber.
        brake=((ids[:,:,0:1]>.80)&(ids[:,:,1:2]<.04)&(ids[:,:,2:3]<.04)).float()
        x=torch.cat([neutral,neutral+brake*(torch.tensor([.87,.038,.025])-neutral)],2)
    return F.interpolate(x[None].movedim(-1,1),size=(h,w),mode='bilinear',align_corners=False).movedim(1,-1)

def latent_delta(rt,vae,j,kind,w,h):
    a,b=guide(j,kind,w,h).chunk(2,dim=-1)
    z=rt.encode_depth(vae,b.contiguous())-rt.encode_depth(vae,a.contiguous())
    return z

def feedback(rt,vae,j,w,h,source,relight,brakes):
    """Finite latent difference at the independent generation, not at a gray swatch.
    The pair of VAE probes is discarded. No probe is decoded into the final output.
    """
    import hashlib
    pix=rt.pixels(str(source))
    assert pix.shape[1:3]==(h,w)
    def read(name):
        p=torch.from_numpy(np.array(Image.open(f'maps/{name}{j}.png'))).float()/255
        if p.ndim==2:p=p.unsqueeze(-1)
        return F.interpolate(p[None].movedim(-1,1),size=(h,w),mode='bilinear',align_corners=False).movedim(1,-1)
    a=pix
    ids=read('id')
    intensity=a@torch.tensor([.213,.715,.072])[:,None]
    target=a
    if relight:
        # Current dark contact shadow already in the image. Limit irradiance
        # correction to visible pavement, compensating for the already dark areas.
        shadow=read('shadow')
        mask=((read('mask')<.03)&(shadow>.03)).float()
        gain=mask*shadow*torch.clamp((intensity-.075)*2.8,0,1)
        paint=(ids[...,2:]>.9)&(ids[...,0:1]<.3)
        target=target*(1-.27*gain+.1*paint*(read('light')-.58))
    if brakes:
        # Select visible caliper material only. Reduce proposal at highlights
        # so that actual wheel spokes remain in front of the calipers.
        brake=((ids[...,0:1]>.80)&(ids[...,1:2]<.04)&(ids[...,2:3]<.04)).float()
        amount=brake*torch.clamp((.68-intensity)*2,0,1)
        hue=torch.tensor([.56,.014,.009])+intensity*torch.tensor([.62,.24,.17])
        target=torch.lerp(target,hue,amount)
    diff=rt.encode_depth(vae,target.clamp(0,1).contiguous())-rt.encode_depth(vae,pix.contiguous())
    return diff,hashlib.sha256(source.read_bytes()).hexdigest()
